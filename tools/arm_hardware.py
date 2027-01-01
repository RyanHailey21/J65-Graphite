"""Resolve the ARC import's part IDs to linked SolidCraft hardware designs."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from cad.arm import command as c
from cad.arm import multiply
from tools.arc import run
from tools.parts import document

FOLDER = "../Library/Arm/Hardware/"
J1_WASHER = "J1 M4 washer 4.2x13.2x0.8"
J2_WASHER = "M4 washer 4.2x12x0.8"


# Catalog components are built once at the origin. These rigid transforms map
# the under-head plane and axis back to the original STEP placement frames.
def seat(y, sign, x=0, z=0):
    return [1, 0, 0, x, 0, 0, sign, y, 0, -sign, 0, z]


def button(size, y, sign):
    x, z = {
        3: (-0.000122815208, 0.000969778368),
        4: (-0.00018, 0.00041),
        5: (-0.00023, 0.00052),
    }[size]
    return seat(y, sign, x, z)


STANDARD = {
    "BHCS_M3x5_horn_0": ("M3x5 button head", button(3, 1.00375, 1)),
    "BHCS_M3x6_UA_hub_0": ("M3x6 button head", button(3, 1.50375, 1)),
    "BHCS_M3x8_UA_st_0L": ("M3x8 button head", button(3, -2.50375, -1)),
    "BHCS_M3x10_rollhub": ("M3x10 button head", button(3, 3.50375, 1)),
    "BHCS_M3x12_foot_L0": ("M3x12 button head", button(3, 4.50375, 1)),
    "BHCS_M4x8_hub_J1": ("M4x8 button head", button(4, -2.005, -1)),
    "BHCS_M5x70_B": ("M5x70 button head", button(5, -32.50625, -1)),
    "BHCS_M5x80_A": ("M5x80 button head", button(5, -37.50625, -1)),
    "SHCS_M4x8_crankL": ("M4x8 socket cap", seat(2, 1)),
    "SHCS_M4x8_crank": ("M4x8 socket cap", seat(-2, -1)),
    "SHCS_M4x12_base_0": ("M4x12 socket cap", seat(4, 1)),
    "SET_M3x5_rollhorn_0": (
        "M3x5 flat-point set screw",
        [0, 0, 1, 2.5, 1, 0, 0, 0, 0, 1, 0, 0],
    ),
    "Brg_6804_J1": ("6804 bearing 20x32x7", seat(-3.5, 1)),
    "M3x8-socket-head": ("M3x8 socket cap", None),
    "M3x16-socket-head": ("M3x16 socket cap", None),
}
FAMILIES = {
    "button head": ("button_head_cap_screw", "ISO 7380-1"),
    "socket cap": ("socket_head_cap_screw", "ISO 4762"),
    "flat-point set screw": ("set_screw", "ISO 4026"),
}

# Keep the supplied envelopes for non-stock sizes and special interfaces.
# In particular the countersinks take 6 mm heads, the shoulder screws have
# 3.5 mm heads, and the 12 mm OD washer is only 0.8 mm thick.
FIT = {
    "CSK_M3x6_grip_horn_0": "M3x6 countersunk 6 mm head - gripper",
    "CSK_M3x6_level_0": "M3x6 countersunk 6 mm head - leveler",
    "PAN_M2x12_J3_0": "PA2x12 self-tapping pan head",
    "SB5x10_G1": "5x10 shoulder screw - M4x8 thread",
    "SB5x4_Ev1": "5x4 shoulder screw - M4x9 thread",
    "SB5x8_Ev2": "5x8 shoulder screw - M4x7 thread",
    "Washer_M4_crankL": J2_WASHER,
    "Nyloc_M4_G1": "M4 nylon locknut 7 AF x 5",
    "Nyloc_M5_A": "M5 nylon locknut 8 AF x 5",
    "Brg_6700_Elbow_UA_L": "6700ZZ bearing 10x15x4",
    "Brg_6701_Shoulder_UA_R": "6701ZZ bearing 12x18x4",
    "Brg_MR105_Rod_AB_0": "MR105ZZ bearing 5x10x4",
    "Brg_Roll_6704": "6704ZZ bearing 20x27x4",
    "PClip_UA_0": "9 mm cable P-clip",
    "Cable_Clip_Base_0": "19x19 adhesive cable mount",
    "Insert_M3_base_L0": "M3 heat-set insert 4x3.8",
    "Eclip_D10_elbow_L": "DIN 6799 size 7 E-clip",
    "Elbow_Clamp_Collar_L": "10 mm split shaft collar 1LM010",
    "Torsion_Spring_Open": "9271K56 RH torsion spring",
    "J3_Wrist_Servo_STS3215": "STS3215 12 V servo",
    "Servo_Horn_25T_pitch": "25T servo disc 19.95 mm - wrist",
    "Servo_Horn_STS_disc": "25T servo disc 19.95 mm - gripper",
}
CUSTOM = {
    "Tube_A": "Tube A - crank spacer 8x5.2x55",
    "Tube_B": "Tube B - forearm spacer 8x5.2x33",
    "Washer_Ev2_head": "Head washer 5.2x7x0.5",
    "Washer_PTFE_Ev2": "PTFE washer 5.2x9x1",
    "Washer_PTFE_E": "PTFE elbow washer 10.1x13x6",
    "Shim_Ev1": "Level pivot shim 5.1x8x0.5",
    "Sleeve_E_outer": "Elbow sleeve 13x10.1x4",
    "Grip_Rubber_L": "Left jaw pad 1.6 mm",
    "Grip_Rubber_R": "Right jaw pad 1.6 mm",
    "Elbow_Shaft_D10x101": "Elbow shaft 10x101",
    "Wrist_Shaft_D10x71": "Wrist shaft 10x71",
    "Wrist_Shaft_Coupler": "Wrist coupler 6 mm D-bore",
    "Level_Hub_Elbow": "Elbow leveling hub 19 mm AF",
}

# Same part, different source frame. The gripper servo has its shaft along Z.
ALIASES = {
    "PAN_M2x12_grip_0": ("PAN_M2x12_J3_0", None),
    "Grip_Servo_STS3215": (
        "J3_Wrist_Servo_STS3215",
        [0, 0, 1, 0, 1, 0, 0, -0.08828699, 0, 1, 0, 0],
    ),
}
SERVO_BODIES = (
    "case",
    "motor",
    "PCB",
    "cover A",
    "cover B",
    "case screw 1",
    "case screw 2",
    "case screw 3",
    "case screw 4",
    "connector A",
    "connector B",
    "bearing A",
    "bearing B",
    "output assembly",
)


def catalog_spec(name):
    if name.startswith("6804 "):
        return {"family": "bearing", "size": "6804"}, "6804"
    spec, kind = name.split(" ", 1)
    size, length = spec.split("x")
    family, standard = FAMILIES[kind]
    return {"family": family, "size": size, "length": int(length)}, f"{standard} {spec}"


def fit_commands(source, name, src):
    if source in CUSTOM:
        return [c("body.rename", body=source, name=name)]
    (feature,) = (f for f in document(src)["features"] if f["type"] == "import")
    labels = ("",)
    if source.startswith("Brg_"):
        labels = ("outer race", "inner race")
    if source == "PClip_UA_0":
        labels = ("tab", "loop")
    if source == "J3_Wrist_Servo_STS3215":
        labels = SERVO_BODIES
    comp = feature["component"]
    return [
        c("component.rename", component=comp, name=name),
        c("timeline.rename", feature=feature["id"], name=name + " fit model"),
        c(
            "component.metadata.set",
            component=comp,
            part_number=name,
            description=name + " - fit model",
            bom_type="purchased",
        ),
        *(
            c("body.rename", body=old, name=(name + " " + label).strip())
            for old, label in zip(feature["body_names"], labels, strict=True)
        ),
    ]


def retainer_commands():
    """The standard M4 washer misses the 6701 inner ring. Keep the original midplane."""
    return [
        c("solid.cylinder", body_name=J1_WASHER, component_name=J1_WASHER,
          new_component=True, diameter=13.2, height=0.8, base=[0, -0.4, 0],
          axis=[0, 1, 0], operation="new"),
        c("solid.cylinder", name="M4 clearance", diameter=4.2, height=2,
          base=[0, -1, 0], axis=[0, 1, 0], targets=[J1_WASHER], operation="cut"),
        c("material.assign", bodies=[J1_WASHER], material="Steel"),
        c("component.metadata.set", component=1, part_number=J1_WASHER,
          description="Custom steel retainer for J1 inner race", bom_type="normal"),
    ]


def resolve(seq, stage, source_path):
    """Retain the source placements and reuse a single local link per design."""
    folder = stage / "Library/Arm/Hardware"
    folder.mkdir(parents=True, exist_ok=True)
    jobs = {}
    for op in seq:
        if op["command"] != "component.insert_design":
            continue
        part = op["params"]
        key = Path(part["path"]).stem
        key, frame = ALIASES.get(key, (key, None))
        if key == "Washer_M4_crankL" and part["parent"] == "UPPER":
            name, src = J1_WASHER, None
        elif key in STANDARD:
            name, frame = STANDARD[key]
            src = None
        elif key in FIT or key in CUSTOM:
            name = FIT.get(key) or CUSTOM[key]
            src = source_path(
                "../Library/Arm/"
                + ("Catalog/" if key in FIT else "Parts/")
                + key
                + ".sc"
            )
        else:
            if "/Catalog/" in part["path"]:
                raise ValueError(f"Unclassified hardware: {key}")
            continue
        if frame:
            part["matrix"] = multiply(part["matrix"], frame)
        part.update(name=name, path=FOLDER + name + ".sc")
        jobs[name] = key, src

    def generate(name):
        key, src = jobs[name]
        if name == J1_WASHER:
            ops = retainer_commands()
        elif src:
            ops = fit_commands(key, name, src)
        else:
            args, _ = catalog_spec(name)
            ops = [
                c(
                    "parts.insert",
                    name=name,
                    point=[0, 0, 0],
                    direction=[0, 0, 1],
                    **args,
                ),
                c("body.rename", body="Body1", name=name),
                c("component.metadata.set", component=1, bom_type="purchased"),
            ]
        with TemporaryDirectory(dir=stage) as tmp:
            result = run(
                folder,
                ops,
                Path(tmp) / "model.json",
                src,
                folder / (name + ".sc"),
                True,
            )
        if not result["bodies"] or any(not b["closed"] for b in result["bodies"]):
            raise ValueError(name)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(generate, jobs))


def verify(model, names):
    """Check the saved links, catalog identities and visible body labels."""
    links = document(model)["links"].values()
    hardware = Counter(
        Path(item["path"]).stem for item in links if item["path"].startswith(FOLDER)
    )
    native = {name for name, _ in STANDARD.values()}
    required = native | set(FIT.values()) | set(CUSTOM.values()) | {J1_WASHER}
    if hardware != Counter(required):
        raise ValueError(
            (
                "Hardware links",
                hardware - Counter(required),
                Counter(required) - hardware,
            )
        )
    if any(n.partition(" (")[0].isdigit() for n in names):
        raise ValueError("Unlabeled STEP body in arm")
    for name in native | set(FIT.values()) | {J1_WASHER}:
        part = document(model.parent / FOLDER / (name + ".sc"))
        (component,) = part["components"]
        meta = component["metadata"]
        expected = catalog_spec(name)[1] if name in native else name
        if (
            component["name"] != name
            or meta["part_number"] != expected
            or meta.get("bom_type", "normal") != ("normal" if name == J1_WASHER else "purchased")
            or (name in native and any(f["type"] == "import" for f in part["features"]))
        ):
            raise ValueError(f"Check hardware identity: {name}")
