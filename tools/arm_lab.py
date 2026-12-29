"""Plan ARC fit plates. Only --prepare records slices. Never contacts a printer."""

import argparse
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import itertools

from Library.Arm.Prototypes.plates import (
    CRADLE,
    DECK,
    FOREARM,
    FORKS,
    PLATES,
    REV,
    RODS,
    UPPER,
    plate_name,
    support_mode,
)
from tools import arm_spares, forearm
from tools.arc import run
from tools.arm_slices import digest, settings
from tools.print_status import report
from tools.printed_arm import command, validate_plate

BUILD = ROOT / "build" / REV.lower()
TEMPS = {"PETG": (240, 240, 75, 75), "PLA": (210, 205, 65, 60)}


@dataclass(frozen=True)
class Job:
    plate: str
    name: str
    printer: str
    material: str
    pieces: int
    layer: float = 0.28

    @property
    def trees(self):
        return self.plate != "spares" and support_mode(self.plate) != "off"

    @property
    def filename(self):
        return f"{REV}-{self.name}-{self.material}-{self.printer}.gcode"


# An explicit repeat only. Never include spares in "next" or production counts.
SPARES = Job("spares", "Accessories-81", "Steve", "PETG", len(arm_spares.LAYOUT), 0.25)
WAVES = {
    "base": (
        Job(DECK, "Base-Locks", "Steve", "PETG", 8),
        Job(UPPER, "Upper-Keyed-Ties", "Kate", "PLA", 6),
        Job(RODS, "Drive-Level-Rods", "Saed", "PLA", 8),
    ),
    "forearm": (
        Job(FOREARM[0], "Forearm-1-no-sleeve", "Kate", "PLA", 1),
        Job(FOREARM[1], FOREARM[1], "Saed", "PLA", 1),
    ),
    "wrist": (
        Job(FORKS, FORKS, "Steve", "PETG", 15),
        Job(CRADLE, CRADLE, "Steve", "PETG", 3),
    ),
}


def transfers(markdown):
    """Compare the latest slice with recorded transfers, including retries."""
    latest, sent = {}, {}
    for row in markdown.splitlines():
        cells = [s.strip() for s in row.strip("|").split("|")]
        if len(cells) != 8:
            continue
        name, sha, event = cells[1].strip("`"), cells[2], cells[3]
        if event == "Sliced":
            latest[name] = sha
        elif event in {"Sent", "Restarted"}:
            sent.setdefault(name, set()).add(sha)
    return {name: "sent" if name not in latest or latest[name] in hashes
            else "review (slice changed)" for name, hashes in sent.items()}


def reviewed_meshes(stage):
    data = json.loads((stage / f"{REV}-arm.json").read_bytes())
    if data["revision"] != REV or set(data["plates"]) != set(PLATES):
        raise ValueError("Wrong arm stage. Run python tools/printed_arm.py")
    meshes = {p: stage / "print" / f"{plate_name(p)}.stl" for p in PLATES}
    for plate, path in meshes.items():
        if digest(path) != data["plates"][plate]["stl_sha256"]:
            raise ValueError(f"Mesh changed since review: {path}")
    return meshes


def volume(path):
    """Signed mm³ from a closed binary STL. Rotating a sleeve can retessellate it."""
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 80)[0]
    if not n or len(data) != 84 + 50 * n:
        raise ValueError(f"Invalid binary STL: {path}")
    return (
        sum(
            x * (b * f - c * e) + y * (c * d - a * f) + z * (a * e - b * d)
            for _, _, _, x, y, z, a, b, c, d, e, f, _ in struct.iter_unpack(
                "<12fH", data[84:]
            )
        )
        / 6
    )


def forearm_sleeve(stage, work):
    folder = stage / "print"
    model = folder / "Forearm-fit.sc"
    split = run(folder, [], work / "split.json", model, measure=True)
    base = -next(
        b["bbox"]["min"][2] for b in split["bodies"] if b["name"] == forearm.SLEEVE
    )
    sleeve = work / "Forearm-sleeve.sc"
    run(
        folder,
        [
            command("solid.remove", bodies=[forearm.WRIST, forearm.ELBOW]),
            command(
                "solid.move",
                bodies=[forearm.SLEEVE],
                translate=[-forearm.SEAM, 0, base],
            ),
        ],
        work / "sleeve.json",
        model,
        sleeve,
    )
    return sleeve


