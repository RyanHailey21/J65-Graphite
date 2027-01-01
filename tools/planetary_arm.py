"""Stage and verify the ARC-07 planetary shoulder option with SolidCraft.

Requires the servo-fit stage and the supplied ST3215 reducer in Downloads
on the first build. Use --verify to inspect the existing assembly in place,
or --sync to reconnect the desktop without rebuilding.
"""

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cad.arm import assembly
from cad.arm import command as c
from Library.Arm.Prototypes.links import PETG, box, cylinder, prism
from tools import arm_hardware, build_storage, solidcraft_session
from tools.arc import run
from tools.forearm import require_clear
from tools.printed_arm import compare_saved, configure, layout, prototype_commands
from tools.servo_arm import OLD
from tools.servo_arm import STAGE as OLD_STAGE

BASE = ROOT / "build/arc-07/planetary"
LINK_COUNT = 85
S = BASE / "hardware"
L = S / "Library/Arm/Planetary"
M = S / "cad/ARC-07-Planetary.sc"
RED = "ST3215 reducer"
SIDES = [
    (1, -1, "UPPER", "J1_Output_Hub", 52.15),
    (2, 1, "CRANK", "J2_Output_Hub_Journal", 50.65),
]
POSTS = [(-40, 90), (40, 90), (0, 47)]
FACE = 74.5
AXIS = 90


def finish(n, color):
    return [
        c("material.create", name=PETG, density_g_cm3=1.27),
        c("material.assign", bodies=[n], material=PETG),
        c("appearance.assign", bodies=[n], color=color),
    ]


def make(name, ops, src=None):
    r = run(L, ops, S / (name + ".json"), src, L / (name + ".sc"), True)
    if r["body_count"] != 1 or not r["bodies"][0]["closed"]:
        raise ValueError(name)
    print(name, round(r["bodies"][0]["volume_mm3"]), flush=True)


def fillet(title, radius, edges, *, chain=False):
    return c(
        "solid.fillet", name=title, radius=radius, edges=edges, tangent_chain=chain
    )


