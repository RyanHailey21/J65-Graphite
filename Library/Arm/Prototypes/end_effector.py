"""End effector modeled in the pitch and roll joint frames, mm."""

from math import acos, cos, hypot, pi, radians, sin, sqrt, tan

from cad.arm import command

from .links import BLUE, GOLD, PETG, box, cylinder, prism
from .plates import CRADLE, FORKS, REV, plate_name

YOKE = "Roll-cradle"
PALM = "Roll-palm"
SIDE = "#2A6572"
JAW = {"L": "Jaw-L", "R": "Jaw-R"}
PILOT = 3.4
FREE = 4.3


def bore(n, t, x, y, z, d, h, axis, op="cut"):
    return command(
        "solid.cylinder",
        name=t,
        base=[x, y, z],
        diameter=d,
        height=h,
        axis=axis,
        operation=op,
        **({"body_name": n} if op == "new" else {"targets": [n]}),
    )


def axial(n, t, x, y, z, d, h, op="cut"):
    return bore(n, t, x, y, z, d, h, [1, 0, 0], op)


def across(n, t, x, y, z, d, h, op="cut"):
    return bore(n, t, x, y, z, d, h, [0, 1, 0], op)


def cheek(n, t, pts, y, h, op="join"):
    c = prism(n, t, pts, 0, h, op)
    c[0]["params"]["plane"] = {
        "origin": [0, y, 0],
        "x_dir": [1, 0, 0],
        "y_dir": [0, 0, 1],
    }
    return c


def finish_part(n, color, focus, dist):
    return [
        command("material.create", name=PETG, density_g_cm3=1.27),
        command("material.assign", material=PETG, bodies=[n]),
        command("appearance.assign", bodies=[n], color=color),
        command(
            "view.set_home",
            camera={
                "target": focus,
                "yaw": -0.83,
                "pitch": 0.48,
                "distance": dist,
                "fov": 0.53,
            },
        ),
    ]


def cradle():
    n = YOKE
    # Both cheeks lie outside the moving forearm bearings. Leave the top open.
    rim = [
        [-25, -26],
        [25, -26],
        [25, 3],
        [18, 10],
        [10, 13],
        [-10, 13],
        [-18, 10],
        [-25, 3],
    ]
    c = prism(n, "Bearing bulkhead", rim, 53, 7, "new")
    c.extend(
        [
            axial(n, "Race stop", 52, 0, -5, 25.5, 6),
            axial(n, "6704 seat", 56, 0, -5, 27.1, 5),
        ]
    )
    outer = [
        [-6.6, -7.6],
        [8.55, -26],
        [53, -26],
        [53, 3],
        [42, 14],
        [13, 14],
        [-3, 9.6],
    ]
    light = [(11, -6), (17, -17), (39, -17), (46, -10), (46, -3), (36, 6), (18, 6)]
    for s, y in [(-1, -21.8), (1, 25)]:
        side = "Drive" if s < 0 else "Free"
        c += cheek(n, side + " girder", outer, y, 3.2)
        c.append(across(n, side + " eye", 0, y - 3.2, 0, 20.2, 3.2, "join"))
        c += cheek(n, side + " opening", light, y + 1, 5.2, "cut")
        c.append(across(n, side + " wrist journal", 0, y - 4, 0, 10.2, 5))
        if s < 0:
            c.append(box(n, "Pitch drive flat", 3.65, -25, -4, 2.6, 3.2, 8))
    c += [
        box(n, "Lower tray", 8.55, -22.8, -26, 44.45, 45.6, 3),
        box(n, "Lower relief", 16, -15, -27, 31, 30, 6, "cut"),
        box(n, "Motor saddle", 8.55, -14, -24, 3, 28, 55),
        box(n, "Lead exit", 7, -7, 7, 6, 14, 27, "cut"),
        box(n, "Saddle vent", 7, -9, -19, 6, 18, 16, "cut"),
    ]
    for j, y in enumerate([-14.6, 12.8]):
        c.append(box(n, "Saddle return " + str(j), 10, y, -23.6, 10, 1.8, 54.6))
    for i, (y, z) in enumerate([(y, z) for y in [-10.25, 10.25] for z in [3.3, 27.75]]):
        c.append(axial(n, "Servo seat " + str(i), 11, y, z, 6.6, 3.2, "join"))
        c.append(axial(n, "Case screw " + str(i), 7, y, z, 2.4, 8))
    return c + finish_part(n, BLUE, [26, 0, 0], 183)


