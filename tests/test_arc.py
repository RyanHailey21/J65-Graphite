"""Guard the ARC arm interfaces and the Rev M drive baseline."""
from math import cos, hypot, pi, sin, sqrt
from struct import iter_unpack
import unittest
from unittest.mock import patch
import tempfile
from pathlib import Path

import json
from cad.drive import LIBRARY, ACTIVE
from cad.arm import assembly, LAYOUT
from tools.arc import ROOT, MODEL
from tools.parts import document, placements


class ArcInterfaces(unittest.TestCase):
    def test_planetary_crank_retention(self):
        from tools.arm_hardware import J1_WASHER, J2_WASHER
        from tools.planetary_arm import check_retainers

        def washer(name, y, diameter):
            r = diameter / 2
            return dict(name=name, material="Steel", volume_mm3=pi * (r*r - 2.1**2) * 0.8,
                        bbox={"min": [-160-r, y-0.4, 215-r], "max": [-160+r, y+0.4, 215+r]})

        parts = [
            washer(J1_WASHER, -32.6, 13.2),
            washer(J2_WASHER, 29.6, 12),
            dict(name="J1 square journal", bbox={"max": [0, -33, 0]}),
            dict(name="6701ZZ bearing 12x18x4 inner race (CRANK:1)", bbox={"max": [0, -33, 0]}),
        ]
        check_retainers(parts)
        with self.assertRaisesRegex(ValueError, "washer size"):
            check_retainers([washer(J1_WASHER, -32.6, 12), *parts[1:]])
        parts[-1]["bbox"]["max"][1] -= 0.1
        with self.assertRaisesRegex(ValueError, "retainer face"):
            check_retainers(parts)

    def test_preview_handoff(self):
        from tools.solidcraft_session import show

        current = ROOT / "build/example/cad/arm.sc"
        old, edited, other = (current.with_name(n + ".sc") for n in ("old", "edited", "other"))
        link = dict(file=str(current), found=True, changed=False, component=3)
        tabs = [
            dict(document_id=i, path=str(p), dirty=p == edited, active=i == 0)
            for i, p in enumerate((current, old, edited, other))
        ]
        calls = []

        class Desktop:
            def call_command(self, *, id, params=None, document=None):
                calls.append(id)
                if id == "document.list":
                    return {"documents": tabs}
                if id == "component.links":
                    return {"links": [link]}
                if id == "document.activate":
                    for t in tabs:
                        t["active"] = t["document_id"] == params["document_id"]
                if id == "document.close":
                    assert params == {"document_id": 1, "discard": False}
                    assert tabs[1]["active"]
                    tabs.pop(1)

        for field, value in (("found", False), ("changed", True)):
            link[field] = value
            with self.assertRaises(ValueError):
                show(Desktop(), current, {old, edited}, 1)
            self.assertNotIn("document.close", calls)
            link[field] = not value
        self.assertIn("component.update_links", calls)
        self.assertEqual(show(Desktop(), current, {old, edited}, 1), {current, edited, other})
        self.assertTrue(tabs[0]["active"])

    def test_arm_fit_plate(self):
        from tools.arm_plate import plate
        data = json.loads(LAYOUT.read_bytes())
        parts = {p["name"]: p["path"] for p in data["parts"]}
        inserts = [c["params"] for c in plate(data)
                   if c["command"] == "component.insert_design"]
        names = {p["name"] for p in inserts}
        self.assertEqual(len(inserts), 22)
        self.assertEqual(len(names), len(inserts))
        self.assertTrue({"J1_Output_Hub", "J2_Output_Hub_Journal",
                         "Level_Hub_Elbow", "Level_Hub_Wrist",
                         "Roll_Hub", "Wrist_Shaft_Coupler"} <= names)
        for p in inserts:
            self.assertEqual(p["path"], "../../Library/Arm/" + parts[p["name"]])
            self.assertTrue(p["reuse"])

    def test_socket_relief(self):
        for name, faces, relief in [("Level_Rocker_CF3", 6, .1),
                                    ("Wrist_Level_Member_CF3", 6, .1),
                                    ("Crank_L", 1, .075)]:
            features = document(LIBRARY / "Arm/Parts" / (name + ".sc"))["features"]
            cuts = [f for f in features if f["type"] == "offset_face"
                    and not f["suppressed"] and len(f["faces"]) == faces]
            self.assertIn(-relief, [float(f["distance"]) for f in cuts], name)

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

    def test_shoulder_drift(self):
        from tools.arc import check_shoulders
        with patch("tools.arc.shoulder_metrics", side_effect=[[1000.] * 10, [1000.00002] * 10]):
            with self.assertRaisesRegex(ValueError, "Shoulder-L"):
                check_shoulders(LIBRARY)

    def test_cli_lookup(self):
        from tools.solidcraft_cli import solidcraft_cli
        with tempfile.TemporaryDirectory() as tmp, patch("os.getenv", return_value=tmp), \
                patch("shutil.which", return_value=None) as which:
            with self.assertRaises(FileNotFoundError):
                solidcraft_cli()
            local = Path(tmp) / "Programs/SolidCraft/solidcraft-cli.exe"
            local.parent.mkdir(parents=True)
            local.touch()
            self.assertEqual(solidcraft_cli(), str(local.resolve()))
            which.return_value = str(ROOT / "preferred")
            self.assertEqual(solidcraft_cli(), which.return_value)

    def test_frame_seats(self):
        screws = {tuple(round(v, 4) for v in p["translate"]) for p in placements()
                  if p["name"] == "M3x40-socket-head" and p["translate"][2] == 71}
        self.assertEqual(len(screws), 6)
        for side in "LR":
            frame = document(LIBRARY / "Arm/Parts" / f"Shoulder-{side}.sc")
            for diameter, start in [(3.4, 67), (6.6, 71)]:
                holes = {tuple(round(v, 4) for v in f["base"]) for f in frame["features"]
                         if f.get("radius") == f"({diameter} mm) / 2"
                         and f["operation"] == "cut" and not f["suppressed"]}
                self.assertEqual(holes, {(x, y, start) for x, y, _ in screws})

    def test_sleeves(self):
        from tools.revision import print_events
        line = "| date | A01-A03-x6-P04-P09.gcode | " + "a"*64 + " | Sliced | - | - | - | - |"
        self.assertEqual(print_events(line)[0]["parts"], ["A01"]+["A03"]*6+["P04","P09"])
        commands = assembly(json.loads(LAYOUT.read_bytes()))
        sleeves = [c["params"]["translate"] for c in commands if c["params"].get("name") == "ARC sleeve"]
        for sign in (-1, 1):
            group = [(x,z) for x,y,z in sleeves if y == sign*78]
            self.assertEqual(len(set(group)), 6)
            for x,z in group:
                self.assertAlmostEqual(hypot(x+160,z-215), 58.5)
        data = (ROOT / "Print/ARC/Sleeve.stl").read_bytes()
        self.assertEqual({(round(hypot(t[i], t[i+1]), 2), round(t[i+2], 2))
                          for t in iter_unpack("<12fH", data[84:]) for i in (3,6,9)},
                         {(r,z) for r in (1.7,5.3) for z in (0,15)})

    def test_opposed_hubs(self):
        commands = assembly(json.loads(LAYOUT.read_bytes()))
        drives = [c["params"] for c in commands if c["params"].get("flexible")]
        links = [c["params"] for c in commands if c["command"] == "joint.motion_link"]
        self.assertEqual(len(drives), 2)
        for i, sign, angle in [(0, -1, 20), (1, 1, 10)]:
            self.assertEqual(drives[i]["path"], "J65.sc")
            self.assertEqual(drives[i]["translate"], [-160, sign*131, 215])
            self.assertEqual(drives[i]["angle"], f"{sign*90} deg")
            self.assertEqual(links[i]["ratio"], -sign*ACTIVE.ratio)
            self.assertEqual(links[i]["offset"], -angle*ACTIVE.ratio)

    def test_linked_arm(self):
        data = json.loads(LAYOUT.read_bytes())
        parts = data["parts"]
        self.assertEqual((len(parts), sum(p["solids"] for p in parts)), (206, 266))
        self.assertEqual(len(data["poses"]), 14)
        self.assertEqual(len(data["poses"]["STOW"]["frames"]), 17)
        sources = {p["path"] for p in parts}
        self.assertEqual(len(sources), 92)
        saved = document(MODEL)
        links = saved["links"]
        expected = [c["params"] for c in assembly(data) if c["command"]=="component.insert_design"]
        placements = [o for o in saved["occurrences"] if str(o["component"]) in links]
        parents = {c["id"]: c["name"] for c in saved["components"]}
        self.assertEqual((len(links), len(placements)), (97, 222))
        self.assertEqual(len(expected), len(placements))
        for item, occurrence in zip(expected, placements):
            path = links[str(occurrence["component"])]["path"]
            self.assertEqual(path.replace(chr(92), "/"), item["path"])
            self.assertTrue((MODEL.parent/path).is_file())
            self.assertEqual(parents[occurrence["parent"]], item["parent"])
            if "matrix" in item:
                actual = [v for row in list(zip(*occurrence["transform"]))[:3] for v in row]
                for a, b in zip(actual, item["matrix"]):
                    self.assertAlmostEqual(a, b)
        native = list((LIBRARY/"Arm/Parts").glob("*.sc"))
        self.assertEqual(len(native), 49)
        for part in native:
            types = {f["type"] for f in document(part)["features"]}
            self.assertNotIn("import", types, part)
            self.assertIn("extrude", types, part)
        self.assertEqual(len(saved["assembly"]["joints"]), 27)
        self.assertEqual({s["name"] for s in saved["assembly"]["studies"]}, {"Donut","Pipe","Inspection"})