def tower(t):
    # Local X flips on the right. Local Y is up, Z is outward from the arm centreline.
    n = "Lift tower" if t < 0 else "Reach tower"
    x = -62 if t < 0 else -42
    ops = [
        box(n, "Deck shoe", x, 0, 54.5, 104, 8, 26, "new"),
        fillet("Shoe corners", 4, [[u, 4, 80.5] for u in (x, x + 104)]),
        fillet("Shoe ends", 2, [[x, 8, 66]], chain=True),
    ]
    ops += prism(
        n,
        "Tapered upright",
        [(-39, 7), (39, 7), (23, 90), (-23, 90)],
        54.5,
        7,
        "join",
        False,
    )
    ops += [
        cylinder(n, "Bearing crown", 0, 90, 44, 54.5, 7, "join"),
        box(n, "Cross rail", -39, 84, 54.5, 78, 12, 7),
    ]
    for s in (-1, 1):
        ops += prism(
            n,
            "Brace " + str(s),
            [(s * 9, 46), (s * 43, 86), (s * 35, 90), (s * 6, 56)],
            54.5,
            7,
            "join",
            False,
        )
        ops += prism(
            n,
            "Foot web " + str(s),
            [(s * 34, 6), (s * 39, 7), (s * 28, 44), (s * 22, 44)],
            61.4,
            5,
            "join",
            False,
        )
    ops += prism(
        n, "Arch opening", [(-27, 8), (27, 8), (5, 40), (-5, 40)], 53, 17, "cut", False
    )
    ops += [
        fillet(
            "Arch returns",
            3,
            [[s * x, y, 58] for x, y in ((27, 8), (5, 40)) for s in (-1, 1)],
        ),
        cylinder(n, "Upper lightening window", 0, 58, 12, 53, 10),
        fillet(
            "Crown shoulders",
            3,
            [[s * math.sqrt(22**2 - 6**2), 96, 58] for s in (-1, 1)],
        ),
    ]
    # Outer race shoulder with inner race clearance.
    ops += [
        cylinder(n, "Bearing stop", 0, 90, 39, 61, 1.6, "join"),
        cylinder(n, "6804 seat", 0, 90, 32.15, 53, 8.5),
        cylinder(n, "Race clearance", 0, 90, 29, 60, 5),
    ]
    for s in (-1, 1):
        ops.append(cylinder(n, "Fixed lid stop", s * 29.6, 90, 6.5, 61, 17.55, "join"))
    for u, v in POSTS:
        ops += [
            cylinder(n, "Carrier pillar", u, v, 12, 54.5, 40.5, "join"),
            cylinder(n, "M3 thread pilot", u, v, 2.55, 81, 15),
        ]
    ops.append(fillet("Centre pillar root", 0.85, [[6, 47, 61.5]]))
    for a in [-55, -25, 35]:
        ops.append(
            c(
                "solid.cylinder",
                name="Deck M3 clearance",
                base=[-t * a, -1, 74.5],
                axis=[0, 1, 0],
                diameter=3.5,
                height=12,
                operation="cut",
                targets=[n],
            )
        )
    if t < 0:
        # A 5 x 5 bevel gives the inclined tower a 7.07 mm wide first layer.
        ops += prism(
            n,
            "45 degree print foot",
            [(-1, 53), (6.5, 53), (-1, 60.5)],
            x - 1,
            106,
            "cut",
        )
        a, b = -68.470332051366, 75.446181642757
        ops += prism(
            n,
            "Level pivot strut",
            [(a - 6, b - 2), (-61, 6), (-51, 6), (a + 6, b + 2)],
            54.5,
            6,
            "join",
            False,
        )
        ops += prism(
            n,
            "Level pivot tie",
            [(a - 1, b + 4), (a + 1, b - 5), (-38, 82), (-38, 92)],
            54.5,
            6,
            "join",
            False,
        )
        ops += [
            cylinder(n, "Pivot land", a, b, 18, 49.5, 11, "join"),
            cylinder(n, "M4 nut access", a, b, 12, 52.5, 12),
            # Keep the original G1 stack, but bear only on the MR105 inner race.
            cylinder(n, "Integral G1 standoff", a, b, 9, 44.3, 5.3, "join"),
            cylinder(n, "Inner race land", a, b, 6.3, 43.5, 0.9, "join"),
            cylinder(n, "Pivot clearance", a, b, 4.4, 48, 8),
            cylinder(n, "Shoulder bolt clearance", a, b, 5.2, 43, 6.5),
            fillet("Standoff root", 1.4, [[a, b + 4.5, 49.5]]),
        ]
    make(n, ops + finish(n, "#247985"))