def hub(data):
    n, z = HUB, data["roll"]
    c = [
        axial(n, "Roll journal", 49, 0, z, 19.94, 11.3, "new"),
        command(
            "solid.cone",
            name="Bearing land",
            base=[60.3, 0, z],
            axis=[1, 0, 0],
            diameter=20.4,
            top_diameter=21.5,
            height=1.6,
            operation="join",
            targets=[n],
        ),
        axial(n, "6704 shoulder", 61.9, 0, z, 21.5, 3.1, "join"),
    ]
    c += prism(
        n,
        "Drive tenon",
        [
            (y, z + dz)
            for y, dz in [
                (-8.2, -6.6),
                (-6.6, -8.2),
                (6.6, -8.2),
                (8.2, -6.6),
                (8.2, 6.6),
                (6.6, 8.2),
                (-6.6, 8.2),
                (-8.2, 6.6),
            ]
        ],
        65,
        16,
        "join",
    )
    c += [
        axial(n, "Spline bolt", 48, 0, z, 3.4, 7),
        axial(n, "Reach through", 53, 0, z, 8, 30),
    ]
    for j, (y, dz) in enumerate([(7, 0), (-7, 0), (0, 7), (0, -7)]):
        c.append(axial(n, "Drive dog " + str(j), 48, y, z + dz, 3.3, 4.6))
    for s in [-1, 1]:
        c.append(
            box(
                n,
                "Keeper slot " + str(s),
                75,
                -9,
                z + s * 6 - 1.35,
                3.4,
                18,
                2.7,
                "cut",
            )
        )
    return c + finish_part(n, BLUE, [65, 0, z], 93)


def keeper(data):
    # Insert along +Y. Barbs deflect toward the driver bore, then clear the stem.
    n, z = KEEPER, data["roll"]
    c = [box(n, "Grip", 75.2, -11.6, z - 8, 3, 3.1, 16, "new")]
    for s in [-1, 1]:
        c += prism(
            n,
            "Latch " + str(s),
            [
                (y, z + s * d)
                for y, d in [
                    (-9, 4.9),
                    (10.8, 4.9),
                    (10.8, 7),
                    (9, 7.9),
                    (8.5, 7.9),
                    (8.5, 7.1),
                    (-9, 7.1),
                ]
            ],
            75.2,
            3,
            "join",
        )
    return c + finish_part(n, GOLD, [77, 0, z], 63)


def arch(n, tag, x, y, d, z, h):
    # Print along +X. Keep the round seat and roof the crown at 45 degrees.
    a = d / 2**1.5
    return prism(
        n,
        "Vault " + tag,
        [(x, y - a), (x + a, y - a), (x + 2 * a, y), (x + a, y + a), (x, y + a)],
        z,
        h,
        "cut",
        False,
    )


def palm(data):
    n, z = PALM, data["roll"]
    # The entire back face sits at X=65. All shelves grow forward from it.
    c = prism(
        n,
        "Palm backbone",
        [[-60, -15], [-54, -21.5], [54, -21.5], [60, -15], [60, 33], [-60, 33]],
        65,
        4,
        "new",
    )
    c += [
        box(n, "Stem socket", 68, -12, z - 12, 6.8, 24, 24),
        box(n, "Torque flats", 64, -8.4, z - 8.4, 12, 16.8, 16.8, "cut"),
        box(n, "Servo floor", 65, 28, -18.5, 29.9, 47, 4.55),
        box(n, "Head rib", 68, -6, 6, 5, 12, 22),
        box(n, "Top chord", 68, -60, 27, 24, 120, 6),
    ]
    for i, s in enumerate([-1, 1]):

        def y(a, b, sign=s):
            return min(a * sign, b * sign)

        c += [
            box(n, "Lower chord " + str(i), 65, y(27, 60), -21.5, 27, 33, 5.2),
            box(n, "Backbone window " + str(i), 64, y(15, 50), -13, 6, 35, 24, "cut"),
            box(n, "Rail notch " + str(i), 77, y(10, 29), 26, 16, 19, 8, "cut"),
        ]
        for j, (x, a) in enumerate(data["gripper"][:2]):
            tag = f"{i}-{j}"
            c += [
                cylinder(n, "Shaft " + tag, x, s * a, FREE, 26, 8),
                cylinder(n, "Lower pivot " + tag, x, s * a, PILOT, -22, 9),
            ]
            c += arch(n, "Pivot " + tag, x, s * a, FREE, 26, 8)
            c += arch(n, "Pilot " + tag, x, s * a, PILOT, -22, 9)
    c += [
        box(n, "Coil ledge", 68, -49, 11.56, 22, 19, 3),
        box(n, "Spring stop", 68, -49, 14, 9, 3, 7),
        box(n, "Cable exit", 75, 58.5, -22, 22, 4, 9, "cut"),
    ]
    for i, x in enumerate([71.75, 92.25]):
        for j, y in enumerate([46.8, 71.25]):
            tag = f"{i}-{j}"
            c += [
                cylinder(n, "Foot " + tag, x, y, 5.2, -14.4, 3.05, "join"),
                cylinder(n, "M2 " + tag, x, y, 2.4, -23, 13),
                cylinder(n, "Head seat " + tag, x, y, 4.8, -23, 4.5),
            ]
            c += cheek(
                n,
                "Ramp " + tag,
                [
                    (x - 5.35, -14.1),
                    (x - 2.45, -11.35),
                    (x - 1.3, -11.35),
                    (x - 1.3, -14.1),
                ],
                y + 1.1,
                2.2,
            )
            c += arch(n, "Case hole " + tag, x, y, 2.4, -23, 13)
            c += arch(n, "Case head " + tag, x, y, 4.8, -23, 4.5)
    return c + finish_part(n, SIDE, [76, 6, 5], 236)


