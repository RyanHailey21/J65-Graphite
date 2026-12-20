"""Printed links and deck."""

from math import sqrt

from cad.arm import command

LEFT, RIGHT, TIE = "Upper-L", "Upper-R", "Keyed-tie"
DRIVE, LEVEL2 = "Drive-link", "Level-2"
UPPER_SECTION = (11, 8, 4.5)
ROD_SECTION = (6, 6.4, 2.4)
PETG = "PETG - nominal"
BLUE = "#23889C"
GOLD = "#EF9145"
FIT = 0.20
TIE_W, TIE_H = 14, 8


def prism(name, title, points, start, length, op, along_x=True):
    ids = [f"l{i + 1}" for i in range(len(points))]
    plane = (
        {"origin": [start, 0, 0], "x_dir": [0, 1, 0], "y_dir": [0, 0, 1]}
        if along_x
        else {"origin": [0, 0, start], "x_dir": [1, 0, 0], "y_dir": [0, 1, 0]}
    )
    return [
        command("sketch.create", name=title + " profile", plane=plane),
        command("sketch.line", points=points, closed=True, ids=ids, infer=False),
        command("sketch.constraint.fix", entities=ids),
        command("sketch.finish"),
        command(
            "solid.extrude",
            name=title,
            operation=op,
            distance=length,
            **({"body_name": name} if op == "new" else {"targets": [name]}),
        ),
    ]


def finish(name, color, mid, distance):
    return [
        command("material.create", name=PETG, density_g_cm3=1.27),
        command("material.assign", bodies=[name], material=PETG),
        command("appearance.assign", bodies=[name], color=color),
        command(
            "view.set_home",
            camera={
                "target": [mid, 0, 3],
                "yaw": -0.31,
                "pitch": 0.86,
                "distance": distance,
                "fov": 0.53,
            },
        ),
    ]


def box(name, title, x, y, z, length, width, height, op="join"):
    return command(
        "solid.box",
        name=title,
        corner=[x, y, z],
        length=length,
        width=width,
        height=height,
        operation=op,
        **({"body_name": name} if op == "new" else {"targets": [name]}),
    )


def cylinder(name, title, x, y, d, z, h, op="cut"):
    return command(
        "solid.cylinder",
        name=title,
        base=[x, y, z],
        height=h,
        diameter=d,
        operation=op,
        targets=[name],
    )


def section(half, depth, slope, w=0, skin=0):
    a = half - w
    top = depth - skin
    diag = half + depth - slope - sqrt(2) * w
    return [
        [-a, skin],
        [a, skin],
        [a, diag - a],
        [diag - top, top],
        [top - diag, top],
        [-a, diag - a],
    ]


def upper(name, span, stations):
    left = name == LEFT
    profile = UPPER_SECTION
    c = prism(name, "Closed spar", section(*profile), 19, span - 35, "new")
    c += prism(name, "Hollow core", section(*profile, 0.88, 0.84), 20, span - 37, "cut")
    # The 3 mm end lands retain the existing bearing and screw stacks.
    c += prism(
        name,
        "Shoulder transition",
        [[0, -18], [27, -11], [27, 11], [0, 18]],
        0,
        3,
        "join",
        False,
    )
    c.append(cylinder(name, "Shoulder pad", 0, 0, 36, 0, 3, "join"))
    c.append(box(name, "Elbow land", span - 22, -11, 0, 22, 22, 3))
    c.append(cylinder(name, "Elbow pad", span, 0, 26, 0, 3, "join"))
    c.append(cylinder(name, "Elbow 6700 seat", span, 0, 15, -1, 5))
    if left:
        a = 7.1
        b = a / sqrt(3)
        c += prism(
            name,
            "J1 14.2 AF",
            [[2 * b, 0], [b, a], [-b, a], [-2 * b, 0], [-b, -a], [b, -a]],
            -1,
            5,
            "cut",
            False,
        )
        for i, (x, y) in enumerate([(5 * sqrt(3), -5), (-5 * sqrt(3), -5), (0, 10)]):
            c.append(cylinder(name, f"Hub M3 {i + 1}", x, y, 3.3, -1, 5))
    else:
        c.append(cylinder(name, "Shoulder 6701 seat", 0, 0, 18, -1, 5))
    for i, x in enumerate(stations):
        # Keyed socket and 3 mm floor. M3 clamps into the tie.
        c.append(box(name, f"Key block {i}", x - 8.5, -5.7, 0, 17, 11.4, 8))
        c.append(
            box(
                name,
                f"Tie socket {i}",
                x - TIE_W / 2 - FIT,
                -TIE_H / 2 - FIT,
                3,
                TIE_W + 2 * FIT,
                TIE_H + 2 * FIT,
                6,
                "cut",
            )
        )
        c.append(cylinder(name, f"Tie M3 {i}", x, 0, 3.3, -1, 5))
    return c + finish(name, BLUE, span / 2, 540)