def rebatch(stage, work, source):
    """Keep the native bed faces. Move all seven spring sleeves onto PETG."""
    folder = stage / "print"
    sleeve = forearm_sleeve(stage, work)
    forearm.plates(work, folder / "Forearm-fit.sc", sleeve_base=None)
    meshes = source.copy()
    for plate in FOREARM:
        meshes[plate] = work / source[plate].name
    for job in WAVES["base"]:
        meshes[job.plate] = work / f"{job.name}.stl"
    for job, count in zip(WAVES["base"][1:], (2, 4), strict=True):
        path = source[job.plate].with_suffix(".sc")
        result = run(folder, [], work / f"{job.plate}.json", path, measure=True)
        bodies = [b for b in result["bodies"] if not b["name"].startswith("Splice")]
        validate_plate(bodies, job.pieces)
        if len(result["bodies"]) - len(bodies) != count:
            raise ValueError(f"Unexpected sleeve count on {job.plate}")
        run(
            folder,
            [
                command(
                    "file.export",
                    bodies=[b["name"] for b in bodies],
                    path=str(meshes[job.plate]),
                    overwrite=True,
                )
            ],
            work / f"{job.plate}-export.json",
            path,
        )
    positions = [
        (stage / "Library/Arm/Parts" / f"{DECK}.sc", 86, 90, 2.5, 0),
        (sleeve, 189, 43, 0, 90),
        *((folder / "Upper-splice.sc", 189, y, 0, 0) for y in (96, 125)),
        *((folder / "Rod-splice.sc", x, 188, 0, 0) for x in (34, 83, 132, 181)),
    ]
    inserts = [
        command(
            "component.insert_design",
            path=str(path),
            reuse=True,
            name=path.stem,
            translate=[x, y, z],
            axis=[0, 0, 1],
            angle=f"{angle} deg",
        )
        for path, x, y, z, angle in positions
    ]
    deck = work / "Deck-Locks.sc"
    result = run(work, inserts, work / "deck.json", save=deck, measure=True)
    validate_plate(result["bodies"], WAVES["base"][0].pieces)
    run(
        work,
        [command("file.export", path=str(meshes[DECK]), overwrite=True)],
        work / "deck-export.json",
        deck,
    )
    # Each removed sleeve must reappear on the deck. No change to the wrist half.
    if (
        abs(
            sum(
                volume(meshes[k]) - volume(source[k])
                for k in (DECK, UPPER, RODS, *FOREARM)
            )
        )
        > 1
    ):
        raise ValueError("Repacked plates lost or duplicated geometry")
    return meshes


def options(job):
    first, nozzle, bed_first, bed = TEMPS[job.material]
    trees = job.trees
    return {
        "printer": "Creality Ender-3 S1 Pro 0.4 nozzle",
        "process": "0.20mm Standard @Creality Ender3S1Pro",
        "filament": f"Generic {job.material} @Creality",
        "bed_type": "Textured PEI Plate",
        "layer_height": job.layer,
        "wall_loops": 2,
        "shell_layers": 2,
        "infill_density": 4,
        "infill_pattern": "gyroid",
        "auto_orient": False,
        "arrange": False,
        "enable_support": trees,
        "support_type": "tree(auto)" if trees else None,
        "preview": True,
        "settings": {
            "initial_layer_print_height": 0.24,
            "initial_layer_speed": 25,
            "initial_layer_infill_speed": 35,
            "top_shell_thickness": 0,
            "bottom_shell_thickness": 0,
            "close_fan_the_first_x_layers": 3,
            "textured_plate_temp_initial_layer": bed_first,
            "textured_plate_temp": bed,
            "nozzle_temperature_initial_layer": first,
            "nozzle_temperature": nozzle,
            "z_hop": 0.4,
            "retract_lift_below": 0.3,
            "layer_change_gcode": "G92 E0",
            "skirt_loops": 0,
        },
        "extra_options": {"support-on-build-plate-only": 1},
    }


def brim_conflict(segments):
    """Reserve the S1 Pro prime strip (X2.0 / X2.3) and bed edge for every layer."""
    conflict = False
    first = False
    for layer, z, kind, x0, y0, x1, y1 in segments:
        if x0 == x1 and y0 == y1:
            continue
        if layer == 1 and kind not in {"Brim", "Custom", "Support"}:
            first = True
        if not all(5 <= x <= 215 and 3 <= y <= 217 for x, y in ((x0, y0), (x1, y1))):
            if kind != "Brim":
                raise ValueError(
                    f"{kind} crosses purge or edge margin at Z{z}: {(x0, y0, x1, y1)}"
                )
            conflict = True
    if not first:
        raise ValueError("Missing first-layer model paths")
    return conflict


