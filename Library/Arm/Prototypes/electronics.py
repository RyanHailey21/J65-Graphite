"""Fixed-base fit models. Dimensions in mm. See docs/wiring for provisional features."""
from cad.arm import command
from .links import box, cylinder, finish

PITCH = 2.54
SOCKET = 14
BOARD = (56.3, 39.7, 1.6)
# Relative to board centre, bottom copper at z=0. These are routing stations only.
HEADER = BOARD[0]/2 + 2.54
ROWS = {"GND": 2, "VCC": 1, "SCL": -1, "SDA": -2}
RAIL = "Controller rail"
EYE = "Harness eye"


def supports():
    # Print flat on the broad XZ face. One mirrored pair each, no support.
    return {
        RAIL: [box(RAIL, "Rail", -27, 0, 0, 54, 5, 24, "new"),
               box(RAIL, "Window", -24, -1, 3, 48, 7, 18, "cut"),
               *[box(RAIL, "Deck foot", x, 5, 0, 8, 14.5, 2, "join") for x in (-27, 19)],
               *finish(RAIL, "#297784", 0, 110)],
        EYE: [box(EYE, "Foot", 0, 0, 0, 9, 6, 13, "new"),
              box(EYE, "Guide", 0, 0, 11, 19, 6, 14, "join"),
              box(EYE, "Passage", 2, -1, 12, 15, 8, 11, "cut"),
              *finish(EYE, "#297784", 9, 80)],
    }


def controller():
    """Makerbase V3.2 PLUS with the pictured ESP32. Connector envelopes, no netlist."""
    commands, names = [], []
    def part(name, center, size, color="#282e37"):
        names.append(name)
        commands.append(command("solid.box", name=name, body_name=name, center=center,
                                length=size[0], width=size[1], height=size[2], operation="new_body"))
        commands.append(command("appearance.assign", bodies=[name], color=color))

    pcb = "MKS Dual FOC V3.2 PLUS"
    w, d, t = BOARD
    part(pcb, [0, 0, t/2], BOARD, "#1e2e37")
    for a in (-1, 1):
        for b in (-1, 1):
            commands.append(cylinder(pcb, "Board hole", a*(w/2-3), b*(d/2-3), 3, -1, t+2))
        part(f"Driver {a}", [-5+9*a, 0, t+1], [7, 8, 2])
        part(f"ESP32 strip {a}", [-4, a*10.5, -4], [13*PITCH, PITCH, 8])
        name = f"Capacitor {a}"
        names.append(name)
        commands += [command("solid.cylinder", name=name, body_name=name,
                             base=[-6+11*a, 14.5, t], height=11, diameter=8, operation="new_body"),
                     command("appearance.assign", bodies=[name], color="#adb4ba")]
    for title, n, y in [("DC input", 2, 16), ("Motor phases", 6, -16)]:
        part(title, [-6, y, t+5], [5.08*n, 8, 10], "#53a358")
        for k in range(n):
            name = title+f" screw {k+1}"
            names.append(name)
            commands.append(command("solid.cylinder", name=name, body_name=name,
                                    base=[-6+(k-(n-1)/2)*5.08, y, t+10], height=.25,
                                    diameter=3.5, operation="new_body"))
            commands.append(command("appearance.assign", bodies=[name], color="#c4cdd1"))
    part("LOLIN32 Lite", [-3, 0, -8.8], [49.5, 25.5, 1.6], "#212730")
    part("ESP32", [-10, 0, -10.1], [7, 7, 1])
    part("USB micro", [19, 2, -11.1], [7, 8, 3], "#b6bbc2")
    part("Battery connector", [19, -9, -12.1], [7, 6, 5], "#ebeacf")
    part("2x9 right angle", [HEADER-PITCH, 0, t+PITCH], [2*PITCH, 9*PITCH, 2*PITCH])
    for bank in (1, 2):
        for row in range(-4, 5):
            xyz = station(bank, row)
            used = row in ROWS.values()
            size = [SOCKET, PITCH, PITCH] if used else [6, .64, .64]
            part(f"Bank {bank} position {5-row}", [HEADER+size[0]/2, *xyz[1:]],
                 size, "#363a43" if used else "#d5aa4d")
    return commands, names


def station(bank, row):
    return HEADER+SOCKET, row*PITCH, BOARD[2]+(bank-.5)*PITCH
