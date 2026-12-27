"""Build the locking forearm from the native ARC-02 blank for printed_arm."""

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cad.arm import LAYOUT, command
from Library.Arm.Prototypes.plates import FOREARM, REV, plate_name
from Library.Arm.Prototypes.splice import FIT, Splice
from tools.arc import run
from tools.parts import document

PART = "Forearm-ARC-02"
SOURCE = ROOT / f"Library/Arm/Prototypes/{PART}.sc"
REPLACED = {
    "Forearm_L_CF3",
    "Forearm_R_CF3",
    "FA_Standoff_D8_0",
    "FA_Standoff_D8_1",
    "BHCS_M3x6_FA_st_0L",
    "BHCS_M3x6_FA_st_0R",
    "BHCS_M3x6_FA_st_1L",
    "BHCS_M3x6_FA_st_1R",
}


def layout():
    data = json.loads(LAYOUT.read_bytes())
    removed = [p for p in data["parts"] if p["name"] in REPLACED]
    if len(removed) != 8 or any(p["group"] != "FOREARM" for p in removed):
        raise ValueError("Review the forearm parts list")
    data["parts"] = [p for p in data["parts"] if p not in removed]
    data["parts"].append(
        {
            "name": PART,
            "path": f"Parts/{PART}.sc",
            "group": "FOREARM",
            "local": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0],
            "kind": "PRINT",
            "source": "ARC-02 PETG prototype",
            "solids": 1,
        }
    )
    return data


ELBOW, WRIST, SLEEVE = "Elbow fork", "Wrist fork", "Internal sleeve"
BEAM = "ARC-02 Forearm"
SEAM = 132.0
OVERLAP = 32.0
GAP = FIT
WALL = 1.32


def split_commands(part):
    """Split the saved native part. The sleeve follows the opening at the joint."""
    sketch = next(
        f["sketch"]
        for f in document(part)["features"]
        if f["name"] == "Open ends profile"
    )
    pos = {p["id"]: p["pos"] for p in sketch["points"]}
    width, height = pos["l1.end"][0], pos["l3.end"][1]
    diagonal = sum(pos["l2.end"])
    if not math.isclose(diagonal, sum(pos["l3.end"])):
        raise ValueError("Recheck the 45 degree roof")
    cmds = [
        command(
            "solid.split_body",
            body=BEAM,
            name="Bed split",
            plane={"origin": [SEAM, 0, 0], "normal": [1, 0, 0]},
            keep_name_at=[0, 18, 10],
        ),
        command("body.rename", body=BEAM, name=ELBOW),
        command("body.rename", body=BEAM + " (1)", name=WRIST),
    ]
    spec = Splice(
        SEAM,
        OVERLAP,
        width - GAP,
        GAP - height,
        height - GAP,
        diagonal - math.sqrt(2) * GAP,
        WALL,
        WALL,
        1.68,
        7.84,
        6,
        0.90,
    )
    cmds += spec.build([ELBOW, WRIST], SLEEVE)
    cmds.extend(
        [
            command(
                "material.assign",
                bodies=[ELBOW, WRIST, SLEEVE],
                material="PETG - nominal",
            ),
            command("appearance.assign", bodies=[ELBOW, WRIST], color="#23889C"),
            command("appearance.assign", bodies=[SLEEVE], color="#F39647"),
        ]
    )
    return cmds


def require_clear(report):
    if any(
        report[k]
        for k in (
            "count",
            "skipped_pairs",
            "pairs_not_checked",
            "budget_exceeded",
            "unchecked",
            "truncated",
            "pairs_excluded",
        )
    ):
        raise ValueError(f"Incomplete or failed clearance inspection: {report}")


def split_part(folder, inspect_fit, *, plates_needed=True):
    part = SOURCE
    model = folder / "Forearm-fit.sc"
    result = run(
        folder, split_commands(part), folder / "split.json", part, model, measure=True
    )
    if {b["name"] for b in result["bodies"]} != {ELBOW, WRIST, SLEEVE} or not all(
        b["closed"] for b in result["bodies"]
    ):
        raise ValueError("Expected three closed print bodies")
    inspect_fit(model, [ELBOW, WRIST], SLEEVE)
    checks = run(
        folder,
        [
            command("inspect.holes", body=ELBOW),
            command("inspect.holes", body=WRIST),
        ],
        folder / "split-fit.json",
        model,
    )
    bores = sorted(
        (round(h["center"][0], 4), round(h["diameter"], 4), round(h["depth"], 4))
        for check in checks
        for h in check["holes"]
    )
    if bores != sorted([(-80, 5.2, 11), (0, 10, 3), (350, 15, 3)] * 2):
        raise ValueError(f"Changed forearm interfaces: {bores}")
    if not plates_needed:
        return
    commands = [
        command(
            "solid.move", bodies=[name], translate=[dx, 0, 0], name="Separate " + name
        )
        for name, dx in [(ELBOW, -57), (WRIST, 57)]
    ]
    camera = {
        "target": [132, 0, 0],
        "yaw": -0.52,
        "pitch": 0.5,
        "distance": 730,
        "fov": 0.53,
    }
    commands += [
        command("view.set_home", camera=camera),
        command("view.save", name="Sleeve fit", camera=dict(camera, distance=320)),
    ]
    run(
        folder, commands, folder / "exploded.json", model, folder / f"{REV}-exploded.sc"
    )
    plates(
        folder,
        model,
        -next(b["bbox"]["min"][2] for b in result["bodies"] if b["name"] == SLEEVE),
    )


def plates(folder, model, sleeve_base):
    for number, name, center_x in [
        (1, ELBOW, (SEAM - 89) / 2),
        (2, WRIST, (SEAM + 362) / 2),
    ]:
        bodies = [name]
        offset = 110 - center_x / 2**0.5
        cmds = [
            command(
                "solid.move",
                bodies=[name],
                origin=[0, 0, 0],
                axis=[0, 0, 1],
                angle="45 deg",
                translate=[offset, offset, 12],
            )
        ]
        if number == 1 and sleeve_base is not None:
            bodies.append(SLEEVE)
            cmds.append(
                command(
                    "solid.move",
                    bodies=[SLEEVE],
                    translate=[48 - SEAM, 172, sleeve_base],
                )
            )
        path = folder / f"{plate_name(FOREARM[number - 1])}.stl"
        cmds.append(
            command("file.export", bodies=bodies, path=str(path), overwrite=True)
        )
        run(folder, cmds, folder / f"plate-{number}.json", model)
