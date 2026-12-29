"""Stage reinforced P03, the controller fit model and fixed shoulder jumper routes."""
import csv
import json
import math
import re
import subprocess

from cad.arm import command
from cad.drive import ENCODER_REVISION, ENCODER_CHANGE, SLOTTED_P03, P06_CARRIER, P06_KEEPER, mesh_name
from Library.Arm.Prototypes.electronics import (
    PITCH, SOCKET, EYE, RAIL, ROWS, supports, controller, station,
)
from tools.arc import ROOT, run, review
from tools.parts import document
from tools.printed_arm import (
    REV, DECK, configure, base_plate, layout, assemble, require_clear, sweep, make_structure, fabricate,
    build_grip, candidate_names, inspect_cli, compare_saved,
)
from tools.solidcraft_cli import solidcraft_cli

OD = 1.6
SERVICE = 30
COLORS = {"VCC": "#cf3f31", "GND": "#333842", "SDA": "#227cd2", "SCL": "#ffbc29",
          "DIR": "#a670cf"}


def check_fit(params):
    pitch = params["headerPitch"]
    width, length = params["slotAcross"], params["slotAlong"]
    wall = (params["mountPitch"] - length - max(3, params["mountDia"]))/2
    if (width < 2.65 + 1 or length < 3*PITCH + 2.65 + 1 or wall < 1.3-1e-6
            or pitch-width < 1.3 or (pitch+width)/2 > 14.5-1.3
            or (pitch+2.65)/2 > 23/2 or params["mountDia"] <= 0):
        raise ValueError("Check jumper clearance, board width or P03 wall")
    return pitch


def harness(data, mount, bodies):
    """All anchors are fixed. No motor, servo or moving-joint harness is represented."""
    pitch = check_fit({p["name"]: float(p["expr"].removesuffix(" mm"))
                       for p in document(mount)["params"]
                       if p["name"] in ("headerPitch", "slotAcross", "slotAlong",
                                        "mountPitch", "mountDia")})
    sx, _, sz = data["poses"]["STOW"]["frames"]["UPPER"][3::4]
    deck = data["axes"]["DECK_Z"]
    commands, parts = [], []

    def block(name, center, sizes, color):
        parts.append(name)
        commands.extend([command("solid.box", name=name, body_name=name, center=center,
                                 length=sizes[0], width=sizes[1], height=sizes[2], operation="new_body"),
                         command("appearance.assign", bodies=[name], color=color)])

    def insert(name, position, **options):
        commands.append(command("component.insert_design", name=name, parent="GROUND",
                                path=f"../Library/{name}.sc", translate=position, reuse=True, **options))

    insert("MKS-V32-PLUS", [sx, 0, deck+30])
    for i, sign in enumerate((-1, 1), 1):
        insert(RAIL, [sx, sign*14.5, deck+5.5], axis=[0, 0, 1], angle=f"{90*(1-sign)} deg")
        insert(EYE, [sx+66, sign*52-3, deck+5.5])
        block(f"Rail {i} seat", [sx, sign*17, deck+29.75], [54, 5, .5], "#aa9667")
        for offset in (-23, 23):
            block(f"Rail {i} pad {offset}", [sx+offset, sign*32, deck+5.25], [8, 4, .5], "#aa9667")
        block(f"Eye {i} pad", [sx+70.5, sign*52, deck+5.25], [9, 6, .5], "#aa9667")

        def bounds(name):
            box, = [b["bbox"] for b in bodies if b["name"].split(" (")[0] == name
                    and sign*b["center_of_mass"][1] > 0]
            return sorted(sign*box[key][1] for key in ("min", "max"))

        _, back = bounds("Motor PCB")
        if abs(bounds("Motor AS5600")[0] - bounds("Motor magnet")[1] - 1.5) > 1e-5:
            raise ValueError(f"J{i} magnet gap changed")
        for side, pins in [(-1, ("VCC", None, "GND")), (1, ("DIR", "SCL", "SDA", None))]:
            x = sx + side*pitch/2
            for j, signal in enumerate(pins):
                dz = sign*((len(pins)-1)/2-j)*PITCH
                z = sz+dz
                if signal not in COLORS:
                    continue
                name = f"J{i} {signal}"
                exit_y = back+PITCH+SOCKET
                block(name+" socket", [x, sign*(exit_y-SOCKET/2), z], [PITCH, SOCKET, PITCH], "#282e37")
                # The V371 owns the pins. Allow 0.1 mm on each side and 0.3 mm at the end.
                commands.append(command("solid.box", name=name+" contact cavity", operation="cut",
                                        targets=[name+" socket"], length=.84, width=6.6, height=.84,
                                        center=[x, sign*(back+PITCH+3), z]))
                start = (x, exit_y, z)
                if signal == "DIR":
                    # Conditional short pigtail to the surface of the ground lead.
                    points = [start, (x, exit_y+13, z),
                              (sx-pitch/2+5, exit_y+13, sz-sign*PITCH),
                              (sx-pitch/2+OD/2, exit_y+13, sz-sign*PITCH)]
                else:
                    # Bow out for service length, pass through the eye at |y|=52,
                    # then fan into opposite banks of the provisional header.
                    lane = {2: 0, 1: 1, -1: 2, -2: 3}[round(2*dz/PITCH)]
                    height = deck+19+PITCH*lane
                    turn = exit_y+17+dz*1.5+SERVICE/2
                    row_index = ROWS[signal]
                    tx, ty, tz = station(i, row_index)
                    order = sorted(ROWS.values(), reverse=sign > 0).index(row_index)
                    bend = sx+73+order*3
                    points = [start, (x, turn, z), (x, turn, height), (x, 110, height),
                              (bend, 110, height), (bend, 46, height),
                              (bend, 24, deck+30+tz), (bend, sign*ty, deck+30+tz),
                              (sx+tx, sign*ty, deck+30+tz)]
                anchors = [dict(occurrence="GROUND:1", point=[a, sign*b, c],
                                **(dict(round=True, radius=5 if signal == "DIR" else 10)
                                   if 0 < k < len(points)-1 else {}))
                           for k, (a,b,c) in enumerate(points)]
                parts.append(name)
                commands.extend([command("route.create", name=name, anchors=anchors, od=OD),
                                 command("route.body", route=name, name=name, body_name=name),
                                 command("appearance.assign", bodies=[name], color=COLORS[signal])])
    return commands, parts