def check_start(text):
    # The preview parser begins at the first layer and omits the two purge lines.
    start, marker, _ = text.partition(";LAYER_CHANGE")
    moves = [s.partition(";")[0].strip() for s in start.splitlines()]
    if not marker or ("G28", "M420 S1 Z10") not in itertools.pairwise(moves):
        raise ValueError("Missing layer marker or bed mesh restoration after homing")
    xy = [
        m.split()
        for m in moves
        if m.startswith(("G0 ", "G1 ", "G2 ", "G3 ")) and (" X" in m or " Y" in m)
    ]
    if len(xy) != 4 or any(
        m[0] != "G1"
        or not any(v.startswith("X") and 0 <= float(v[1:]) <= 2.3 for v in m)
        for m in xy
    ):
        raise ValueError("Unexpected start moves outside the reviewed prime strip")


def preflight(job, path, brim):
    cli = shutil.which("erb335-printers")
    if not cli:
        raise FileNotFoundError("Install the ERB 335 printer CLI")
    info = json.loads(
        subprocess.check_output(
            [cli, "preflight", str(path), "--material", job.material]
        )
    )
    first, _, bed, _ = TEMPS[job.material]
    expected = {
        "sha256": digest(path),
        "material": job.material,
        "first_layer_mm": 0.24,
        "first_targets_c": {"bed": bed, "tool": first},
        "walls": "2",
        "infill": "4%",
    }
    if any(info.get(k) != v for k, v in expected.items()):
        raise ValueError(f"Preflight mismatch for {path.name}: {info}")
    text = path.read_text(encoding="utf-8")
    version = re.search(r"^; generated by (OrcaSlicer \S+)", text[:2048], re.M)
    if not version:
        raise ValueError(f"{path.name}: expected an OrcaSlicer version in the header")
    config = settings(text)
    trees = job.trees
    required = {
        "printer_model": "Creality Ender-3 S1 Pro",
        "nozzle_diameter": "0.4",
        "use_relative_e_distances": "1",
        "layer_change_gcode": "G92 E0",
        "z_hop": "0.4",
        "retract_lift_below": "0.3",
        "layer_height": str(job.layer),
        "sparse_infill_pattern": "gyroid",
        "top_shell_layers": "2",
        "bottom_shell_layers": "2",
        "enable_support": str(int(trees)),
        "brim_type": "auto_brim" if brim is None else "outer_only",
        "skirt_loops": "0",
    }
    if trees:
        required.update(support_on_build_plate_only="1", support_type="tree(auto)")
    if brim is not None:
        required["brim_width"] = str(brim)
    for k, v in required.items():
        if config.get(k) != v:
            raise ValueError(f"{path.name}: expected {k}={v}, got {config.get(k)}")
    check_start(text)
    previews = [
        path.stem + "_preview/" + path.stem + "_" + view + ".png"
        for view in ("first_layer", "iso")
    ]
    if not all((path.parent / p).stat().st_size for p in previews):
        raise ValueError("Missing preview")
    return dict(
        info,
        slicer=version[1],
        previews=previews,
        brim="auto" if brim is None else "2 mm outer",
        supports="trees" if trees else "off",
    )


def slice_job(core, parse, job, mesh, folder):
    # Auto brim on the accessory plate reaches the purge strip. Tree branches
    # collide with the adjacent stem clip. Use the physically dispatched layout.
    for brim in (2,) if job == SPARES else (None, 2):
        # Do not mix a rejected slice's images with the subsequent attempt.
        attempt = folder / ("auto" if brim is None else "bounded")
        attempt.mkdir(exist_ok=True)
        path = attempt / job.filename
        result = core.slice_model(
            input_path=str(mesh), output_path=str(path), brim_width=brim, **options(job)
        )
        if not result["success"]:
            raise ValueError(result["error"])
        if brim_conflict(parse(str(path))[0]):
            if brim is None:
                print(
                    f"{job.name}: auto brim crosses margin, retrying 2 mm outer",
                    flush=True,
                )
                continue
            raise ValueError(f"{job.name}: limited brim still crosses margin")
        return path, preflight(job, path, brim)


