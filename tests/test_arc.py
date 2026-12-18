"""Guard the interfaces to the unchanged ARC hubs and Rev K covers."""
from math import cos, hypot, pi, sin, sqrt
from struct import iter_unpack
import unittest

from cad.drive import LIBRARY, PRINTED
from tools.arc import ROOT, stow
from tools.parts import document, placements


class ArcInterfaces(unittest.TestCase):
    def test_carrier_socket(self):
        data = (ROOT / "Print/P09-output-carrier.stl").read_bytes()
        vertices = {(round(t[i], 3), round(t[i+1], 3), round(t[i+2], 3))
                    for t in iter_unpack("<12fH", data[84:]) for i in (3, 6, 9)}
        # Head seat, screw clearance, hex, then the journal pilot in print coordinates.
        for z, radius in [(24.3, 4.5), (24.3, 2.15), (26.8, 2.15),
                          (32.8, 10.15), (39.8, 10.15)]:
            self.assertGreater(sum(h == z and abs(hypot(x, y)-radius) < .001
                                   for x, y, h in vertices), 40)
        for z in (26.8, 32.8):
            for i in range(6):
                a = (i+.5)*pi/3
                r = 17.2/sqrt(3)
                self.assertIn((round(r*cos(a), 3), round(r*sin(a), 3), z), vertices)

    def test_frame_seats(self):
        screws = {tuple(round(v, 4) for v in p["translate"]) for p in placements()
                  if p["name"] == "M3x40-socket-head" and p["translate"][2] == 71}
        self.assertEqual(len(screws), 6)
        for side in "LR":
            frame = document(LIBRARY / "ARC" / f"Shoulder-{side}.sc")
            for diameter, start in [(3.4, 52), (6.6, 71)]:
                holes = {tuple(round(v, 4) for v in f["base"]) for f in frame["features"]
                         if f.get("radius") == f"({diameter} mm) / 2"
                         and f["operation"] == "cut" and not f["suppressed"]}
                self.assertEqual(holes, {(x, y, start) for x, y, _ in screws})

    def test_opposed_hubs(self):
        commands = stow(ROOT, dict(shoulder=[-160, 215], angles=[160, 10]))
        carriers = {p["parent"]: p["matrix"] for c in commands
                    if (p := c["params"]).get("name") == PRINTED["P09"]}
        for joint, sign, angle in [("J1", -1, 20), ("J2", 1, 10)]:
            m = carriers[joint]
            self.assertEqual(m[3::4], [-160, sign*131, 215])
            self.assertEqual(m[2::4], [0, -sign, 0])
            self.assertAlmostEqual(m[0], cos(angle*pi/180))
            self.assertAlmostEqual(m[1], -sin(angle*pi/180))
