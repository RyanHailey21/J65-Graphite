"""Check the native source files and the assembly rather than regenerating parts."""
import csv
import json
import unittest
from collections import Counter
from cad.drive import LIBRARY, PRINTED, SLOTTED_P03
from cad.make import assembly
from tools.parts import INDEX, MODEL, document, inventory, placements, sources, verify


class Parts(unittest.TestCase):
    def test_encoder_preview(self):
        from tools.encoder import harness, layout, COLORS
        sealed = assembly()
        preview = assembly(slotted=True)
        changed = [(a, b) for a, b in zip(sealed, preview, strict=True) if a != b]
        (old, new), = changed
        self.assertEqual(old["params"]["name"], PRINTED["P03"])
        self.assertEqual(new["params"]["name"], SLOTTED_P03)
        self.assertEqual(new["params"]["parent"], "Sensor - Frame")
        # Axial extents of the two opposed Rev M encoder stacks, in world mm.
        bodies = [
            dict(name=name, center_of_mass=[0, sign*lo, 0],
                 bbox={"min": [0, min(sign*lo, sign*hi), 0], "max": [0, max(sign*lo, sign*hi), 0]})
            for sign in (-1, 1)
            for name, lo, hi in [("Motor PCB", 168, 169.6), ("Motor AS5600", 166.5, 168),
                                 ("Motor magnet", 162.5, 165)]
        ]
        commands, _ = harness(layout(), LIBRARY/(SLOTTED_P03+".sc"), bodies)
        routes = [c["params"] for c in commands if c["command"] == "route.create"]
        self.assertEqual(len(routes), 8)
        self.assertEqual({c["name"] for c in routes}, {f"J{i} {s}" for i in (1, 2) for s in COLORS})
        for route in routes:
            anchors = route["anchors"]
            self.assertTrue(all(a["occurrence"] == "GROUND:1" for a in anchors))
            self.assertAlmostEqual(abs(anchors[0]["point"][1]), 186.14)
            self.assertEqual(abs(anchors[-1]["point"][1]), 16)

    def test_unit_inventory(self):
        self.assertEqual(inventory(), INDEX.read_text(encoding="utf8"))
        with INDEX.open(encoding="utf8", newline="") as f:
            qty = {row[0]: int(row[1]) for row in list(csv.reader(f))[1:]}
        self.assertEqual(len(qty), 22)
        self.assertEqual(sum(v for k,v in qty.items() if k.startswith("M3x")), 29)
        for item, count in [("M3x40-socket-head",9), ("Bearing-6005ZZ",4), ("Bearing-625ZZ",6),
                            ("Dowel-3x25",61), ("Dowel-5x25",6)]:
            self.assertEqual(qty[item+".sc"], count)
        for key,part in PRINTED.items():
            self.assertEqual(qty[part+".sc"], 12 if key=="P12" else 1)

    def test_only_linked_geometry(self):
        self.assertEqual(verify(), (25,135))
        self.assertTrue(all(p["reuse"] for p in placements()))
        allowed = {"component.create", "component.insert_design", "joint.as_built",
                   "joint.motion_link", "joint.solve", "motion.study", "explode.create", "view.save"}
        self.assertEqual({c["command"] for c in assembly()}, allowed)
        saved = document(MODEL)
        self.assertTrue(all(f["type"] == "import" for f in saved["features"]))
        self.assertEqual(len(sources()), 26)

    def test_part_links_and_finishes(self):
        saved = document(MODEL)
        for link in saved["links"].values():
            with self.subTest(path=link["path"]):
                source = document(MODEL.parent / link["path"])
                for name in link["source_names"]:
                    self.assertEqual(saved["materials"][name], source["materials"][name])
                    self.assertEqual(saved["appearances"]["bodies"][name]["color"],
                                     source["appearances"]["bodies"][name]["color"])

    def test_tapped_seats(self):
        screws = [p for p in placements() if p["name"].startswith("M3x")]
        self.assertEqual(Counter(p.get("parameters", {}).get("shankDia") for p in screws),
                         {"2.55 mm":21, None:8})

    def test_encoder_mount(self):
        from cad.drive import LIBRARY
        for name, diameter in [(PRINTED["P03"], "2.55 mm"), ("Encoder-AS5600", "3.2 mm")]:
            model = document(LIBRARY / (name + ".sc"))
            params = {p["name"]: p["expr"] for p in model["params"]}
            self.assertEqual(params["mountPitch"], "17 mm")
            self.assertEqual(params["mountDia"], diameter)
            cuts = [f for f in model["features"] if "mountDia" in str(f.get("radius", ""))]
            self.assertEqual(len(cuts), 4)
            self.assertTrue(all(f["operation"] == "cut" and not f["suppressed"] for f in cuts))
        seats = [p["translate"] for p in placements()
                 if p["parent"] == "Sensor - Frame" and p["name"] == "M3x6-socket-head"]
        self.assertCountEqual(seats, [[x,y,-37] for x in (-8.5,8.5) for y in (-8.5,8.5)])