def jaw(data, side):
    n = JAW[side]
    s = 1 if side == "L" else -1
    x, y = data["gripper"][2]
    out = data["gripper"][3][1]
    o = y - 10

    def plan(t, xy, z, h, op="join"):
        return prism(n, t, [[a, b * s] for a, b in xy], z, h, op, False)

    # Standing ribs carry the pad from the upper to the lower fork. The back is flat for printing.
    c = plan(
        "Pad shell",
        [(131, 2), (171, 2), (171, 17), (164, 26), (147, 30), (132, 30), (131, 26)],
        -26,
        46,
        "new",
    )
    c += plan(
        "Jaw spine",
        [(131, 18), (140, 22), (149, 28), (137, out + 6), (131, out + 6)],
        -26,
        46,
    )
    cheek = [
        (x - 6, y),
        (x, y - 6),
        (132, y - 6),
        (142, 18),
        (148, 28),
        (137, out + 6),
        (x, out + 6),
        (x - 6, out),
    ]
    for j, (z, h) in enumerate([(27, 6), (-29, 3), (-21.5, 7)]):
        c += plan("Hinge leaf " + str(j), cheek, z, h)
        for i, b in enumerate([y, out]):
            c.append(cylinder(n, f"Pivot {j} {i}", x, s * b, 12, z, h, "join"))
    c += plan(
        "Upper saddle",
        [(131, 12), (141, 17), (147, 28), (137, out + 6), (131, out + 6)],
        19,
        9,
    )
    for i, b in enumerate([y, out]):
        for t, d, z, h in [
            ("Free", FREE, 26, 8),
            ("Lug", PILOT, -22, 8),
            ("Floor", FREE, -30, 4.2),
            ("Recess", 7.6, -30, 2.5),
        ]:
            c.append(cylinder(n, t + " " + str(i), x, s * b, d, z, h))
    # Exact offset from the reusable 1.6 mm neoprene contact skins.
    c.append(cylinder(n, "Donut seat", 151, s * (o - 50), 103.2, -31, 66))
    apex = o + 12 + 1.6 * sqrt(2)
    c += plan(
        "Pipe seat", [(151, apex), (125, apex - 26), (177, apex - 26)], -31, 66, "cut"
    )
    return c + finish_part(n, "#49738A", [145, s * 23, 0], 155)


def sector(n, x, y, s, base, height):
    # Module 1, sector pitch circle tangent to the roll centerline.
    z = 77
    pitch = z / 2
    pressure = radians(20)
    rb = pitch * cos(pressure)
    root = pitch - 1.25

    def width(r):
        a = acos(rb / r)
        return pi / (2 * z) + (tan(pressure) - pressure) - (tan(a) - a) - 0.07 / pitch

    def pt(a, r):
        return [x - r * sin(a), y - s * r * cos(a)]

    step = 2 * pi / z
    p = [[x, y]]
    radii = [root, 37.8, 38.5, 39.05, pitch + 1]
    # Half-tooth phasing on the follower, with a full tooth beyond both grip limits.
    for i in range(-1, 15):
        a = (i + (0.5 if s < 0 else 0)) * step
        p.extend(pt(a - width(r), r) for r in radii)
        p.extend(pt(a + width(r), r) for r in reversed(radii))
    c = prism(n, "Involute sector", p, base, height, "new", False)
    return c