def engine(slicer_root, orca):
    if str(slicer_root) not in sys.path:
        sys.path.insert(0, str(slicer_root))
    import gcode_preview
    import slicer_core

    # Dense ARC plates need Orca and its matching profiles.
    exe = Path(orca or slicer_core.ORCA_EXE or "")
    if exe.name.lower() != "orca-slicer.exe" or not exe.is_file():
        raise FileNotFoundError("Install OrcaSlicer or pass --orca PATH to orca-slicer.exe")
    if orca:
        slicer_core.configure_slicer(exe.resolve())
    return slicer_core, gcode_preview.parse


def prepare(jobs, core, parse, destination=None, *, local=False):
    stage = BUILD / "review"
    source = reviewed_meshes(stage)
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        work = Path(tmp)
        if jobs == [SPARES]:
            if REV != "ARC-07":
                raise ValueError("Review the accessory layout for the new revision")
            mesh, dims = arm_spares.build(stage, work, forearm_sleeve(stage, work))
            meshes = {SPARES.plate: mesh}
        elif any(j.plate not in (FORKS, CRADLE) for j in jobs):
            meshes = rebatch(stage, work, source)
        else:
            meshes = source
        for job in jobs:
            path, info = slice_job(core, parse, job, meshes[job.plate], work)
            if job == SPARES:
                arm_spares.verify_paths(path.read_text(encoding="utf-8"), dims)
                sheet = arm_spares.sorting_sheet(path, dims)
                info.update(sorting_sheet=sheet.name, mesh_sha256=digest(mesh))
            else:
                info["stl_sha256"] = digest(meshes[job.plate])
            print(
                f"{path.name}: {job.layer} mm, {info['walls']} walls, {info['infill']} gyroid, {info['supports']}, "
                f"brim {info['brim']}, {info['estimate']}, {info['filament_g']} g",
                flush=True,
            )
            if destination:
                destination.mkdir(parents=True, exist_ok=True)
                if job == SPARES:
                    shutil.copyfile(mesh, destination / path.with_suffix(".3mf").name)
                    shutil.copyfile(sheet, destination / sheet.name)
                    print(destination / sheet.name)
                for image in info["previews"]:
                    (destination / image).parent.mkdir(exist_ok=True)
                    shutil.copyfile(path.parent / image, destination / image)
                info.update(
                    file=path.name,
                    printer=job.printer,
                    pieces=job.pieces,
                )
                (destination / path.with_suffix(".json").name).write_text(
                    json.dumps(info, indent=2) + "\n"
                )
                path.replace(destination / path.name)
                print(
                    destination / path.name, info["sha256"], *info["previews"], sep="\n"
                )
                subprocess.run(
                    [
                        sys.executable,
                        ROOT / "tools/print_status.py",
                        *(["--local"] if local else []),
                        "sliced",
                        destination / path.name,
                        "--fit",
                    ],
                    check=True,
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--prepare",
        choices=["next", *WAVES, "spares"],
        help="Stage unsent jobs or repeat spares and log slices (auto-publishes on synchronized main)",
    )
    mode.add_argument(
        "--verify",
        nargs="?",
        const="all",
        choices=["all", *WAVES, "spares"],
        help="Rehearse regular plates or one named group without logging or printing",
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="Record prepared slices without a Git commit or push",
    )
    parser.add_argument(
        "--slicer-root", type=Path, default=Path.home() / "mcp/creality-slicer"
    )
    parser.add_argument("--orca", type=Path)
    args = parser.parse_args()
    if args.verify or args.prepare == "spares":
        group = args.verify or args.prepare
        if group == "spares":
            jobs = [SPARES]
        elif group == "all":
            jobs = [job for wave in WAVES.values() for job in wave]
        else:
            jobs = WAVES[group]
        prepare(
            jobs,
            *engine(args.slicer_root, args.orca),
            destination=None if args.verify else BUILD / "lab",
            local=args.local,
        )
        return
    states = transfers(report.read_text(encoding="utf-8"))
    pending = {}
    for wave, jobs in WAVES.items():
        pending[wave] = [j for j in jobs if j.filename not in states]
        for j in jobs:
            print(
                wave, states.get(j.filename, "unsent"), j.pieces, j.filename
            )
    if args.prepare:
        jobs = (
            next((group for group in pending.values() if group), [])
            if args.prepare == "next"
            else pending[args.prepare]
        )
        if jobs:
            prepare(
                jobs,
                *engine(args.slicer_root, args.orca),
                destination=BUILD / "lab",
                local=args.local,
            )
        else:
            print("No unsent jobs in selection.")


if __name__ == "__main__":
    main()