def cradle():
    n = "Servo saddle"
    # The reducer's simplified servo omits both rear three-pin sockets.
    # Their combined mouth scales to about 20 mm on the 24.73 mm case.
    # Carry the horn relief down to the open edge so plugged leads can slide in.
    slot = 22
    ops = [
        box(n, "Case surround", -16, 51.5, 95, 32, 52.5, 30, "new"),
        box(n, "Case opening", -12.65, 54.5, 94, 25.3, 46, 34, "cut"),
        box(n, "Cable exit", -7, 50, 98, 14, 7, 31, "cut"),
        box(n, "Back keeper", -16, 60, 124.95, 32, 44, 3.25),
        fillet(
            "Case corner radii",
            3,
            [[s * 16, y, 110] for s in (-1, 1) for y in (51.5, 104)],
        ),
        fillet("Cable edge relief", 1.5, [[s * 7, 51.5, 110] for s in (-1, 1)]),
        cylinder(n, "Free rear horn", 0, AXIS, slot, 123, 7),
        box(n, "Twin plug slot", -slot / 2, 59, 123, slot, AXIS - 59, 7, "cut"),
        fillet("Lead-in radii", 1.5, [[s * slot / 2, 60, 126.5] for s in (-1, 1)]),
    ]
    for s in (-1, 1):
        ops += prism(
            n,
            "Cradle arm " + str(s),
            [(s * 14, 73), (s * 41, 85), (s * 41, 95), (s * 14, 98)],
            95,
            3.5,
            "join",
            False,
        )
        ops += prism(
            n,
            "Lateral web " + str(s),
            [(s * 14, 75), (s * 33, 85), (s * 14, 82)],
            98.4,
            4,
            "join",
            False,
        )
    ops += [
        fillet(
            "Flange roots",
            2.0,
            [[s * 16, y, 96.7] for s in (-1, 1) for y in (73 + 24 / 27, 98 - 6 / 27)],
        ),
        box(n, "Lower ear", -6, 47, 95, 12, 6, 3.5),
    ]
    for a, b in POSTS:
        ops += [
            cylinder(n, "Clamp ear", a, b, 12, 95, 3.5, "join"),
            cylinder(n, "M3 clearance", a, b, 3.4, 94, 6),
        ]
    ops.append(fillet("Rear rim", 1.2, [[0, 104, 128.2]], chain=True))
    make(n, ops + finish(n, "#2A91A0"))


def socket():
    n = "Output socket"
    ops = [
        c(
            "solid.cylinder",
            name="Drive cup",
            body_name=n,
            diameter=27,
            height=12.8,
            base=[0, 0, 61.7],
            operation="new",
        ),
        box(n, "Socket for clipped square", -8.4, -8.4, 60, 16.8, 16.8, 12, "cut"),
        cylinder(n, "Output register", 0, 0, 5.75, 74.4, 1.3, "join"),
    ]
    for a in (-1, 1):
        for b in (-1, 1):
            ops.append(
                cylinder(
                    n,
                    "14 mm PCD",
                    a * 7 / math.sqrt(2),
                    b * 7 / math.sqrt(2),
                    3.4,
                    71,
                    5,
                )
            )
    make(n, ops + finish(n, "#EB9239"))


def hub(j, t, group, n, base, data):
    new = f"J{j} square journal"
    # Keep original arm-side flats, seats and tapped bores intact.
    y = t * (54 - base)
    ops = [
        box(
            n,
            "Remove spur interface",
            -20,
            y - (25 if t < 0 else 0),
            -20,
            40,
            25,
            40,
            "cut",
        )
    ]
    for title, offset, d, h in [
        ("Race land", 53.9, 22, 0.6),
        ("6804 journal", 54.4, 19.94, 14.1),
    ]:
        ops.append(
            c(
                "solid.cylinder",
                name=title,
                base=[0, t * (offset - base), 0],
                axis=[0, t, 0],
                height=h,
                diameter=d,
                operation="join",
                targets=[n],
            )
        )
    # Index the square to the reduction unit at the saved STOW pose.
    m = data["poses"]["STOW"]["frames"][group]
    for i in range(4):
        angle = i * math.pi / 2
        u, v = math.cos(angle), math.sin(angle)
        a, b = m[0] * u + m[8] * v, m[2] * u + m[10] * v
        plane = {
            "origin": [0, t * (61.5 - base), 0],
            "x_dir": [a, 0, b],
            "y_dir": [t * b, 0, -t * a],
        }
        ops += [
            c("sketch.create", name="Flat " + str(i), plane=plane),
            c(
                "sketch.line",
                points=[[8.2, -12], [13, -12], [13, 12], [8.2, 12]],
                closed=True,
                ids=["e1", "e2", "e3", "e4"],
                infer=False,
            ),
            c("sketch.constraint.fix", entities=["e1", "e2", "e3", "e4"]),
            c("sketch.finish"),
            c(
                "solid.extrude",
                operation="cut",
                name="Drive flat",
                distance=9,
                targets=[n],
            ),
        ]
    make(
        new,
        ops + [c("body.rename", body=n, name=new)] + finish(new, "#E99845"),
        OLD_STAGE / "Library/Arm/Servo" / (n + ".sc"),
    )


