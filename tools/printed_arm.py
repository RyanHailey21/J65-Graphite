"""Stage and slice the printed arm against the Rev M mechanism, without dispatch."""

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cad.arm import assembly, command
from cad.drive import ENCODER_EXTRA_BODIES
from Library.Arm.Prototypes.end_effector import (
    CUSTOM,
    build_grip,
    grip_plates,
    install_grip,
)
from Library.Arm.Prototypes.links import (
    DECK,
    DRIVE,
    FIT,
    GOLD,
    LEFT,
    LEVEL2,
    PETG,
    RIGHT,
    ROD_SECTION,
    TIE,
    TIE_H,
    UPPER_SECTION,
    deck,
    rod,
    tie,
    upper,
)
from Library.Arm.Prototypes.plates import PLATES, REV, RODS, UPPER, WRIST, plate_name
from Library.Arm.Prototypes.splice import Splice
from tools.arc import review, run, stage
from tools.arm_slices import prepare
from tools.forearm import (
    ELBOW,
    PART,
    SLEEVE,
    layout,
    require_clear,
    split_part,
)
from tools.forearm import WRIST as FORK
from tools.parts import live_links
from tools.solidcraft_cli import solidcraft_cli


def make_structure(data, root):
    parts = root / "Library/Arm/Parts"
    parts.mkdir(parents=True, exist_ok=True)
    stations, face = configure(data)
    span = data["axes"]["L2"]
    recipes = {
        LEFT: upper(LEFT, span, stations),
        RIGHT: upper(RIGHT, span, stations),
        TIE: tie(2 * (face - 3)),
        DRIVE: rod(DRIVE, span),
        LEVEL2: rod(LEVEL2, data["axes"]["L3"]),
    }
    for name, cmds in recipes.items():
        result = run(
            parts,
            cmds,
            root / (name + ".json"),
            save=parts / (name + ".sc"),
            measure=True,
        )
        if result["body_count"] != 1 or not result["bodies"][0]["closed"]:
            raise ValueError(name)
    base_plate(root)


def configure(data):
    parts = data["parts"]
    positions = {p["name"]: p["local"][3::4] for p in parts}
    xs = [positions["UA_Standoff_D8_" + str(i)][0] for i in range(2)]
    face = abs(positions["Upper_Arm_L_CF3"][1]) + 1.5
    for p in parts:
        n = p["name"]
        if n == "Base_Plate":
            new = DECK
        elif n in ("Upper_Arm_L_CF3", "Upper_Arm_R_CF3"):
            s = -1 if n == "Upper_Arm_L_CF3" else 1
            new = LEFT if s < 0 else RIGHT
            p["local"] = [1, 0, 0, 0, 0, 0, -s, s * face, 0, s, 0, 0]
        elif n.startswith("UA_Standoff_D8_"):
            p["local"][11] = -TIE_H / 2
            new = TIE
        elif p["group"] in ("ROD_AB", "ROD1", "ROD2") and p["path"] in (
            "Parts/Rod_AB_CF3.sc",
            "Parts/Rod_2_CF4.sc",
        ):
            new = LEVEL2 if p["group"] == "ROD2" else DRIVE
            y = p["local"][7]
            # The first leveling rod rises outboard to clear the moving rocker.
            s = 1 if p["group"] == "ROD1" or y > 0 else -1
            p["local"] = [
                1,
                0,
                0,
                0,
                0,
                0,
                -s,
                y + s * (2 if new == LEVEL2 else 1.5),
                0,
                s,
                0,
                0,
            ]
        else:
            continue
        p.update(path=f"Parts/{new}.sc", kind="PRINT", source=f"{REV} PETG prototype")
    return xs, face