FORK_NAMES = {
    "LD": "Servo-fork",
    "RD": "Follower-fork",
    "LI": "Port-idler",
    "RI": "Starboard-idler",
}
TOP = 36.6
SPLINE_SEAT = 37.7


def location(x, y, z):
    return [1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, z]


def forks(data, code, lower=False):
    pos = {p["name"]: p["local"][3::4] for p in data["parts"]}
    side = code[0]
    drive = code[1] == "D"
    s = 1 if side == "L" else -1
    i = 0 if drive else 1
    (x, y), (u, v) = [(a, s * b) for a, b in data["gripper"][i::2]]
    L = hypot(u - x, v - y)
    if abs(L - 47) > 1e-6:
        raise ValueError("Review the fork web clearance")

    def rect(a, b, h):
        return [
            [x + ((u - x) * p - (v - y) * q) / L, y + ((v - y) * p + (u - x) * q) / L]
            for p, q in [(a, -h), (b, -h), (b, h), (a, h)]
        ]

    def cross_key(part, points, half_width, op):
        # The slide runs across the link. Both pivots block withdrawal.
        dx, dy = (u - x) / L, (v - y) / L
        section = prism(part, "Cross slide", points, 0, 2 * half_width, op)
        section[0]["params"]["plane"] = {
            "origin": [x - dy * half_width, y + dx * half_width, 0],
            "x_dir": [dx, dy, 0],
            "y_dir": [0, 0, 1],
        }
        return section

    if not lower:
        name = FORK_NAMES[code]
        base = 37 if drive else 33.5
        crown = base + TOP - 33.5
        cmds = []
        if drive:
            cmds += sector(name, x, y, s, base, crown - base)
            cmds.append(
                cylinder(name, "Sector root", x, y, 14, base, crown - base, "join")
            )
        cmds += prism(
            name,
            "Upper rail",
            rect(0, L, 4),
            base,
            crown - base,
            "join" if drive else "new",
            False,
        )
        for j, (a, b) in enumerate([(x, y), (u, v)]):
            cmds.append(
                cylinder(
                    name, "Thread boss " + str(j), a, b, 10, 33.5, crown - 33.5, "join"
                )
            )
            cmds.append(cylinder(name, "M4 tap " + str(j), a, b, PILOT, 33, 9))
            if drive:
                seat = SPLINE_SEAT if code == "LD" and j == 0 else TOP
                cmds.append(cylinder(name, "Recess " + str(j), a, b, 7.6, seat, 5))
                # The recess roof bridges in two strips around the tap pilot.
                cmds.append(
                    box(
                        name,
                        "Bridge slot " + str(j),
                        a - 1.75,
                        b - 3.65,
                        seat - 0.28,
                        3.5,
                        7.3,
                        0.3,
                        "cut",
                    )
                )
                cmds.append(
                    box(
                        name,
                        "Pilot square " + str(j),
                        a - 1.75,
                        b - 1.75,
                        seat - 0.56,
                        3.5,
                        3.5,
                        0.3,
                        "cut",
                    )
                )
        cmds += cross_key(
            name,
            [
                (22, base + 0.5),
                (32, base + 0.5),
                (32, 26.7),
                (29.6, 26.7),
                (29.6, 26.5),
                (30.95, 24.8),
                (23.05, 24.8),
                (24.4, 26.5),
                (24.4, 26.7),
                (22, 26.7),
            ],
            3,
            "join",
        )
        return cmds + finish_part(name, GOLD if drive else BLUE, [94, s * 29, 30], 165)

    name = SHOES[code]
    cmds = []
    cmds += prism(name, "Lower rail", rect(0, L, 4), 23.5, 3, "new", False)
    for j, (a, b) in enumerate([(x, y), (u, v)]):
        cmds.append(cylinder(name, "Lower eye " + str(j), a, b, 10, 23.5, 3, "join"))
    if code == "LD":
        for j in range(2):
            a, b, _ = pos["CSK_M3x6_grip_horn_" + str(j)]
            cmds.extend(
                [
                    cylinder(name, "Horn ear " + str(j), a, b, 9, 23.5, 3, "join"),
                    cylinder(name, "Horn clearance " + str(j), a, b, 3.4, 23, 4),
                    command(
                        "solid.cone",
                        name="Horn seat " + str(j),
                        base=[a, b, 24.78],
                        diameter=3.4,
                        top_diameter=6.5,
                        height=1.55,
                        operation="cut",
                        targets=[name],
                    ),
                    cylinder(name, "Head land " + str(j), a, b, 6.5, 26.33, 1),
                ]
            )
        cmds.append(cylinder(name, "Spline recess", x, y, 6.35, 23, 2.45))
        cmds.append(
            box(name, "Spline bridge", x - 2.2, y - 2.46, 25.4, 4.4, 4.92, 0.33, "cut")
        )
    if code == "RD":
        cmds.append(cylinder(name, "Coil arbor", x, y, 7.5, 14.95, 9, "join"))
        cmds += prism(
            name, "Spring leg catch", rect(8.4, 11, 1.75), 18, 6, "join", False
        )
    for j, (a, b) in enumerate([(x, y), (u, v)]):
        cmds.append(cylinder(name, "Lower guide " + str(j), a, b, FREE, 23, 4))
    cmds += cross_key(
        name,
        [
            (24.12, 27),
            (29.88, 27),
            (29.88, 26.5),
            (31.47, 24.5),
            (22.53, 24.5),
            (24.12, 26.5),
        ],
        5,
        "cut",
    )
    return cmds + finish_part(name, SIDE, [102, s * 29, 25], 140)