def prepare():
    d = layout()
    configure(d)
    prototype_commands(d)
    d["parts"] = [p for p in d["parts"] if p["name"] not in OLD | {"Spacer_G1"}]
    return d


def parts(d):
    with ThreadPoolExecutor(4) as pool:
        jobs = [pool.submit(fn) for fn in [socket, cradle]]
        for side in SIDES:
            jobs.extend([pool.submit(tower, side[1]), pool.submit(hub, *side, d)])
        for job in jobs:
            job.result()


def build(d):
    seq = []

    def place(parent, name, path, mat, **kw):
        seq.append(
            c(
                "component.insert_design",
                name=name,
                parent=parent,
                path=path,
                matrix=mat,
                **kw,
            )
        )

    sx, sz = d["axes"]["SX"], d["axes"]["SZ"]
    folder = "../Library/Arm/Planetary/"
    for op in assembly(d):
        p = op["params"]
        if op["command"] == "component.insert_design":
            if p["name"] in ("Shoulder L", "Shoulder R", "ARC sleeve"):
                continue
            if p["path"] == "J65.sc":
                j, t, group, _, base = SIDES[int(p["name"][1]) - 1]

                def frame(x, y, z, t=t):
                    return [-t, 0, 0, sx - t * x, 0, 0, t, t * z, 0, 1, 0, sz + y]

                disc = FACE + 18.5
                place(
                    "GROUND",
                    f"Planetary {j}",
                    folder + RED + ".sc",
                    [0, -t, 0, sx, 0, 0, -t, t * disc, 1, 0, 0, sz],
                    structure=True,
                    flexible=True,
                )

                def custom(parent, n, m):
                    place(parent, n, folder + n + ".sc", m, reuse=True)

                custom(
                    "GROUND",
                    "Lift tower" if t < 0 else "Reach tower",
                    frame(0, -AXIS, 0),
                )
                custom("GROUND", "Servo saddle", frame(0, -AXIS, 0))
                custom(group, "Output socket", frame(0, 0, 0))
                m = d["poses"]["STOW"]["frames"][group].copy()
                m[7] = t * base
                custom(group, f"J{j} square journal", m)
                place(
                    "GROUND",
                    "6804 bearing",
                    "../Library/Arm/Servo/Brg_6804_J1.sc",
                    [1, 0, 0, sx, 0, 1, 0, t * 58, 0, 0, 1, sz],
                    reuse=True,
                )
                for x, y in POSTS:
                    place(
                        "GROUND",
                        "M3x16 saddle",
                        "../Library/M3x16-socket-head.sc",
                        frame(x, y - AXIS, 98.5),
                        reuse=True,
                    )
                for u in (-1, 1):
                    for v in (-1, 1):
                        a = 7 / math.sqrt(2)
                        place(
                            group,
                            "M3x8 output",
                            "../Library/M3x8-socket-head.sc",
                            [
                                0,
                                -t,
                                0,
                                sx - t * a * u,
                                0,
                                0,
                                -t,
                                t * 72,
                                1,
                                0,
                                0,
                                sz + a * v,
                            ],
                            reuse=True,
                        )
                continue
        if op["command"] == "joint.motion_link" and p["a"] in ("Lift", "Reach"):
            left = p["a"] == "Lift"
            op = c(
                "joint.motion_link",
                a=p["a"],
                b="Output" if left else "Planetary 2:1: Output",
                ratio=-1 if left else 1,
            )
        if (
            op["command"] in ("view.set_home", "view.save")
            and p.get("name", "Twin shoulder drives") == "Twin shoulder drives"
        ):
            p["camera"].update(
                target=[sx, 0, sz - 20], yaw=-0.74, pitch=0.42, distance=690
            )
        seq.append(op)

    def source_path(path):
        src = (OLD_STAGE / "cad" / path).resolve()
        return src if src.is_file() else ROOT / "cad" / path

    arm_hardware.resolve(seq, S, source_path)
    for op in seq:
        if op["command"] != "component.insert_design":
            continue
        path = op["params"]["path"]
        if path.startswith((folder, arm_hardware.FOLDER)):
            continue
        dst = (M.parent / path).resolve()
        if not dst.is_relative_to(S):
            raise ValueError(path)
        dst.parent.mkdir(exist_ok=True, parents=True)
        src = source_path(path)
        if not dst.exists() or src.read_bytes() != dst.read_bytes():
            shutil.copyfile(src, dst)
    r = run(S / "cad", seq, S / "solids.json", save=M, measure=True)
    print(M, r["body_count"], flush=True)


