"""Build or inspect the linked SolidCraft arm without editing the physical baseline."""

import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cad.arm import LAYOUT, assembly, command, multiply
from cad.drive import ACTIVE
from tools.solidcraft_cli import solidcraft_cli
from tools.parts import document, live_links, MODULES

MODEL = ROOT / "cad/ARC.sc"
STAGE = ROOT / "build/arm"


def run(folder, commands, result, source=None, save=None, measure=False):
    args = [solidcraft_cli(), "run", "-", "--quiet", "--json-out", result]
    if not measure:
        args += ["--results"]
    if source:
        args += ["--in", source]
    if save:
        args += ["--save", save]
    subprocess.run(
        args,
        cwd=folder,
        input=json.dumps(dict(commands=commands)),
        text=True,
        check=True,
    )
    return json.loads(result.read_bytes())


def check_frame(data, name, results):
    frame, solve, *drives = results
    if (
        frame["conflicts"]
        or frame["stopped_by_loop"]
        or frame["stopped_by_contact"]
        or solve["conflicts"]
        or solve["errors"]
    ):
        raise ValueError(f"{name}: motion stopped or conflicted")
    poses = {x["occurrence"]: x["pose"] for x in frame["positions"]}
    expected = data["poses"][name]
    for group, matrix in data["poses"]["STOW"]["frames"].items():
        p = poses[group + ":1"]
        transform = [p[k][i] for i in range(3) for k in ("x", "y", "z", "origin")]
        actual = multiply(transform, matrix)
        if max(abs(a - b) for a, b in zip(actual, expected["frames"][group])) > 1e-5:
            raise ValueError(f"{name}: wrong placement of {group}")
    # The opposite shoulder axes reverse the sign of one output.
    lift, reach = expected["q"][:2]
    for i, angle in enumerate([180 - lift, reach]):
        for j, target in enumerate([angle, -ACTIVE.ratio * angle]):
            part = drives[2 * i + j]
            m = part["placement"]["in_parent"]["matrix"]
            actual = math.degrees(math.atan2(m[1][0], m[0][0]))
            if abs(math.remainder(actual - target, 360)) > 1e-5:
                raise ValueError(
                    f"{name}: {part['name']} at {actual}, expected {target}"
                )


def shoulder_metrics(source, folder):
    copy = folder / source.name
    shutil.copyfile(source, copy)
    result = run(folder, [], folder / "measure.json", copy, measure=True)
    bodies = result["bodies"]
    if len(bodies) != 1 or not bodies[0]["closed"]:
        raise ValueError(f"{source}: expected one closed solid")
    body = bodies[0]
    return [*body["bbox"]["min"], *body["bbox"]["max"],
            *body["center_of_mass"], body["volume_mm3"]]


def check_shoulders(library):
    """Compare independent copies without opening the sealed files in place."""
    with tempfile.TemporaryDirectory() as tmp:
        for side in "LR":
            name = f"Shoulder-{side}.sc"
            sealed = shoulder_metrics(library / "ARC" / name, Path(tmp))
            active = shoulder_metrics(library / "Arm/Parts" / name, Path(tmp))
            if len(active) != 10 or not all(
                math.isclose(a, b, rel_tol=0, abs_tol=1e-5)
                for a, b in zip(active, sealed, strict=True)
            ):
                raise ValueError(f"{name}: bounds, center or volume differ from Rev M")
    print("Both shoulder frames match Rev M bounds, centers and volumes.")


def review(model, data, names, save=None):
    if save is None:
        check_shoulders(ROOT / "Library")
    commands = [command("component.links")]
    for name in names:
        commands.append(
            command(
                "motion.play", study="Inspection", step=list(data["poses"]).index(name)
            )
        )
        # Refresh both flexible drive subassemblies after moving the arm.
        commands.append(command("joint.solve"))
        commands.extend(
            command("occurrence.properties", occurrence=f"{part}:{side}")
            for side in (1, 2)
            for part in ("Load", "Crank")
        )
    results = run(
        model.parent, commands, model.parent.parent / "review.json", model, save
    )
    links = results[0]["links"]
    if len(links) != len(document(model)["links"]) or any(
        not p["found"] or p["changed"] for p in links
    ):
        raise ValueError("Missing or stale arm links")
    for i, name in enumerate(names):
        check_frame(data, name, results[1 + 6 * i : 7 + 6 * i])
    print(
        f"{len(links)} links current, {len(names)} poses checked including both drive inputs and outputs."
    )


def stage(model, folder=STAGE):
    # Copy only the linked documents. Preserve relative paths and test portability.
    pending = [model, *(ROOT / "Library" / name for name in MODULES)]
    copied = set()
    while pending:
        source = pending.pop()
        if source in copied:
            continue
        dest = folder / source.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        copied.add(source)
        for link in document(source).get("links", {}).values():
            pending.append((source.parent / link["path"]).resolve())
    return folder / model.relative_to(ROOT)


def build(data):
    folder = stage(ROOT / "cad/J65.sc").parent
    commands = assembly(data)
    copied = set()
    for item in commands:
        if item["command"] != "component.insert_design":
            continue
        path = item["params"]["path"]
        if path in copied:
            continue
        copied.add(path)
        src = (ROOT / "cad" / path).resolve()
        src.relative_to(ROOT)
        dest = folder / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
    model = folder / "ARC.sc"
    output = run(folder, commands, STAGE / "solids.json", save=model, measure=True)
    bodies = output["bodies"]
    if len(bodies) != 556 or not all(b["closed"] for b in bodies):
        raise ValueError("Rev M requires 556 closed solids")
    print("556 closed solids")
    return model


def main():
    data = json.loads(LAYOUT.read_bytes())
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--build", action="store_true", help="rebuild under build/arm and review"
    )
    group.add_argument(
        "--review", action="store_true", help="review the saved arm (default)"
    )
    group.add_argument(
        "--pose", choices=list(data["poses"]), help="save a solved inspection copy"
    )
    args = parser.parse_args()
    model = build(data) if args.build else stage(MODEL, ROOT / "build/arm-review")
    if args.pose:
        output = model.with_name(args.pose + ".sc")
        review(model, data, [args.pose], output)
        print(output)
    else:
        live_links(model.with_name("J65.sc"))
        review(model, data, list(data["poses"]))
        print(model)


if __name__ == "__main__":
    main()