def base_plate(root):
    src = ROOT / "Library/Arm/Parts"
    dst = root / "Library/Arm/Parts"
    dst.mkdir(parents=True, exist_ok=True)
    # The optional display tie extends below the bonded surface of the purchased clip.
    # Trim that protrusion on the staged copy only. Preserve pad position and catalogue.
    clip = "Catalog/Cable_Clip_Base_0.sc"
    clip_file = dst.parent / clip
    clip_file.parent.mkdir(exist_ok=True)
    run(
        src,
        [
            command(
                "solid.box",
                targets=["020"],
                corner=[-11, -11, -4.2],
                length=22,
                width=22,
                height=1,
                operation="cut",
                name="Seat display loop at pad",
            )
        ],
        root / "clip.json",
        src.parent / clip,
        clip_file,
        measure=True,
    )
    n, old, cmds = DECK, "Base_Plate", deck()
    result = run(
        src,
        cmds,
        root / (n + ".json"),
        src / (old + ".sc"),
        dst / (n + ".sc"),
        measure=True,
    )
    if result["body_count"] != 1 or not result["bodies"][0]["closed"]:
        raise ValueError(n)
    print(n, result["bodies"][0]["volume_mm3"], flush=True)


def prototype_commands(data):
    """Resolve fit substitutions for both CAD and offline guide validation."""
    for p in data["parts"]:
        name = Path(p["path"]).stem
        if name in (LEFT, RIGHT, DRIVE, LEVEL2, PART):
            blank = "Forearm" if name == PART else name
            p.update(
                path=f"../../print/{blank}-fit.sc", solids=3, source=f"{REV} snap fit"
            )
    install_grip(data)
    return assembly(data)


def fixed_commands(data):
    """Use the same ground placements as the full assembly, without its moving links."""
    return [c for c in assembly(data)
            if (c["command"] == "component.create" and c["params"]["name"] == "GROUND")
            or (c["command"] == "component.insert_design" and c["params"]["parent"] == "GROUND")]


def assemble(root, data, *, staged_drive=False, fixed_only=False):
    # A drive preview already contains its own J65 and linked actuator parts.
    work = root / "cad" if staged_drive else stage(ROOT / "cad/J65.sc", root).parent
    commands = fixed_commands(data) if fixed_only else prototype_commands(data)
    for path in {
        i["params"]["path"]
        for i in commands
        if i["command"] == "component.insert_design"
    }:
        dest = work / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        if staged_drive and dest == work / "J65.sc":
            continue
        if dest.stem.endswith("-fit") or dest.stem in (
            LEFT,
            RIGHT,
            TIE,
            DRIVE,
            LEVEL2,
            DECK,
            "Cable_Clip_Base_0",
            *CUSTOM,
        ):
            continue
        shutil.copyfile(ROOT / "cad" / path, dest)
    model = work / ("Fixed-base.sc" if fixed_only else f"{REV}.sc")
    camera = {
        "target": [-300, 0, 318],
        "yaw": -3.28,
        "pitch": 0.56,
        "distance": 845,
        "fov": 0.53,
    }
    commands += [
        command("view.save", name="Printed structure", camera=camera),
        command(
            "view.save",
            name="Gripper forks",
            camera={
                "target": [-50, 0, 395],
                "yaw": -2.44,
                "pitch": 0.59,
                "distance": 342,
                "fov": 0.53,
            },
        ),
        command("view.set_home", camera=camera),
    ]
    report = run(work, commands, root / "solids.json", save=model, measure=True)
    expected = 536 + (2*ENCODER_EXTRA_BODIES if staged_drive else 0)
    if (not fixed_only and report["body_count"] != expected) or not all(b["closed"] for b in report["bodies"]):
        raise ValueError("Check solid count")
    print(model, flush=True)
    return model


def candidate_names(report):
    names = [
        b["name"]
        for b in report["bodies"]
        if b["name"].split(" (")[0]
        in (
            LEFT,
            RIGHT,
            TIE,
            DRIVE,
            LEVEL2,
            ELBOW,
            FORK,
            SLEEVE,
            "Splice",
            DECK,
            *CUSTOM,
        )
    ]
    if len(names) != 42:
        raise ValueError(names)
    pivots = [
        b["name"]
        for b in report["bodies"]
        if b["name"].startswith(("001 (JAW_", "001 (LK_", "028 (HEAD:"))
    ]
    if len(pivots) != 16:
        raise ValueError(f"Review the gripper pivot names: {pivots}")
    return names + pivots


