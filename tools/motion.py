"""Shared invariants for native review and release checks."""
from pathlib import Path
import sys
from math import cos, degrees, radians, sin, atan2

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cad.drive import ACTIVE as D



def check_pose(frame, index, drive=D):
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
