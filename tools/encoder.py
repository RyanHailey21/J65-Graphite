"""Stage the Rev N P03 and fixed shoulder jumper routes. No changes to the sealed arm."""
import csv
import json
import math

from cad.arm import command
from cad.drive import NEXT_REVISION, NEXT_CHANGE, SLOTTED_P03, mesh_name
from tools.arc import ROOT, run, review
from tools.parts import document
from tools.printed_arm import REV, configure, layout, assemble, require_clear, sweep
from tools.solidcraft_cli import solidcraft_cli

# Assumed fit envelopes, mm. Controller is a reservation, not a PCB footprint.
PITCH = 2.54
OD = 1.6
SOCKET = 14
SERVICE = 30
COLORS = {"VCC": "#cf3f31", "GND": "#333842", "SDA": "#227cd2", "SCL": "#ffbc29"}


def harness(data, mount, bodies):
    """All anchors are fixed. No motor, servo or moving-joint harness is represented."""
    params = {p["name"]: float(p["expr"].removesuffix(" mm")) for p in document(mount)["params"]
              if p["name"] in ("headerPitch", "slotAcross", "slotAlong", "mountPitch", "mountDia")}
    pitch = params["headerPitch"]
    if (params["slotAcross"] < 3.5 or params["slotAlong"] < 4*PITCH + 1
            or (params["mountPitch"]-params["slotAlong"]-params["mountDia"])/2 < 1):
        raise ValueError("Check jumper clearance or P03 pilot wall")
    sx, _, sz = data["poses"]["STOW"]["frames"]["UPPER"][3::4]
    deck = data["axes"]["DECK_Z"]
    commands, parts = [], []

    def block(name, center, sizes, color):
        parts.append(name)
        commands.extend([command("solid.box", name=name, body_name=name, center=center,
                                 length=sizes[0], width=sizes[1], height=sizes[2], operation="new_body"),
                         command("appearance.assign", bodies=[name], color=color)])

    block("Controller reservation", [sx, 0, deck+25], [50, 40, 18], "#247779")
    for i, sign in enumerate((-1, 1), 1):
        def bounds(name):
            box, = [b["bbox"] for b in bodies if b["name"].split(" (")[0] == name
                    and sign*b["center_of_mass"][1] > 0]
            return sorted(sign*box[key][1] for key in ("min", "max"))

        _, back = bounds("Motor PCB")
        if abs(bounds("Motor AS5600")[0] - bounds("Motor magnet")[1] - 1.5) > 1e-5:
            raise ValueError(f"J{i} magnet gap changed")
        for side, pins in [(-1, ("VCC", None, "GND")), (1, ("DIR", "SCL", "SDA", None))]:
            x = sx + side*pitch/2
            row = f"J{i} {len(pins)}-way"
            block(row, [x, sign*(back+PITCH/2), sz], [PITCH, PITCH, len(pins)*PITCH], "#e49c28")
            for j, signal in enumerate(pins):
                dz = sign*((len(pins)-1)/2-j)*PITCH
                z = sz+dz
                if signal not in COLORS:
                    block(f"{row} pin {j+1}", [x, sign*(back+PITCH+3), z], [.64, 6, .64], "#bf9048")
                    continue
                name = f"J{i} {signal}"
                exit_y = back+PITCH+SOCKET
                block(name+" socket", [x, sign*(exit_y-SOCKET/2), z], [2.5, SOCKET, 2.5], "#282e37")
                # Four separate heights under the housing, then around the forward shoulder edge.
                lane = {2: 0, 1: 1, -1: 2, -2: 3}[round(2*dz/PITCH)]
                height = deck+19+2.54*lane
                turn = exit_y + 17 + dz*1.5
                points = [(x, exit_y, z), (x, turn, z), (x, turn, height),
                          (x, 110, height), (sx+78, 110, height),
                          (sx+78, 16, height), (sx+25, 16, height)]
                anchors = [dict(occurrence="GROUND:1", point=[a, sign*b, c],
                                **(dict(round=True, radius=10) if 0 < k < len(points)-1 else {}))
                           for k, (a,b,c) in enumerate(points)]
                parts.append(name)
                commands.extend([command("route.create", name=name, anchors=anchors, od=OD),
                                 command("route.body", route=name, name=name, body_name=name),
                                 command("appearance.assign", bodies=[name], color=COLORS[signal])])
    return commands, parts


def lengths(model, folder, poses):
    """Use SolidCraft's filleted path lengths, not distances between anchors."""
    names = [f"J{i} {signal}" for i in (1, 2) for signal in COLORS]
    checks = [command("route.check", route=n, study="Inspection") for n in names]
    results = run(model.parent, checks, folder/"native-lengths.json", model)
    rows = []
    for name, result in zip(names, results, strict=True):
        path = result["rounded"]
        if (len(path["samples"]) != len(poses) or path["length"]["swing_mm"] > .001
                or any(s["result"] != "fits" for s in path["samples"])):
            raise ValueError(f"Review route {name}")
        length = path["length"]["max_mm"]
        rows.append([*name.split(), round(length, 2), SERVICE, math.ceil(length+SERVICE)])
    with (folder/"jumpers.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["Drive", "Lead", "Route_mm", "Allowance_mm", "Free_wire_mm"])
        writer.writerows(rows)
    print(rows, flush=True)


def build(folder):
    """Use the generated ARC-07 arm modules with a fresh linked Rev N actuator."""
    print(NEXT_CHANGE, flush=True)
    cache = ROOT / "build" / REV.lower() / "review"
    if not (cache / "cad" / f"{REV}.sc").is_file():
        raise SystemExit("Stage the arm first with python tools/printed_arm.py --cad-only")
    mount = folder/"Library"/(SLOTTED_P03+".sc")
    run(folder, [command("solid.move", bodies=["P03 Rear sensor"], translate=[0, 0, 42.6]),
                 command("file.export", path=str(folder/mesh_name("P03")), overwrite=True)],
        folder/"export.json", mount)
    data = layout()
    configure(data)
    base = assemble(folder, data, reuse_arm=cache)
    commands, parts = harness(data, mount, json.loads((folder/"solids.json").read_bytes())["bodies"])
    camera = dict(target=[-160, 0, 183], yaw=-1.05, pitch=.38, distance=910, fov=.53)
    commands += [command("view.save", name="Encoder jumpers", camera=camera),
                 command("view.set_home", camera=camera)]
    model = base.with_name(f"{REV}-Rev{NEXT_REVISION}.sc")
    report = run(base.parent, commands, folder/"harness.json", base, model, measure=True)
    mounts = [b["name"] for b in report["bodies"] if b["name"].startswith("P03 ")]
    if (len(mounts) != 2 or report["body_count"] != 536 + len(parts)
            or not all(b["closed"] for b in report["bodies"])):
        raise ValueError("Incomplete routed assembly")
    check = command("inspect.interference", bodies=parts+mounts, against="*", budget_s=90)
    require_clear(run(model.parent, [check], folder/"pilot.json", model)[0])
    review(model, data, list(data["poses"]))
    sweep(model, folder, data, solidcraft_cli(), check)
    lengths(model, folder, data["poses"])
    print(model, flush=True)