def lengths(model, folder, poses):
    names = [f"J{i} {signal}" for i in (1, 2) for signal in COLORS]
    checks = [command("route.check", route=n, study="Inspection") for n in names]
    results = run(model.parent, checks, folder/"native-lengths.json", model)
    rows = wire_table(names, results, len(poses))
    with (folder/"jumpers.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["Drive", "Lead", "Free_path_mm", "Included_service_mm", "Socket_mm",
                         "Min_end_to_end_mm", "Unused_on_500_mm"])
        writer.writerows(rows)
    print(rows, flush=True)


def wire_table(names, results, poses):
    """Service bows are already part of the measured curves. DIR ends at a splice."""
    rows = []
    for name, result in zip(names, results, strict=True):
        path = result["rounded"]
        length = path["length"]["max_mm"]
        if (len(path["samples"]) != poses or not 0 <= path["length"]["swing_mm"] <= .001
                or not math.isfinite(length) or length <= 0
                or any(s["result"] != "fits" for s in path["samples"])):
            raise ValueError(f"Review route {name}")
        local = name.endswith(" DIR")
        sockets = SOCKET if local else 2*SOCKET
        total = length+sockets
        rows.append([*name.split(), round(length, 2), 0 if local else SERVICE, sockets,
                     math.ceil(total), "" if local else round(500-total, 2)])
    return rows


def verify_interference(results, count):
    if len(results) != 2*41:
        raise ValueError("Incomplete J65 motion and interference sweep")
    for inspection in results[1::2]:
        if inspection["checked"] != count:
            raise ValueError("Incomplete actuator selection")
        require_clear(inspection)
    return results[::2]


def check_cli(version, commands):
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", version)
    required = {"route.create", "route.body", "route.check", "inspect.interference"}
    if (not match or tuple(map(int, match.groups())) < (0, 75, 0)
            or required - {c["id"] for c in commands}):
        raise SystemExit("Encoder preview needs SolidCraft 0.75.0+ with routes and interference")


MESH_CHECK = ["uv", "run", "--script", ROOT/"tools/check_stl.py"]


def preflight(cli):
    """Check installed tools and inputs before allocating the numbered stage."""
    version = subprocess.check_output([cli, "--version"], text=True).strip()
    check_cli(version, json.loads(subprocess.check_output([cli, "commands"])))
    subprocess.run(MESH_CHECK, check=True)
    from tools.parts import sources
    for source in sources(slotted=True):
        if not source.is_file():
            raise FileNotFoundError(source)
    print(version, flush=True)
    return version


def export_mesh(folder, source, name, filename, *, flat=False, lift=42.6):
    move = dict(axis=[1, 0, 0], angle="90 deg") if flat else dict(translate=[0, 0, lift])
    target = folder/filename
    report = run(folder, [command("solid.move", bodies=[name], **move),
                          command("file.export", path=str(target), overwrite=True)],
                 target.with_suffix(".json"), source, measure=True)
    body, = report["bodies"]
    if (report["body_count"] != 1 or not body["closed"] or body["name"] != name
            or abs(body["bbox"]["min"][2]) > 1e-5):
        raise ValueError(f"Check print orientation of {name}")
    return target


