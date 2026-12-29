"""Prepare three ERB 335 fit plates for ARC-07-Servo. No printer operations."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.arm_lab import Job, brim_conflict, engine, options, preflight, slice_job
from tools.arm_plate import ROTATIONS
from tools.arm_spares import center
from tools.printed_arm import validate_plate
from tools.servo_arm import STAGE, command, run

WORK = STAGE / "lab"
BASE = {
    "Shoulder_Frame_L",
    "Shoulder_Frame_R",
    "Spacer_6804_J1",
    "Spacer_6804_J2",
    "J1_Output_Hub",
    "J2_Output_Hub_Journal",
}
# Journal ends and shaft axes are vertical. The two level hubs share geometry.
AXES = {
    "J1_Output_Hub": "+Y",
    "J2_Output_Hub_Journal": "-Y",
    "Wrist_Shaft_D10x71": "-Y",
    "Roll-stem": "-X",
    "Stem-clip": "-X",
    "Keyed-tie": "+Z",
    "Shoulder_Frame_L": "+Z",
    "Shoulder_Frame_R": "+Z",
}


def place(name, x, y, z):
    part = (
        STAGE / "Library/Arm" / ("Servo" if name in BASE else "Parts") / (name + ".sc")
    )
    axis, angle = ROTATIONS[AXES.get(name, "+Y")]
    return command(
        "component.insert_design",
        name=name,
        path=str(part),
        axis=axis,
        angle=f"{angle} deg",
        translate=[x, y, z],
        reuse=True,
    )


def measure(names):
    names = list(dict.fromkeys(names))
    data = run(
        WORK,
        [place(n, 300 * i, 0, 0) for i, n in enumerate(names)],
        WORK / "probe.json",
        measure=True,
    )
    values = {}
    for i, (name, b) in enumerate(
        zip(names, sorted(data["bodies"], key=lambda b: center(b)[0]), strict=True)
    ):
        x, y, z = center(b)
        if not b["closed"] or abs(x - 300 * i) > 115:
            raise ValueError(name)
        values[name] = (300 * i - x, -y, -z)
        print(
            name,
            [round(b["bbox"]["max"][j] - b["bbox"]["min"][j], 3) for j in range(3)],
        )
    return values


KIT = [
    ("J1_Output_Hub", 36, 35),
    ("J2_Output_Hub_Journal", 83, 35),
    ("Spacer_6804_J1", 126, 35),
    ("Spacer_6804_J2", 163, 35),
    ("Tube_A", 27, 78),
    ("Tube_B", 59, 78),
    ("Spacer_G1", 91, 78),
    ("Elbow_Shaft_D10x101", 124, 78),
    ("Wrist_Shaft_D10x71", 160, 78),
    ("Level_Hub_Elbow", 28, 119),
    ("Level_Hub_Elbow", 64, 119),
    ("Wrist_Shaft_Coupler", 101, 119),
    ("Roll-stem", 140, 119),
    ("Stem-clip", 30, 163),
    ("Sleeve_E_outer", 61, 163),
    ("Washer_PTFE_E", 88, 163),
    ("Washer_PTFE_Ev2", 114, 161),
    ("Washer_PTFE_Ev2", 138, 161),
    ("Washer_Ev2_head", 114, 186),
    ("Washer_Ev2_head", 138, 186),
    ("Shim_Ev1", 88, 186),
    ("Keyed-tie", 170, 152),
    ("Keyed-tie", 197, 152),
]
JOBS = {
    "Steve": ("Shafts", KIT),
    "Kate": ("Left", [("Shoulder_Frame_L", 110, 110)]),
    "Saed": ("Right", [("Shoulder_Frame_R", 110, 110)]),
}


class ServoJob(Job):
    @property
    def trees(self):
        return (
            self.printer == "Steve"
        )  # Frame roofs and connector window were designed for upright printing.


def kit_slice(core, parse, job, mesh, folder):
    opts = options(job)
    opts["extra_options"]["arrange"] = 0
    out = folder / "fixed"
    out.mkdir(exist_ok=True)
    path = out / job.filename
    result = core.slice_model(input_path=str(mesh), output_path=str(path), **opts)
    if not result["success"]:
        raise ValueError(result["error"])
    if brim_conflict(parse(str(path))[0]):
        raise ValueError("Check brim clearance")
    return path, preflight(job, path, None)


def prepare(printer):
    label, items = JOBS[printer]
    kit = printer == "Steve"
    job = ServoJob(
        "servo",
        "Servo-" + label,
        printer,
        "PETG" if kit else "PLA",
        len(items),
        0.25 if kit else 0.28,
    )
    folder = WORK / printer
    folder.mkdir(parents=True, exist_ok=True)
    offsets = measure(n for n, _, _ in items)
    cmds = []
    for n, x, y in items:
        a, b, c = offsets[n]
        cmds.append(place(n, x + a, y + b, c))
    model = folder / (label + ".sc")
    mesh = model.with_suffix(".3mf")
    data = run(folder, cmds, folder / "layout.json", save=model, measure=True)
    validate_plate(data["bodies"], len(items))
    run(
        folder,
        [
            command(
                "file.export",
                path=str(mesh),
                objects="body",
                chord=0.012,
                overwrite=True,
            )
        ],
        folder / "export.json",
        model,
    )
    core, parse = engine(Path.home() / "mcp/creality-slicer", None)
    if kit:
        path, info = kit_slice(core, parse, job, mesh, folder)
    else:
        path, info = slice_job(core, parse, job, mesh, folder)
    (folder / "slice.json").write_text(
        json.dumps(dict(path=str(path), items=items, **info), indent=2)
    )
    print(path, info, flush=True)


if __name__ == "__main__":
    for printer in sys.argv[1:] or JOBS:
        prepare(printer)