def check_plug_access(reports):
    # Photo-based gauge for both sockets and the approach from below.
    # Only add it to the in-memory inspection, never to the printable part.
    result = run(
        S,
        [
            box("Plug path", "Twin plug access", -10.25, 56, 122, 20.5, 24, 19, "new"),
            c("inspect.interference", bodies=["Plug path"], against=["Servo saddle"]),
        ],
        reports / "plug-access.json",
        L / "Servo saddle.sc",
    )
    require_clear(result[-1])


def check_retainers(bodies):
    """Check both assignments and the nominal J1 annulus, not just edge contact."""
    by_name = {b["name"]: b for b in bodies}
    left = by_name[arm_hardware.J1_WASHER]
    right = by_name[arm_hardware.J2_WASHER]
    ring, = [b for b in bodies if b["name"].startswith("6701ZZ bearing 12x18x4 inner race")
             and "CRANK:" in b["name"]]
    for part, diameter, y in [(left, 13.2, -32.6), (right, 12, 29.6)]:
        box = part["bbox"]
        thickness = box["max"][1] - box["min"][1]
        center = [(a + b) / 2 for a, b in zip(box["max"], box["min"])]
        expected = math.pi * (diameter**2 - 4.2**2) * 0.8 / 4
        if (math.dist(center, [-160, y, 215]) > 1e-5 or abs(thickness - 0.8) > 1e-5
                or any(abs(box["max"][axis] - box["min"][axis] - diameter) > 1e-5
                       for axis in (0, 2))
                or abs(part["volume_mm3"] - expected) > 1e-4):
            raise ValueError(f"Check washer size or placement: {part['name']}")
    if left["material"] != "Steel":
        raise ValueError("The J1 retainer must be steel")
    face = left["bbox"]["min"][1]
    if any(abs(face - b["bbox"]["max"][1]) > 1e-5
           for b in (ring, by_name["J1 square journal"])):
        raise ValueError("J1 bearing and journal must meet the retainer face")


def verify(d, reports):
    from tools.parts import document

    check_plug_access(reports)
    r = json.loads((S / "solids.json").read_bytes())
    compare_saved(r, run(M.parent, [], reports / "reopened.json", M, measure=True), 335)
    print("Saved assembly matches 335 closed solids", flush=True)
    names = {b["name"] for b in r["bodies"]}
    arm_hardware.verify(M, names)
    check_retainers(r["bodies"])
    internal = {
        n + t
        for f in document(L / (RED + ".sc"))["features"]
        for n in f["body_names"]
        for t in ("", " (2)")
    }
    if len(internal) != 70 or internal - names:
        raise ValueError(internal - names)
    mounts = {
        n
        for n in names
        if n.startswith(
            (
                "J1 square",
                arm_hardware.J1_WASHER,
                "J2 square",
                "M3x8 socket cap",
                "M3x16 socket cap",
                "Output socket",
                "Servo saddle",
                "6804 bearing",
                "Lift tower",
                "Reach tower",
            )
        )
    }
    if len(mounts) != 25:
        raise ValueError(mounts)
    checks = [
        c("inspect.interference", bodies=sorted(mounts), against="*", budget_s=90),
        c(
            "inspect.interference",
            bodies=sorted(internal),
            against=sorted(names - mounts - internal),
            budget_s=90,
        ),
    ]
    seq = [c("component.links")]
    for k in range(len(d["poses"])):
        seq.extend(
            [
                c("motion.play", study="Inspection", step=k),
                c("joint.solve"),
                c("joint.list"),
                *checks,
            ]
        )
    results = run(M.parent, seq, reports / "sweep.json", M)
    check_sweep(d, results)


