"""Stage the ARC-07 arm with the original Rev B all-servo base in SolidCraft."""

import argparse
import json
import math
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cad.arm import assembly, command, multiply
from tools.arc import run
from tools.printed_arm import (
    compare_saved,
    configure,
    inspect_cli,
    layout,
    prototype_commands,
)
from tools.solidcraft_cli import solidcraft_cli

NAME = "ARC-07-Servo"
STAGE = ROOT / "build/arc-07/servo-fit"
OLD = {"J1_Output_Hub", "J2_Output_Hub_Journal", "BHCS_M4x8_hub_J1", "BHCS_M4x8_hub_J2"}
COLORS = {"pla": "#196C76", "pom": "#DF742E", "alu": "#A6BACB"}
CATALOG = {
    "J1_Servo_STS3215": "J3_Wrist_Servo_STS3215",
    "J2_Servo_STS3215": "J3_Wrist_Servo_STS3215",
    "Servo_Horn_STS_J1": "Servo_Horn_25T_pitch",
    "Servo_Horn_STS_J2": "Servo_Horn_25T_pitch",
    "SHCS_M4x8_hub_J1": "SHCS_M4x8_crank",
    "SHCS_M4x8_hub_J2": "SHCS_M4x8_crankL",
}


def extract(arc, folder, pin):
    def git(*args):
        return subprocess.check_output(["git", "-C", arc, *args], text=True).strip()

    if git("rev-parse", "HEAD") != pin or git("status", "--porcelain"):
        raise ValueError("Expected clean ARC checkout at " + pin)
    folder.mkdir(parents=True, exist_ok=True)
    with (folder.parent / "export.log").open("w") as log:
        subprocess.run(
            [
                sys.executable,
                "-I",
                arc / "cad/tools/run.py",
                "--base-drive",
                "GEARED",
                "--build",
                "PRINTED",
                "--grip",
                "FOURBAR",
                ROOT / "tools/migration/servo_reference.py",
                arc,
                folder,
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )


def definition(p):
    n = p["name"]
    stock = CATALOG.get(n)
    if n.startswith("PAN_M2x12_"):
        stock = "PAN_M2x12_J3_0"
    if n.startswith("BHCS_M3x8_pinion_"):
        stock = "BHCS_M3x8_UA_st_0L"
        if "_J1_" in n:
            p["local"] = multiply(p["local"], [-1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1, 0])
    return ("Catalog/" + stock if stock else "Servo/" + n) + ".sc"


def convert(p):
    # Keep an imported solid for each legacy part, including the handed gears.
    src = STAGE / "source" / (p["name"] + ".step")
    dst = STAGE / "Library/Arm" / p["path"]
    report = src.with_suffix(".json")
    raw = run(STAGE, [], report, src, measure=True)
    cmds = [
        command(
            "appearance.assign",
            color=COLORS[p["color"]],
            bodies=[b["name"] for b in raw["bodies"]],
        )
    ]
    result = run(STAGE, cmds, report, src, dst, measure=True)
    b = result["bodies"]
    if (
        len(b) != p["solids"]
        or not all(x["closed"] for x in b)
        or not math.isclose(sum(x["volume_mm3"] for x in b), p["volume"], rel_tol=1e-5)
    ):
        raise ValueError(
            (p["name"], p["volume"], [(x["closed"], x["volume_mm3"]) for x in b])
        )
    print("Converted", p["name"], flush=True)


def rotation(center, angle):
    x, z = center
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return [c, 0, -s, x - c * x + s * z, 0, 1, 0, 0, s, 0, c, z - s * x - c * z]


def setup(data, ref):
    gear = ref["gear"]
    if (gear["z_gear"], gear["z_pinion"], gear["module"], gear["face"]) != (
        54,
        18,
        2,
        9,
    ):
        raise ValueError("Unexpected Rev B gearset")
    if ref["shoulder"] != [data["axes"]["SX"], data["axes"]["SZ"]] or not math.isclose(
        math.dist(ref["pinion"], ref["shoulder"]), 72.30
    ):
        raise ValueError("Check shoulder axes")
    configure(data)
    prototype_commands(
        data
    )  # Resolve the shared gripper hardware before replacing hubs.
    if {p["name"] for p in data["parts"] if p["name"] in OLD} != OLD:
        raise ValueError("Review the J65 hub set")
    data["parts"] = [p for p in data["parts"] if p["name"] not in OLD]
    for p in ref["parts"]:
        p["path"] = definition(p)
    data["parts"].extend(ref["parts"])
    for pose in data["poses"].values():
        for j, angle in enumerate((pose["q"][0], pose["q"][1] + 180), 1):
            # Pinions were clocked for zero output angles. Keep both horns,
            # four screws and teeth together as the external gears counterrotate.
            pose["frames"][f"PINION{j}"] = rotation(ref["pinion"], -3 * angle)
    commands = []
    for op in assembly(data):
        p = op["params"]
        if op["command"] == "component.insert_design" and (
            p["path"] == "J65.sc"
            or p["name"] in ("Shoulder L", "Shoulder R", "ARC sleeve")
        ):
            continue
        if op["command"] == "joint.motion_link" and p["a"] in ("Lift", "Reach"):
            j = 1 if p["a"] == "Lift" else 2
            x, z = ref["pinion"]
            commands.append(
                command(
                    "joint.as_built",
                    name=f"Servo {j}",
                    type="revolute",
                    a="GROUND",
                    b=f"PINION{j}",
                    at={"occurrence": "GROUND", "point": [x, 0, z], "z": [0, -1, 0]},
                )
            )
            op = command("joint.motion_link", a=p["a"], b=f"Servo {j}", ratio=-3)
        if op["command"] == "view.save" and p["name"] == "Twin shoulder drives":
            p["camera"].update(
                target=[-137, 0, 189], yaw=-2.04, pitch=0.39, distance=685
            )
        commands.append(op)
    if sum(op["command"] == "component.insert_design" for op in commands) != len(
        data["parts"]
    ):
        raise ValueError("Unexpected extra assembly links")
    return commands


def build(data, cmds, ref, source):
    work = STAGE / "cad"
    work.mkdir(exist_ok=True)
    (STAGE / "Library/Arm/Servo").mkdir(parents=True, exist_ok=True)
    for path in {
        op["params"]["path"]
        for op in cmds
        if op["command"] == "component.insert_design"
    }:
        if path.startswith("../Library/Arm/Servo/"):
            continue
        dest = (work / path).resolve()
        if not dest.is_relative_to(STAGE):
            raise ValueError(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / "cad" / path, dest)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(
            pool.map(
                convert, [p for p in ref["parts"] if p["path"].startswith("Servo/")]
            )
        )
    model = work / (NAME + ".sc")
    report = run(work, cmds, STAGE / "solids.json", save=model, measure=True)
    print("Saved", model, report["body_count"], flush=True)
    return model


def check_poses(data, results):
    links = results[0]["links"]
    if len(links) != 89 or any(p["changed"] or not p["found"] for p in links):
        raise ValueError("Missing or stale servo assembly link")
    for k, (name, frame) in enumerate(data["poses"].items()):
        p, s = results[1 + 2 * k : 3 + 2 * k]
        if any(
            (
                p["conflicts"],
                p["stopped_by_loop"],
                p["stopped_by_contact"],
                s["errors"],
                s["conflicts"],
            )
        ):
            raise ValueError(name)
        poses = {x["occurrence"]: x["pose"] for x in p["positions"]}
        for group, matrix in data["poses"]["STOW"]["frames"].items():
            pos = poses[group + ":1"]
            actual = multiply(
                [pos[f][i] for i in range(3) for f in ("x", "y", "z", "origin")], matrix
            )
            if (
                max(
                    abs(x - y)
                    for x, y in zip(actual, frame["frames"][group], strict=True)
                )
                > 1e-5
            ):
                raise ValueError(f"{name}: wrong frame for {group}")
    print(
        len(links),
        "current links,",
        len(data["poses"]),
        "poses including pinion phases",
        flush=True,
    )


def verify(model, data, cli):
    from tools.forearm import require_clear

    def inspect(label, commands, measure=False, engine=cli):
        return inspect_cli(engine, model, commands, STAGE / (label + ".json"), measure)

    report = json.loads((STAGE / "solids.json").read_bytes())
    compare_saved(report, inspect("reopened", [], True), 304)
    print("304 closed solids match after reopening", flush=True)
    cmds = [command("component.links")]
    for i in range(len(data["poses"])):
        cmds.extend(
            [command("motion.play", study="Inspection", step=i), command("joint.solve")]
        )
    check_poses(data, inspect("review", cmds, engine=solidcraft_cli()))
    # Include every changed frame, gear, hub, bearing and spacer against
    # the complete arm. Internal intersections of the vendor servo model
    # and case screw threads do not involve these parts.
    parts = [
        b["name"]
        for b in report["bodies"]
        if b["name"].startswith(
            (
                "Shoulder_Frame_",
                "Pinion_m2_",
                "Drive_Gear_m2_",
                "Brg_6804_",
                "J1_Output_Hub",
                "J2_Output_Hub",
                "Spacer_6804_",
            )
        )
    ]
    if len(parts) != 14:
        raise ValueError(parts)
    check = command("inspect.interference", bodies=parts, against="*", budget_s=100)
    result = inspect("pilot", [check])[0]
    require_clear(result)
    print("Base STOW check passed", result["pairs_candidate"], "pairs", flush=True)
    sweep = []
    for i in range(1, len(data["poses"])):
        sweep.extend(
            [
                command("motion.play", study="Inspection", step=i),
                command("joint.solve"),
                check,
            ]
        )
    total = result["pairs_candidate"]
    results = inspect("sweep", sweep)
    for i, name in enumerate(list(data["poses"])[1:]):
        p, s, r = results[3 * i : 3 * i + 3]
        if (
            p["conflicts"]
            or p["stopped_by_loop"]
            or p["stopped_by_contact"]
            or s["errors"]
            or s["conflicts"]
        ):
            raise ValueError(name)
        require_clear(r)
        total += r["pairs_candidate"]
    print("Base checks passed", total, "candidate pairs", flush=True)


def package(model):
    """Ship only the assembly and its actual links, including the five split links."""
    from tools.parts import document

    links = document(model)["links"].values()
    files = {model, *((model.parent / item["path"]).resolve() for item in links)}
    if len(files) != 90 or any(
        not f.is_relative_to(STAGE) or not f.is_file() for f in files
    ):
        raise ValueError("Unexpected servo assembly dependencies")
    target = STAGE / (NAME + ".zip")
    with ZipFile(target, "w", ZIP_DEFLATED) as bundle:
        for f in sorted(files):
            bundle.write(f, f.relative_to(STAGE))
    with ZipFile(target) as bundle:
        if bundle.testzip() or len(bundle.namelist()) != len(files):
            raise ValueError("Incomplete servo archive")
    print(target)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--arc", type=Path, default=ROOT.parent / "arc-engineer-arm")
    ap.add_argument("--prototype", type=Path, default=ROOT / "build/arc-07/review")
    ap.add_argument("--inspection-cli", type=Path)
    args = ap.parse_args()
    data = layout()
    if any(STAGE.rglob(".~*.sc.lock")):
        raise ValueError("Close the servo preview before rebuilding")
    extract(args.arc.resolve(), STAGE / "source", data["source"])
    ref = json.loads((STAGE / "source/servo.json").read_bytes())
    commands = setup(data, ref)
    model = build(data, commands, ref, args.prototype.resolve())
    verify(
        model,
        data,
        args.inspection_cli.resolve() if args.inspection_cli else solidcraft_cli(),
    )
    package(model)


if __name__ == "__main__":
    main()
