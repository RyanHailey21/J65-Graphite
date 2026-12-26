"""Optional ARC-07 PETG accessory plate. Reuse the reviewed parts and fit orientations."""

import base64
import re
import struct
from pathlib import Path

from cad.drive import PRINTED
from tools.arc import run
from tools.arm_plate import LAYOUT_MM, ROTATIONS
from tools.printed_arm import command, validate_plate

# Preserve the A–V key on the original sorting sheet. Coordinates in bed mm.
# E–L are PETG fit substitutes only. Keep them distinct from working parts.
PARTS = {
    "P12": (
        "P12 roller spacer",
        [(15 + 12 * i, y) for y in (13, 25) for i in range(14)],
    ),
    "A03": ("A03 frame sleeve", [(14.5 + 14.7 * i, 42) for i in range(14)]),
    "Tube_A": ("Pivot tube A", [(19, 61), (38, 61)]),
    "Tube_B": ("Pivot tube B", [(57, 61), (76, 61)]),
    "Spacer_G1": ("G1 spacer", [(15, 79), (33, 79)]),
    "Sleeve_E_outer": ("E outer sleeve", [(51, 79), (69, 79)]),
    "Washer_PTFE_E": ("E thrust sleeve", [(87, 79), (105, 79)]),
    "Shim_Ev1": ("Ev1 shim", [(89, 58), (101, 58)]),
    "Washer_Ev2_head": ("Ev2 head washer", [(113, 58), (125, 58), (137, 58)]),
    "Washer_PTFE_Ev2": ("Ev2 thrust washer", [(149, 58), (162, 58), (175, 58)]),
    "Wrist_Shaft_Coupler": ("Wrist shaft coupler", [(195, 20)]),
    "Level_Hub_Elbow": ("Leveling hub", [(197, 65), (197, 93)]),
    "Rod-splice": (
        "Narrow rod sleeve",
        [(142, 76), (100, 125), (146, 125), (161, 204)],
    ),
    "Upper-splice": ("Upper rail sleeve", [(100, 102), (146, 102)]),
    "Forearm-sleeve": ("Forearm sleeve", [(42, 111)]),
    "Roll-stem": ("Roll stem", [(197, 121)]),
    "Stem-clip": ("Stem clip", [(202, 149), (202, 179)]),
    "Jaw-tie": ("Lower jaw tie", [(160, 142 + 15 * i) for i in range(4)]),
    "Servo-fork-shoe": ("Servo fork shoe", [(39.5, 153)]),
    "Follower-fork-shoe": ("Follower fork shoe", [(100, 153)]),
    "Port-idler-shoe": ("Port idler shoe", [(39.5, 192)]),
    "Starboard-idler-shoe": ("Starboard idler shoe", [(100, 192)]),
}
LAYOUT = [(name, x, y) for name, (_, points) in PARTS.items() for x, y in points]


def center(body):
    lo, hi = body["bbox"]["min"], body["bbox"]["max"]
    return (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]


def build(stage, work, sleeve):
    """Measure one oriented copy per source, then place all copies on the bed."""
    library = Path(__file__).resolve().parents[1] / "Library"
    sources = {
        "Forearm-sleeve": sleeve,
        "Upper-splice": stage / "print/Upper-splice.sc",
        "Rod-splice": stage / "print/Rod-splice.sc",
        "P12": library / (PRINTED["P12"] + ".sc"),
        "A03": library / "ARC/Sleeve.sc",
    }
    rotations = {n: ROTATIONS[axis] for n, _, _, _, axis in LAYOUT_MM}
    for name in ["Shim_Ev1", "Washer_Ev2_head", "Washer_PTFE_Ev2", "Washer_PTFE_E"]:
        rotations[name] = ROTATIONS["+Y"]
    rotations.update(
        {
            "Follower-fork-shoe": ([1, 0, 0], 180),
            "Roll-stem": ROTATIONS["-X"],
            "Stem-clip": ROTATIONS["-X"],
        }
    )

    def place(name, x, y, z):
        path = sources.get(name, stage / "Library/Arm/Parts" / (name + ".sc"))
        axis, angle = rotations.get(name, ([0, 0, 1], 0))
        return command(
            "component.insert_design",
            name=name,
            path=str(path),
            reuse=True,
            translate=[x, y, z],
            axis=axis,
            angle=f"{angle} deg",
        )

    # Separate the parts well beyond their local offsets for stable center ordering.
    probe = run(
        work,
        [place(n, 300 * i, 0, 0) for i, n in enumerate(PARTS)],
        work / "probe.json",
        measure=True,
    )
    bodies = sorted(probe["bodies"], key=lambda b: center(b)[0])
    offsets = {}
    for i, (name, body) in enumerate(zip(PARTS, bodies, strict=True)):
        x, y, z = center(body)
        if abs(x - 300 * i) > 140:
            raise ValueError(f"Check local origin of {name}")
        offsets[name] = (300 * i - x, -y, -z)
    model = work / "Accessories.sc"
    mesh = model.with_suffix(".3mf")
    cmds = []
    for name, x, y in LAYOUT:
        a, b, c = offsets[name]
        cmds.append(place(name, x + a, y + b, c))
    data = run(work, cmds, work / "layout.json", save=model, measure=True)
    validate_plate(data["bodies"], len(LAYOUT))
    dims = {
        name: tuple(round(q - p, 2) for p, q in zip(b["bbox"]["min"], b["bbox"]["max"]))
        for name, b in zip(PARTS, bodies, strict=True)
    }
    run(
        work,
        [
            command(
                "file.export",
                path=str(mesh),
                objects="body",
                chord=0.012,
                overwrite=True,
            )
        ],
        work / "export.json",
        model,
    )
    return mesh, dims