SHOES = {c: n + "-shoe" for c, n in FORK_NAMES.items()}
HUB = "Roll-stem"
KEEPER = "Stem-clip"
TIE_ROD = "Jaw-tie"

CUSTOM = (
    YOKE,
    HUB,
    KEEPER,
    *SHOES.values(),
    *FORK_NAMES.values(),
    TIE_ROD,
    PALM,
    *JAW.values(),
)
SOCKET = "SHCS_M4x12_base_0"
BUTTON = "BHCS_M4x8_hub_J1"


def tie_rod():
    n = TIE_ROD
    c = [box(n, "Lower strut", 0, -3.2, 0, 47, 6.4, 3, "new")]
    for i in [0, 47]:
        c.extend(
            [
                cylinder(n, "Eye " + str(i), i, 0, 10, 0, 3, "join"),
                cylinder(n, "M4 free " + str(i), i, 0, FREE, -1, 5),
            ]
        )
    return c + [
        command("material.create", name=PETG, density_g_cm3=1.27),
        command("material.assign", material=PETG, bodies=[n]),
        command("appearance.assign", bodies=[n], color=BLUE),
    ]


def build_grip(data, root, run):
    parts = root / "Library/Arm/Parts"
    parts.mkdir(parents=True, exist_ok=True)
    designs = {YOKE: cradle(), PALM: palm(data), TIE_ROD: tie_rod()}
    designs.update({n: jaw(data, k) for k, n in JAW.items()})
    designs.update({n: forks(data, k) for k, n in FORK_NAMES.items()})
    designs.update({n: forks(data, k, True) for k, n in SHOES.items()})
    designs[HUB] = hub(data)
    designs[KEEPER] = keeper(data)
    for name, steps in designs.items():
        result = run(
            root,
            steps,
            root / (name + ".json"),
            save=parts / (name + ".sc"),
            measure=True,
        )
        if result["body_count"] != 1 or not result["bodies"][0]["closed"]:
            raise ValueError(name)
        print(name, round(result["bodies"][0]["volume_mm3"], 2), flush=True)


