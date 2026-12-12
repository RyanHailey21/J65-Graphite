"""Shared Rev E invariants for native review and release checks."""
from math import cos, degrees, radians, sin, atan2

BODY_COUNTS = dict(stock=53, rollers=89, hybrid=155, supported=162, centered=162, graphite=162)


def check_pose(frame, index):
    poses = {p["occurrence"].split(":")[0]: p["pose"] for p in frame["positions"]}
    def rotation(name):
        return complex(*poses[name]["x"][:2])
    def unit(t):
        return complex(cos(t), sin(t))

    angle = radians((index - 20) * 325)
    crank, load, disc = map(rotation, ("Crank", "Load", "Disc"))
    assert not frame["conflicts"], frame["conflicts"]
    assert abs(crank - unit(angle)) < 1e-6, index
    assert abs(load - unit(-angle / 65)) < 1e-6 and abs(disc - load) < 1e-6, index
    orbit = complex(*poses["Disc"]["origin"][:2]) + .6 * disc
    assert abs(orbit - .6 * crank) < 1e-7, index
    return round(degrees(atan2(load.imag, load.real)), 6), round(abs(orbit), 6)