def tie(length):
    a = TIE_W / 2
    c = [box(TIE, "Crossmember", -a, -length / 2, 0, TIE_W, length, TIE_H, "new")]
    for i in (-1, 1):
        c.append(
            command(
                "solid.cylinder",
                name=f"M3 pilot {i}",
                diameter=2.54,
                axis=[0, -i, 0],
                base=[0, i * (length / 2 + 1), TIE_H / 2],
                height=9,
                operation="cut",
                targets=[TIE],
            )
        )
    c.append(
        box(
            TIE,
            "Open center",
            -a + 2,
            -length / 2 + 11,
            -1,
            TIE_W - 4,
            length - 22,
            TIE_H + 2,
            "cut",
        )
    )
    return c + finish(TIE, GOLD, 0, 195)


def rod(name, span):
    wrist = name == LEVEL2
    pad = 4 if wrist else 3
    r = 8 if wrist else 8.5
    end = span - 94 if wrist else span - 16
    params = ROD_SECTION
    c = prism(name, "Axial box", section(*params), 16, end - 16, "new")
    c += prism(name, "Thin wall", section(*params, 0.88, 0.84), 17, end - 18, "cut")
    for i, x in enumerate([0, span]):
        where = "Rear" if not i else "Tip"
        if wrist and i:
            c.append(box(name, "Wrist land", end - 5, -8, 0, span - end + 5, 16, pad))
            for center in (span - 75, span - 55):
                c.append(
                    cylinder(
                        name, f"Sector clearance {center}", center, -8, 18, -1, pad + 2
                    )
                )
            c.append(
                box(name, "Sector sweep", span - 75, -11, -1, 20, 12, pad + 2, "cut")
            )
        else:
            s = -1 if i else 1
            shape = [[x, -r], [x + 21 * s, -6], [x + 21 * s, 6], [x, r]]
            c += prism(name, where + " shoulder", shape, 0, pad, "join", False)
        c.append(cylinder(name, where + " eye", x, 0, r * 2, 0, pad, "join"))
        c.append(cylinder(name, where + " MR105", x, 0, 10, -1, pad + 2))
    return c + finish(name, "#4C9FCC" if not wrist else "#8B91E2", span / 2, 535)


DECK = "Ribbed-deck"


def coat(old, new):
    return [
        command("body.rename", body=old, name=new),
        command("material.create", name=PETG, density_g_cm3=1.27),
        command("material.assign", material=PETG, bodies=[new]),
        command("appearance.assign", bodies=[new], color="#297784"),
    ]


def deck():
    """Stiffen the web between the unchanged shoulder footprints."""
    n = "Base_Plate"
    c = []
    for s in (-1, 1):
        c.append(
            box(n, "Transverse web " + str(s), s * 40 - 1.2, -48, 2, 2.4, 96, 10.5)
        )
        for t in (-1, 1):
            for y in (19, 39):
                c.append(cylinder(n, "Corner pocket end", s * 56, t * y, 14, -3, 6))
            c.append(
                box(n, "Corner relief", s * 56 - 7, t * 29 - 10, -3, 14, 20, 6, "cut")
            )
        for x in (-23, 23):
            c.append(cylinder(n, "Deck pocket end", x, s * 39, 10, -3, 6))
        c.append(box(n, "Deck relief", -23, s * 39 - 5, -3, 46, 10, 6, "cut"))
    return c + coat(n, DECK)