def install_grip(data):
    items = data["parts"]
    old = {p["name"]: p for p in items}
    remove = {
        k
        for k in old
        if k.startswith(("Pin_D4", "Sector_m1_77T", "Washer_LD", "Washer_RD"))
        or (k.startswith("Link_") and old[k]["group"].startswith("LK_"))
    }
    remove.update(
        k
        for k in old
        if k.startswith(
            (
                "Clevis_",
                "Insert_M3_clevis_",
                "CSK_M3x6_clevis_",
                "BHCS_M3x6_clevis_",
                "BHCS_M3x8_palmhub_",
            )
        )
        or k == "Roll_Hub"
    )
    if len(remove) != 55:
        raise ValueError(remove)
    data["parts"] = [p for p in items if p["name"] not in remove]
    for k, n in [
        ("Roll_Housing", YOKE),
        ("Gripper_Palm", PALM),
        ("Jaw_Block_L", JAW["L"]),
        ("Jaw_Block_R", JAW["R"]),
    ]:
        old[k].update(
            path=f"Parts/{n}.sc", source=f"{REV} PETG", local=location(0, 0, 0)
        )

    def add(name, n, group, m, hw=False):
        path = old[n]["path"] if hw else f"Parts/{n}.sc"
        data["parts"].append(
            {
                "name": name,
                "path": path,
                "group": group,
                "local": m,
                "kind": "CAT" if hw else "PRINT",
                "source": n if hw else f"{REV} PETG",
                "solids": 1,
            }
        )

    for n in (HUB, KEEPER):
        add(n, n, "HEAD", location(0, 0, 0))
    for code, n in FORK_NAMES.items():
        side = code[0]
        s = 1 if side == "L" else -1
        i = 0 if code[1] == "D" else 1
        (x, y), (u, v) = [(a, s * b) for a, b in data["gripper"][i::2]]
        dx, dy = (u - x) / 47, (v - y) / 47
        group = "LK_" + code
        add(n, n, group, location(0, 0, 0))
        add(SHOES[code], SHOES[code], group, location(0, 0, 0))
        add(
            "Lower " + code, TIE_ROD, group, [dx, -dy, 0, x, dy, dx, 0, y, 0, 0, 1, -25]
        )
        for k, (a, b) in enumerate([(x, y), (u, v)]):
            # Catalog Y axis points toward the socket head. Root diameters model thread engagement.
            seat = SPLINE_SEAT if code == "LD" and not k else TOP
            add(
                f"Upper {code} {k}",
                SOCKET,
                group,
                [1, 0, 0, a, 0, 0, -1, b, 0, 1, 0, seat - 4],
                True,
            )
        add(
            "Lug " + code,
            SOCKET,
            "JAW_" + side,
            [1, 0, 0, u, 0, 0, 1, v, 0, -1, 0, -27.5 + 4],
            True,
        )
        add(
            "Lower pivot " + code,
            BUTTON,
            "HEAD",
            [
                1,
                0,
                0,
                x + 0.000184701406,
                0,
                0,
                -1,
                y + 0.000414791192,
                0,
                1,
                0,
                -25.15 + 2.005,
            ],
            True,
        )


def grip_plates(root, run, validate):
    """Keep the flat parts together and isolate the three tree-supported parts."""
    folder = root / "print"
    folder.mkdir(exist_ok=True)
    plates = {
        FORKS: [
            ("Servo-fork", [-22, 57, 40.1], 0, 180),
            ("Follower-fork", [74, 12, 40.1], 0, 180),
            (PALM, [42, 136, -65], 1, -90),
            (SHOES["LD"], [1, 55, -23.5], 0, 0),
            (SHOES["RD"], [61, 55, 26.5], 0, 180),
            ("Port-idler", [-7, 167, TOP], 0, 180),
            ("Starboard-idler", [51, 80, TOP], 0, 180),
            (SHOES["LI"], [-7, 118, -23.5], 0, 0),
            (SHOES["RI"], [51, 205, -23.5], 0, 0),
            (HUB, [194, 123, -49], 1, -90),
            (KEEPER, [194, 160, -75.2], 1, -90),
            *((TIE_ROD, [x, y, 0], 0, 0) for x in [76, 144] for y in [189, 205]),
        ],
        CRADLE: [
            (YOKE, [51, 111, 26], 0, 0),
            (JAW["L"], [160, 45, 171], 1, 90),
            (JAW["R"], [160, 175, 171], 1, 90),
        ],
    }
    for title, places in plates.items():
        cmds = []
        for name, xyz, ax, deg in places:
            cmds.append(
                command(
                    "component.insert_design",
                    name=name,
                    path="../Library/Arm/Parts/" + name + ".sc",
                    reuse=True,
                    translate=xyz,
                    axis=[int(i == ax) for i in range(3)],
                    angle=f"{deg} deg",
                )
            )
        f = folder / (plate_name(title) + ".sc")
        result = run(folder, cmds, f.with_suffix(".json"), save=f, measure=True)
        validate(result["bodies"], len(places))
        run(
            folder,
            [command("file.export", path=str(f.with_suffix(".stl")), overwrite=True)],
            folder / (title + "-export.json"),
            f,
        )
        print(f.with_suffix(".stl"), flush=True)