def stage_hardware(folder, mount):
    meshes = [export_mesh(folder, mount, "P03 Rear sensor", mesh_name("P03"))]
    for source, body, lift in [(P06_CARRIER, "P06 Magnet carrier", 34.6),
                               (P06_KEEPER, "P06 Stationary keeper", 33.82)]:
        meshes.append(export_mesh(folder, folder/"Library"/(source+".sc"), body,
                                  source.split("-", 2)[2]+".stl", lift=lift))
    board, names = controller()
    for name, commands in {**supports(), "MKS-V32-PLUS": board}.items():
        path = folder/"Library"/(name+".sc")
        report = run(folder/"cad", commands, folder/(name+".json"), save=path, measure=True)
        if not all(b["closed"] for b in report["bodies"]):
            raise ValueError(name)
        if name in (RAIL, EYE):
            meshes.append(export_mesh(folder, path, name, name.replace(" ", "-")+".stl", flat=True))
    subprocess.run([*MESH_CHECK, *meshes], check=True)
    return len(names)+4  # two rails and two eyes


def inspection(original, report, parts, linked_count, *, fit_only=False):
    old = {b["name"] for b in original["bodies"]}
    current = [b["name"] for b in report["bodies"]]
    new = [n for n in current if n not in old]
    sensor_parts = ("P03 Rear sensor", "P06 Magnet carrier", "P06 Stationary keeper",
                    "Motor magnet", "Rear shaft end", "V371 3-way collar", "V371 4-way collar",
                    *(f"V371 {signal} pin" for signal in (*COLORS, "OUT", "GPO")))
    mounts = [n for n in current if n.split(" (")[0] in sensor_parts]
    if (any(sum(n.split(" (")[0] == part for n in mounts) != 2 for part in sensor_parts)
            or len(new) != linked_count+len(parts)
            or not set(parts).issubset(new) or not old.issubset(current)):
        raise ValueError("Incomplete routed assembly")
    existing = [DECK] if fit_only else candidate_names(original)
    return command("inspect.interference", bodies=existing+new+mounts,
                   against="*", budget_s=240)


def build(folder, *, fit_only=False):
    """Regenerate every arm module here. Never consume an unkeyed or open arm stage."""
    print(ENCODER_CHANGE, flush=True)
    mount = folder/"Library"/(SLOTTED_P03+".sc")
    linked_count = stage_hardware(folder, mount)
    data = layout()
    cli = solidcraft_cli()
    if fit_only:
        configure(data)
        base_plate(folder)
    else:
        make_structure(data, folder)
        fabricate(folder, cli, plates_needed=False)
        build_grip(data, folder, run)
    base = assemble(folder, data, staged_drive=True, fixed_only=fit_only)
    route_arm(folder, base, data, mount, linked_count, cli, fit_only=fit_only)


def check_pads(model, folder, parts):
    # Probe a disposable copy in memory. The saved assembly has zero penetration.
    pads = [name for name in parts if " pad" in name]
    commands = [command("solid.move", bodies=pads, translate=[0, 0, -.1]),
                command("inspect.interference", bodies=pads, against=[DECK])]
    result = run(model.parent, commands, folder/"pad-contact.json", model)[-1]
    area = {pair["a"] if pair["b"] == DECK else pair["b"]: pair["volume_mm3"]/.1
            for pair in result["interferences"]}
    if (len(pads) != 6 or result["count"] != len(pads)
            or any(area.get(n, 0) < .9*(54 if n.startswith("Eye") else 32) for n in pads)):
        raise ValueError(f"Check deck contact area (mm²): {area}")


def route_arm(folder, base, data, mount, linked_count, cli, *, fit_only=False):
    original = json.loads((folder/"solids.json").read_bytes())
    commands, parts = harness(data, mount, original["bodies"])
    camera = dict(target=[-160, 0, 183], yaw=-1.05, pitch=.38, distance=959, fov=.53)
    commands += [command("view.save", name="Encoder jumpers", camera=camera),
                 command("view.save", name="Controller", camera=dict(
                     target=[-148, 0, 147], yaw=-1.3, pitch=.58, distance=320, fov=.53)),
                 command("view.set_home", camera=camera)]
    model = base.with_name(f"{base.stem}-Rev{ENCODER_REVISION}.sc")
    report = run(base.parent, commands, folder/"harness.json", base, model, measure=True)
    sample = inspect_cli(cli, model, [], folder/"reopened.json", True)
    compare_saved(report, sample, original["body_count"]+len(parts)+linked_count)
    check = inspection(original, report, parts, linked_count, fit_only=fit_only)
    require_clear(inspect_cli(cli, model, [check], folder/"pilot.json")[0])
    check_pads(model, folder, parts)
    if fit_only:
        print("Static base fit only. Run --encoder for motion and harness verification.")
    else:
        sweep(model, folder, data, cli, check)
        review(model, data, list(data["poses"]))
        lengths(model, folder, data["poses"])
    print(model, flush=True)