def check_sweep(d, results):
    links = results[0]["links"]
    if len(links) != LINK_COUNT or any(p["changed"] or not p["found"] for p in links):
        raise ValueError("Review linked designs")
    pairs = 0
    for k, (key, frame) in enumerate(d["poses"].items()):
        p, s, l, a, b = results[1 + 5 * k : 6 + 5 * k]
        if (
            p["conflicts"]
            or p["stopped_by_loop"]
            or p["stopped_by_contact"]
            or s["errors"]
            or s["conflicts"]
        ):
            raise ValueError(key)
        pos = {item["occurrence"]: item["pose"] for item in p["positions"]}
        angles = {item["name"]: item["values"][0]["value"] for item in l["joints"]}
        for j, t, g, _, _ in SIDES:
            out = pos[f"Reducer output:{j}"]
            shaft = pos[f"M3x8 socket cap:{1 + 4 * (j - 1)}"]
            prefix = "" if j == 1 else "Planetary 2:1: "
            if (
                max(abs(a1 - b1) for v in "xyz" for a1, b1 in zip(out[v], shaft[v]))
                > 1e-6
            ):
                raise ValueError((key, g, "coupling"))
            if abs(angles[prefix + "Servo"] - 3 * angles[prefix + "Output"]) > 1e-5:
                raise ValueError((key, g, "ratio"))
            if (
                abs(
                    angles[prefix + "Output"]
                    - t * (frame["q"][j - 1] - d["poses"]["STOW"]["q"][j - 1])
                )
                > 1e-5
            ):
                raise ValueError((key, g, "travel"))
        for chk in (a, b):
            if any(
                chk[f]
                for f in (
                    "skipped_pairs",
                    "pairs_not_checked",
                    "budget_exceeded",
                    "unchecked",
                    "truncated",
                    "pairs_excluded",
                )
            ):
                raise ValueError((key, "incomplete"))
            pairs += chk["pairs_candidate"]
        check_threads(key, a["interferences"] + b["interferences"])
    print(
        "Verified",
        len(links),
        "links,",
        len(d["poses"]),
        "poses,",
        pairs,
        "candidate pairs",
    )


def check_threads(pose, hits):
    """SolidCraft's nominal screw shanks intersect engaged threads only.

    Volumes in mm^3 include catalog tip chamfers. Require every coupling nut
    and every retaining screw exactly once, in each pose.
    """
    expected = {
        ("M3x6 button head", "J1 square journal"): (3, 6.072),
        ("M4x8 socket cap", "J1 square journal"): (1, 24.117),
        ("M4x8 socket cap", "J2 square journal"): (1, 24.117),
        ("M3x16 socket cap", "Lift tower"): (3, 24.126),
        ("M3x16 socket cap", "Reach tower"): (3, 24.126),
        **{("M3x8 socket cap", f"M3 nut {i}"): (2, 4.986) for i in range(1, 5)},
    }
    screws, nuts = set(), set()
    counts = {pair: 0 for pair in expected}
    for hit in hits:
        screw, mate = hit["a"], hit["b"]
        if mate.partition(" (")[0] in {k[0] for k in expected}:
            screw, mate = mate, screw
        pair = screw.partition(" (")[0], mate.partition(" (")[0]
        if (
            pair not in expected
            or screw in screws
            or abs(hit["volume_mm3"] - expected[pair][1]) > 0.01
        ):
            raise ValueError((pose, screw, mate, hit["volume_mm3"]))
        counts[pair] += 1
        screws.add(screw)
        if mate.startswith("M3 nut "):
            nuts.add(mate)
    if len(nuts) != 8 or any(counts[k] != v[0] for k, v in expected.items()):
        raise ValueError((pose, "Unexpected thread engagement", counts))


