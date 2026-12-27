"""Shared invariants for native review and release checks."""
from pathlib import Path
import sys
from math import cos, degrees, radians, sin, atan2

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cad.drive import ACTIVE as D
from cad.make import assembly
from collections import Counter
from math import dist


def linked_placements(*, slotted=False):
    counts = Counter()
    for command in assembly(slotted=slotted):
        if command["command"] == "component.insert_design":
            p = command["params"]
            name = p["name"]
            counts[name] += 1
            yield f"{name}:{counts[name]}", p


PLACEMENTS = list(linked_placements())


def check_instances(frame, placements=PLACEMENTS):
    """Verify every linked occurrence follows its rigid parent in world space."""
    poses = {p["occurrence"]: p["pose"] for p in frame["positions"]}
    for name, part in placements:
        group = part["parent"].split(" - ")[1]
        parent = poses[group + ":1"]
        position = poses[name]
        origin = [v + sum(offset * parent[axis][i] for axis, offset in zip("xyz", part["translate"]))
                  for i, v in enumerate(parent["origin"])]
        assert dist(origin, position["origin"]) < 1e-6, name
        for axis in "xyz":
            sign = -1 if axis != "x" and part.get("angle") == "180 deg" else 1
            assert dist([sign * v for v in parent[axis]], position[axis]) < 1e-6, name




def check_pose(frame, index, drive=D, *, placements=PLACEMENTS):
    check_instances(frame, placements)
    poses = {p["occurrence"].split(":")[0]: p["pose"] for p in frame["positions"]}
    def rotation(name):
        return complex(*poses[name]["x"][:2])
    def unit(t):
        return complex(cos(t), sin(t))

    angle = radians((index - 20) * 5 * drive.ratio)
    crank, load, disc = map(rotation, ("Crank", "Load", "Disc"))
    assert not frame["conflicts"], frame["conflicts"]
    assert abs(crank - unit(angle)) < 1e-6, index
    assert abs(load - unit(-angle / drive.ratio)) < 1e-6 and abs(disc - load) < 1e-6, index
    orbit = complex(*poses["Disc"]["origin"][:2]) + drive.eccentricity * disc
    assert abs(orbit - drive.eccentricity * crank) < 1e-7, index
    return round(degrees(atan2(load.imag, load.real)), 6), round(abs(orbit), 6)
