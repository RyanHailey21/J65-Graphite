"""Layout and closed-loop mechanism of the printed ARC arm in SolidCraft."""

from pathlib import Path

from cad.drive import ACTIVE, ARC_PARTS, ARC_SLEEVE_LENGTH, ARC_COVER_FACE
from tools.motion import PLACEMENTS

LAYOUT = Path(__file__).with_name("arm.json")
CONTROLS = ("Lift", "Reach", "Pitch", "Roll", "Grip LD")


def command(op, **params):
    return dict(command=op, params=params)


def apply(m, point):
    return [sum(m[4 * i + j] * v for j, v in enumerate([*point, 1])) for i in range(3)]


def multiply(a, b):
    return [
        sum(a[i * 4 + r] * b[r * 4 + j] for r in range(3))
        + (a[i * 4 + 3] if j == 3 else 0)
        for i in range(3)
        for j in range(4)
    ]


def motion_values(layout, name):
    home = layout["poses"]["STOW"]
    p = layout["poses"][name]
    return [x - y for x, y in zip(p["q"], home["q"])] + [p["grip"] - home["grip"]]


def assembly(layout):
    c = []

    def add(name_, **kw):
        c.append(command(name_, **kw))

    home = layout["poses"]["STOW"]
    frames = home["frames"]

    def xyz(group):
        return frames[group][3::4]

    sx, _, sz = xyz("UPPER")
    station = layout["drive_station"]
    for group in frames:
        add("component.create", name=group, grounded=group == "GROUND", activate=False)
    for side, sign in enumerate((-1, 1), 1):
        add(
            "component.insert_design",
            parent="GROUND",
            name="J" + str(side),
            path="J65.sc",
            flexible=True,
            translate=[sx, sign * station, sz],
            axis=[1, 0, 0],
            angle=f"{90 * sign} deg",
        )
    for part in layout["parts"]:
        add(
            "component.insert_design",
            parent=part["group"],
            name=Path(part["path"]).stem,
            path="../Library/Arm/" + part["path"],
            reuse=True,
            matrix=multiply(frames[part["group"]], part["local"]),
        )
    for side, sign in [("L", -1), ("R", 1)]:
        mount = ARC_PARTS["A01" if side == "L" else "A02"]
        options = dict(axis=[1, 0, 0], angle=f"{sign * 90} deg", parent="GROUND")
        add(
            "component.insert_design",
            name="Shoulder " + side,
            path=f"../Library/Arm/Parts/{mount}.sc",
            translate=[sx, sign * station, sz],
            **options,
        )
        for _, item in PLACEMENTS:
            if (
                item.get("name") != "M3x40-socket-head"
                or item["parent"] != "Cover - Frame"
            ):
                continue
            x, y, seat = item["translate"]
            if seat - ARC_COVER_FACE - ARC_SLEEVE_LENGTH != 3:
                raise ValueError("Check the ARC sleeve seat")
            add(
                "component.insert_design",
                name="ARC sleeve",
                path="../Library/ARC/" + ARC_PARTS["A03"] + ".sc",
                reuse=True,
                translate=[sx + x, sign * (station - ARC_COVER_FACE), sz + sign * y],
                **options,
            )

    def hinge(n, a, b, o, axis=(0, -1, 0)):
        limits = layout["limits"].get(n)
        kw = dict(limits=[limits]) if limits else {}
        add(
            "joint.as_built",
            name=n,
            type="revolute",
            a=a,
            b=b,
            at=dict(occurrence=a, point=o, z=list(axis)),
            **kw,
        )

    # Shoulder coordinates are absolute link angles. The opposed motors have
    # opposite winding signs. Hex flats repeat at 60 degrees.
    hinge("Lift", "GROUND", "UPPER", xyz("UPPER"))
    hinge("Reach", "GROUND", "CRANK", xyz("UPPER"))
    for motor, control, sign, phase in [
        ("Input", "Lift", 1, -home["q"][0]),
        ("J2:1: Input", "Reach", -1, home["q"][1] + 180),
    ]:
        add(
            "joint.motion_link",
            a=control,
            b=motor,
            ratio=sign * ACTIVE.ratio,
            offset=-(phase % 60) * ACTIVE.ratio,
        )
    hinge("Elbow", "UPPER", "FOREARM", xyz("FOREARM"))
    hinge("Drive rod", "CRANK", "ROD_AB", xyz("ROD_AB"))
    hinge("Front level", "UPPER", "ROCKER", xyz("ROCKER"))
    hinge("Rear link", "GROUND", "ROD1", xyz("ROD1"))
    hinge("Front link", "ROCKER", "ROD2", xyz("ROD2"))
    hinge("Wrist level", "FOREARM", "LEVEL", xyz("LEVEL"))
    for name, a, b, frame, span in [
        ("Crank closure", "FOREARM", "ROD_AB", "FOREARM", -layout["axes"]["L1"]),
        ("Rear closure", "ROCKER", "ROD1", "ROD1", layout["axes"]["L2"]),
        ("Front closure", "LEVEL", "ROD2", "ROD2", layout["axes"]["L3"]),
    ]:
        hinge(name, a, b, apply(frames[frame], [span, 0, 0]))
    hinge("Pitch", "LEVEL", "GRIPPER", xyz("LEVEL"))
    hinge(
        "Roll",
        "GRIPPER",
        "HEAD",
        apply(frames["GRIPPER"], [0, 0, layout["roll"]]),
        (1, 0, 0),
    )
    for side, sign in [("L", 1), ("R", -1)]:
        for i, key in enumerate("DI"):
            name = "LK_" + side + key
            root, tip = layout["gripper"][i], layout["gripper"][i + 2]
            pivot = apply(frames["HEAD"], [root[0], root[1] * sign, 0])
            end = apply(frames[name], [tip[0], tip[1] * sign, 0])
            hinge("Grip " + side + key, "HEAD", name, pivot, (0, 0, 1))
            hinge("Jaw " + side + key, name, "JAW_" + side, end, (0, 0, 1))
    add("joint.motion_link", a="Grip LD", b="Grip RD", ratio=-1)
    add("joint.solve")

    def study(title, names, stride):
        keys = [
            dict(
                joint=j,
                points=[
                    [t * stride, motion_values(layout, n)[i]]
                    for t, n in enumerate(names)
                ],
            )
            for i, j in enumerate(CONTROLS)
        ]
        add("motion.study", name=title, steps=(len(names) - 1) * stride, keys=keys)

    for title, names in layout["sequences"].items():
        study(title.title(), names, 24)
    study("Inspection", list(layout["poses"]), 1)
    add("motion.play", study="Inspection", step=0)
    add("joint.solve")
    for name, target, yaw, pitch, distance in [
        ("ARC - STOW", [-228, 0, 278], -0.43, 0.34, 960),
        ("Twin shoulder drives", [sx, 0, sz], -1.06, 0.5, 810),
        ("Gripper", xyz("HEAD"), -0.6, 0.55, 550),
        ("Task envelope", [-65, 0, 360], -0.35, 0.24, 2030),
    ]:
        camera = dict(target=target, yaw=yaw, pitch=pitch, distance=distance, fov=0.53)
        add("view.save", name=name, camera=camera)
        if name == "ARC - STOW":
            add("view.set_home", camera=camera)
    return c