def inspect_cli(cli, model, cmds, path, measure=False):
    args = [
        str(cli),
        "run",
        "-",
        "--in",
        str(model),
        "--quiet",
        "--json-out",
        str(path),
    ]
    if not measure:
        args.append("--results")
    result = subprocess.run(
        args,
        cwd=model.parent,
        input=json.dumps({"commands": cmds}),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    log = path.with_suffix(".log")
    log.write_text(result.stdout, encoding="utf-8")
    if result.returncode:
        tail = "\n".join(result.stdout.strip().splitlines()[-8:])
        raise RuntimeError(
            f"SolidCraft inspection of {path.stem} exited with {result.returncode}. "
            f"See {log}\n{tail}"
        )
    return json.loads(path.read_bytes())


def compare_saved(report, sample, count):
    """Reject dropped links, shifted bodies or changes in the saved solid geometry."""
    def values(result):
        bodies = result["bodies"]
        if (len(bodies) != count or result["body_count"] != count
                or not all(b["closed"] for b in bodies)):
            raise ValueError("Incomplete assembly")
        return {
            b["name"]: [*b["center_of_mass"], b["volume_mm3"],
                        *b["bbox"]["min"], *b["bbox"]["max"]]
            for b in bodies
        }

    a, b = values(report), values(sample)
    if (len(a) != count or a.keys() != b.keys()
            or any(not abs(x - y) <= 1e-5 for k in a for x, y in zip(a[k], b[k], strict=True))):
        raise ValueError("Reopened assembly does not match")


def check_setup(root, cli):
    model = root / f"cad/{REV}.sc"
    report = json.loads((root / "solids.json").read_bytes())
    sample = inspect_cli(cli, model, [], root / "reopened.json", True)

    compare_saved(report, sample, 536)
    return command(
        "inspect.interference", bodies=candidate_names(report), against="*", budget_s=90
    )


def sweep(model, root, data, cli, check):
    cmds = []
    for i in range(1, len(data["poses"])):
        cmds.extend(
            [
                command("motion.play", study="Inspection", step=i),
                command("joint.solve"),
                check,
            ]
        )
    results = inspect_cli(cli, model, cmds, root / "sweep.json")
    reports = [json.loads((root / "pilot.json").read_bytes())[0]]
    for i, n in enumerate(list(data["poses"])[1:]):
        group = slice(3 * i, 3 * i + 3)
        frame, solve, item = results[group]
        if item["budget_exceeded"] and not item["count"]:
            # Repeat only the incomplete pose. Preserve both inspection receipts.
            frame, solve, item = inspect_cli(
                cli, model, cmds[group], root / f"repeat-{i+1}.json"
            )
        if (
            frame["conflicts"]
            or frame["stopped_by_loop"]
            or frame["stopped_by_contact"]
            or solve["errors"]
            or solve["conflicts"]
        ):
            raise ValueError(n)
        reports.append(item)
    for n, r in zip(data["poses"], reports):
        if r["count"]:
            print(
                n,
                [
                    (b["a"], b["b"], round(b["volume_mm3"], 3))
                    for b in r["interferences"]
                ],
            )
    for r in reports:
        if r["checked"] != len(check["params"]["bodies"]):
            raise ValueError("Incomplete arm selection")
        require_clear(r)
    print(
        f"{len(reports)} poses, {sum(r['pairs_candidate'] for r in reports)} candidate pairs clear"
    )


def check_lock(cli, model, halves, sleeve):
    """Check seated clearance and prove the square faces obstruct axial pullout."""
    commands = [command("inspect.interference")]
    for i, half in zip((-1, 1), halves):
        commands.append(command("solid.move", bodies=[half], translate=[0.6 * i, 0, 0]))
    commands.append(command("inspect.interference"))
    result = inspect_cli(cli, model, commands, model.with_suffix(".lock.json"))
    require_clear(result[0])
    forced = result[-1]
    hits = forced["interferences"]
    if (
        len(hits) != 2
        or {frozenset((v["a"], v["b"])) for v in hits}
        != {frozenset((half, sleeve)) for half in halves}
        or min(v["volume_mm3"] for v in hits) < 0.5
    ):
        raise ValueError(f"{model}: no positive retention {hits}")
    require_clear(dict(forced, count=0))


def fabricate(root, cli, *, plates_needed=True):
    """Derive two printable banks from the same solids used on the arm."""
    parts = root / "Library/Arm/Parts"
    folder = root / "print"
    folder.mkdir(exist_ok=True)

    def inspect_fit(model, halves, sleeve):
        check_lock(cli, model, halves, sleeve)

    split_part(folder, inspect_fit, plates_needed=plates_needed)
    for name in [LEFT, RIGHT, DRIVE, LEVEL2]:
        wide = name in (LEFT, RIGHT)
        seam = 184 if wide else (175 if name == LEVEL2 else 170)
        pitch = 36 if wide else 23
        params = UPPER_SECTION if wide else ROD_SECTION
        socket = "Splice"
        cmds = [
            command(
                "solid.split_body",
                body=name,
                plane={"origin": [seam, 0, 0], "normal": [1, 0, 0]},
                keep_name_at=[10, 0, 1],
                name="Print split",
            )
        ]
        halves = [name, name + " (1)"]
        cmds += Splice.link(seam, params).build(halves, socket)
        cmds.extend(
            [
                command(
                    "material.assign",
                    bodies=[name, name + " (1)", socket],
                    material=PETG,
                ),
                command("appearance.assign", bodies=[socket], color=GOLD),
            ]
        )
        pair = folder / (name + "-fit.sc")
        result = run(
            folder,
            cmds,
            folder / (name + "-fit.json"),
            parts / (name + ".sc"),
            pair,
            measure=True,
        )
        if len(result["bodies"]) != 3 or not all(b["closed"] for b in result["bodies"]):
            raise ValueError(name)
        inspect_fit(pair, halves, socket)
        if not plates_needed:
            continue
        if name == LEFT:
            detail = [
                command("solid.move", bodies=[half], translate=[dx, 0, 0])
                for half, dx in zip(halves, (-27, 27))
            ]
            camera = {
                "target": [seam, 0, 4],
                "yaw": -0.38,
                "pitch": 0.56,
                "distance": 123,
                "fov": 0.53,
            }
            detail.append(command("view.set_home", camera=camera))
            run(
                folder,
                detail,
                folder / "lock-detail.json",
                pair,
                folder / f"{REV}-Lock.sc",
            )
            print(folder / f"{REV}-Lock.sc", flush=True)
        # Rear and tip side by side. The sleeve lies flat with the long axis in XY.
        moves = [
            command(
                "solid.move", bodies=[name + " (1)"], translate=[-seam - 10, -pitch, 0]
            ),
            command("solid.remove", bodies=[socket]),
        ]
        run(
            folder, moves, folder / (name + "-nest.json"), pair, folder / (name + ".sc")
        )
        if name in (LEFT, DRIVE):
            key = "Upper-splice" if wide else "Rod-splice"
            run(
                folder,
                [
                    command("solid.remove", bodies=[name, name + " (1)"]),
                    command(
                        "solid.move",
                        bodies=[socket],
                        translate=[-seam, 0, -(0.84 + FIT)],
                    ),
                ],
                folder / (key + ".json"),
                pair,
                folder / (key + ".sc"),
            )
    if plates_needed:
        nest_links(folder, parts)


def nest_links(folder, parts):
    for plate, positions in [
        (
            UPPER,
            [
                (LEFT, 29, 26),
                (RIGHT, 101, 26),
                (TIE, 166, 56),
                (TIE, 166, 159),
                ("Upper-splice", 194, 65),
                ("Upper-splice", 194, 135),
            ],
        ),
        (
            RODS,
            [(DRIVE, 23, 27), (DRIVE, 69, 27), (DRIVE, 115, 27), (LEVEL2, 161, 27)]
            + [("Rod-splice", 204, y) for y in (32, 84, 136, 188)],
        ),
    ]:
        items = []
        for n, x, y in positions:
            tie = n == TIE
            path = (parts if tie else folder) / (n + ".sc")
            items.append(
                command(
                    "component.insert_design",
                    path=str(path.relative_to(folder)).replace(chr(92), "/")
                    if not tie
                    else "../Library/Arm/Parts/" + n + ".sc",
                    reuse=True,
                    name=n,
                    translate=[x, y, 0],
                    axis=[0, 0, 1],
                    angle="0 deg" if tie else "90 deg",
                )
            )
        items.append(
            command(
                "view.set_home",
                camera={
                    "target": [110, 110, 0],
                    "yaw": 0,
                    "pitch": 1.56,
                    "distance": 480,
                    "fov": 0.53,
                },
            )
        )
        prefix = plate_name(plate)
        result = run(
            folder,
            items,
            folder / (prefix + ".json"),
            save=folder / (prefix + ".sc"),
            measure=True,
        )
        validate_plate(result["bodies"], 8 if plate == UPPER else 12)
        run(
            folder,
            [
                command(
                    "file.export", path=str(folder / (prefix + ".stl")), overwrite=True
                )
            ],
            folder / (prefix + "-export.json"),
            folder / (prefix + ".sc"),
        )
        print(prefix, len(result["bodies"]), "pieces", flush=True)


def validate_plate(bodies, count):
    if len(bodies) != count:
        raise ValueError("Missing print parts")
    boxes = []
    for b in bodies:
        lo, hi = b["bbox"]["min"], b["bbox"]["max"]
        if (
            not b["closed"]
            or abs(lo[2]) > 0.001
            or lo[0] < 5
            or lo[1] < 0
            or hi[0] > 215
            or hi[1] > 220
        ):
            raise ValueError(b)
        for n, p, q in boxes:
            if max(max(lo[i] - q[i], p[i] - hi[i]) for i in (0, 1)) < 3.99:
                raise ValueError((n, b["name"], p, q, lo, hi))
        boxes.append((b["name"], lo, hi))


def accessories(root):
    folder = root / "print"
    folder.mkdir(exist_ok=True)
    target = folder / (plate_name(DECK) + ".stl")
    run(
        folder,
        [
            command("solid.move", bodies=[DECK], translate=[0, 0, 2.5]),
            command("file.export", path=str(target), overwrite=True),
        ],
        folder / (DECK + ".json"),
        root / "Library/Arm/Parts" / (DECK + ".sc"),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="stage under build/ (default: revision/review)"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--slice-only",
        action="store_true",
        help="reuse staged STLs without opening CAD",
    )
    mode.add_argument(
        "--cad-only", action="store_true", help="skip analysis slices and packaging"
    )
    parser.add_argument(
        "--wrist", action="store_true", help="only the two wrist plates, no arm sweep"
    )
    parser.add_argument("--slicer", type=Path, help="PrusaSlicer CLI executable")
    parser.add_argument(
        "--skip-guide", action="store_true", help="Skip the guide after a full build"
    )
    parser.add_argument(
        "--inspection-cli",
        type=Path,
        help="optional compatible read-only SolidCraft CLI",
    )
    args = parser.parse_args()
    default = ROOT / "build" / REV.lower() / ("wrist" if args.wrist else "review")
    root = (ROOT / (args.output or default)).resolve()
    if (ROOT / "build").resolve() not in root.parents or (
        not args.slice_only and any(root.rglob(".~*.sc.lock"))
    ):
        parser.error("Choose a closed stage under build/")
    if args.slice_only:
        prepare(root, WRIST if args.wrist else PLATES, args.slicer)
        return
    data = layout()
    if args.wrist:
        build_grip(data, root, run)
        grip_plates(root, run, validate_plate)
        if not args.cad_only:
            prepare(root, WRIST, args.slicer)
        return
    make_structure(data, root)
    cli = args.inspection_cli.resolve() if args.inspection_cli else solidcraft_cli()
    fabricate(root, cli)
    accessories(root)
    build_grip(data, root, run)
    grip_plates(root, run, validate_plate)
    model = assemble(root, data)
    review(model, data, list(data["poses"]))
    live_links(model.with_name("J65.sc"))
    check = check_setup(root, cli)
    t = time.monotonic()
    pilot = inspect_cli(cli, model, [check], root / "pilot.json")[0]
    require_clear(pilot)
    print(f"STOW clear after {time.monotonic() - t:.1f} seconds", flush=True)
    sweep(model, root, data, cli, check)
    if not args.cad_only:
        prepare(root, PLATES, args.slicer)
        if not args.skip_guide:
            target = (
                ROOT / "build/guide" if root == default.resolve() else root / "guide"
            )
            subprocess.run(
                [
                    "uv",
                    "run",
                    "--upgrade",
                    ROOT / "tools/build_guide.py",
                    "--model",
                    model,
                    "--out",
                    target,
                    "--edition",
                    REV,
                ],
                check=True,
                cwd=ROOT,
            )


if __name__ == "__main__":
    main()