def verify_paths(text, dims):
    """Check each Orca object's first and last deposited layer and XY envelope."""
    active = z = None
    heights = {}
    for line in text.splitlines():
        if line.startswith(";Z:"):
            z = float(line[3:])
        elif line.startswith("; printing object "):
            active = int(line.split(" id:")[-1].split()[0])
            if not 0 <= active < len(LAYOUT) or z is None:
                raise ValueError("Unexpected accessory object or missing layer marker")
        elif line.startswith("; stop printing object "):
            active = None
        elif (
            active is not None
            and line.startswith(("G1 ", "G2 ", "G3 "))
            and " E" in line
            and float(line.split(" E", 1)[1].split()[0]) > 0
        ):
            xy = re.search(r" X([-\d.]+) Y([-\d.]+)", line)
            if not xy:
                continue
            name, x, y = LAYOUT[active]
            w, h, _ = dims[name]
            if abs(float(xy[1]) - x) > w / 2 + 1 or abs(float(xy[2]) - y) > h / 2 + 1:
                raise ValueError(f"Accessory moved away from its sorting label: {name}")
            heights.setdefault(active, set()).add(z)
    for i, (name, _, _) in enumerate(LAYOUT):
        levels = heights.get(i)
        if not levels or min(levels) != 0.24 or abs(max(levels) - dims[name][2]) > 0.13:
            raise ValueError(f"Missing or incomplete accessory {name} at {i}")


def sorting_sheet(gcode, dims):
    """Overlay the original A–V sorting key on the slicer's own top view."""
    png = (
        gcode.parent / (gcode.stem + "_preview") / (gcode.stem + "_top.png")
    ).read_bytes()
    if struct.unpack(">II", png[16:24]) != (900, 900):
        raise ValueError("Check slicer preview dimensions before labeling")
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="1270" font-family="Georgia,serif" fill="#102f43">',
        '<rect width="900" height="1270" fill="white"/>',
        '<text x="450" y="35" font-size="26" text-anchor="middle">ARC-07 · PETG accessories</text>',
        f'<image x="90" y="50" width="720" height="720" href="data:image/png;base64,{base64.b64encode(png).decode()}"/>',
        '<text x="450" y="795" font-size="16" text-anchor="middle">FRONT OF BED · Sort before removing · Dimensions in mm</text>',
    ]
    for i, (name, (label, points)) in enumerate(PARTS.items()):
        mark = chr(65 + i)
        color = "#99500b" if "E" <= mark <= "L" else "#102f43"
        x, y = 40 + i // 11 * 430, 828 + i % 11 * 34
        w, _, z = dims[name]
        size = f" · Ø{w:g} × {z:g}" if mark <= "K" else ""
        out.append(
            f'<text x="{x}" y="{y}" font-size="19" fill="{color}">{mark}　{len(points)} × {label}{size}</text>'
        )
        for u, v in points:
            # gcode_preview._top has a 20 px frame around the 220 mm bed.
            cx, cy = 106 + u * 688 / 220, 754 - v * 688 / 220
            out.append(
                f'<circle cx="{cx}" cy="{cy}" r="10" fill="{color}" stroke="white"/><text x="{cx}" y="{cy + 5}" font-size="14" fill="white" text-anchor="middle">{mark}</text>'
            )
    out.append(
        '<text x="450" y="1232" text-anchor="middle" font-size="18" fill="#99500b">E–L · PETG fit samples only. Keep separate from steel, aluminum and PTFE hardware.</text></svg>'
    )
    sheet = gcode.with_suffix(".svg")
    sheet.write_text("".join(out), encoding="utf-8")
    return sheet