def package():
    from tools.parts import document

    files = {
        M,
        *((M.parent / v["path"]).resolve() for v in document(M)["links"].values()),
    }
    if len(files) != LINK_COUNT or any(
        not p.is_file() or not p.is_relative_to(S) for p in files
    ):
        raise ValueError("Missing planetary dependencies")
    target = S / (M.stem + ".zip")
    with ZipFile(target, "w", ZIP_DEFLATED) as z:
        for p in sorted(files):
            z.write(p, p.relative_to(S))
    with ZipFile(target) as z:
        if z.testzip() or len(z.namelist()) != len(files):
            raise ValueError("Incomplete package")
    print(target)


def select_stage(build_new):
    """Never overwrite a model still open or a previous successful build."""
    global S, L, M
    stages = sorted(BASE.glob("hardware-[0-9][0-9][0-9][0-9]"))
    verified = [p for p in stages if (p / build_storage.MARK).is_file()]
    if build_new:
        number = int(stages[-1].name[-4:]) + 1 if stages else 1
        S = BASE / f"hardware-{number:04d}"
        BASE.mkdir(parents=True, exist_ok=True)
        if BASE.resolve() != BASE:
            raise ValueError("Unexpected planetary staging directory")
        S.mkdir()
    else:
        S = verified[-1] if verified else BASE / "hardware"
    if S.resolve() != S:
        raise ValueError("Unexpected preview location")
    L = S / "Library/Arm/Planetary"
    M = S / "cad/ARC-07-Planetary.sc"
    return [p for p in [BASE / "hardware", *verified] if p != S and p.is_dir()]


def sync(older):
    if older:
        marker = S / build_storage.MARK
        if build_storage.snapshot(S, live_model=M)[0] != marker.read_text(encoding="ascii"):
            print("Preview changed since verification. Keeping older stages.")
            older = []
    models = {stage / "cad" / M.name for stage in older}
    opened = solidcraft_session.handoff(M, models, LINK_COUNT)
    for stage in older:
        if not (stage / build_storage.MARK).is_file() or any(
            path.is_relative_to(stage) for path in opened
        ):
            continue
        try:
            build_storage.prune_stage(ROOT, stage, apply=True)
        except (ValueError, OSError, subprocess.CalledProcessError) as exc:
            print(f"Kept {stage}: {exc}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--verify", action="store_true")
    modes.add_argument("--sync", action="store_true")
    parser.add_argument(
        "--reducer", type=Path, default=Path.home() / "Downloads" / (RED + ".sc")
    )
    args = parser.parse_args()
    previous = select_stage(not (args.verify or args.sync))
    if args.sync:
        sync(previous)
        sys.exit()
    d = prepare()
    if not args.verify:
        M.parent.mkdir(parents=True, exist_ok=True)
        L.mkdir(parents=True, exist_ok=True)
        reducer = L / (RED + ".sc")
        if not reducer.exists():
            shutil.copyfile(args.reducer, reducer)
        if (
            hashlib.sha256(reducer.read_bytes()).hexdigest()
            != "99951ae9d03dc4688edb9052463000c5069d0e96cd97d122afc38c0862fac57b"
        ):
            raise ValueError("Review the changed reducer interface")
        parts(d)
        build(d)
        verify(d, S)
        package()
        build_storage.check_stage(ROOT, S)
        stamp, _ = build_storage.snapshot(S)
        (S / build_storage.MARK).write_text(stamp, encoding="ascii")
        try:
            sync(previous)
        except OSError as exc:
            print(f"Desktop unavailable, keeping both stages. Retry with --sync. {exc}")
    else:
        with TemporaryDirectory(dir=BASE) as tmp:
            verify(d, Path(tmp))
