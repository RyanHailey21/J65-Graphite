"""Check the native source files and the assembly rather than regenerating parts."""
import csv
import json
import unittest
from collections import Counter
from cad.drive import LIBRARY, PRINTED, SLOTTED_P03, P06_CARRIER, P06_KEEPER
from cad.make import assembly
from tools.parts import INDEX, MODEL, document, inventory, placements, sources, verify


class Parts(unittest.TestCase):
    def test_compact_preview(self):
        from cad.drive import COMPACT, COMPACT_PRINTED, ENCODER_EXTRA_BODIES
        from Library.compact import INNER, OUTER, OUTPUT, OUTPUT_FACE, recipes
        from tools.compact import inventory as comparison_inventory
        from pathlib import Path
        from tempfile import TemporaryDirectory

        generated = recipes()
        self.assertEqual(set(generated), {*COMPACT_PRINTED.values(), INNER, OUTER})
        parts = placements(compact=True)
        for p in parts:
            if p["name"] not in generated:
                self.assertTrue((MODEL.parent / p["path"]).is_file(), p["path"])
        for race in (INNER, OUTER):
            z = [p["translate"][2] for p in parts if p["name"] == race]
            self.assertEqual(len(z), 3)
            self.assertEqual(z.count(OUTPUT), 1)
        self.assertAlmostEqual(OUTPUT_FACE - OUTPUT, COMPACT.bearing_width + 1)
        self.assertEqual(COMPACT.body_count + ENCODER_EXTRA_BODIES, 100)
        with TemporaryDirectory() as tmp:
            comparison_inventory(Path(tmp))
            with (Path(tmp)/"Parts.csv").open(newline="") as f:
                rows = list(csv.reader(f))[1:]
        hardware = [int(row[-1]) for row in rows if row[1] == "COTS" and int(row[-1])]
        self.assertEqual((len(hardware), sum(hardware)), (10, 74))
        self.assertEqual(sum(int(row[-1]) for row in rows if row[1] == "Print"), 10)

    def test_encoder_preview(self):
        from tools.encoder import harness, layout, COLORS, station, ROWS, PITCH
        preview = placements(slotted=True)
        keeper, = [p for p in preview if p["name"] == P06_KEEPER]
        self.assertEqual(keeper["parent"], "Sensor - Frame")
        preview.remove(keeper)
        swaps = [(a["name"], b["name"], b["parent"])
                 for a, b in zip(placements(), preview, strict=True) if a != b]
        self.assertEqual(swaps, [
            (PRINTED["P03"], SLOTTED_P03, "Sensor - Frame"),
            ("Encoder-AS5600", "Encoder-AS5600-V371", "Sensor - Frame"),
            (PRINTED["P06"], P06_CARRIER, "Sensor - Crank"),
            ("Magnet-6x2.5", "Magnet-4x2", "Sensor - Crank"),
            ("Motor-5010-rotor", "Motor-5010-button-rotor", "Motor - Crank"),
        ])
        # Axial extents of the two opposed prototype encoder stacks, in world mm.
        bodies = [
            dict(name=name, center_of_mass=[0, sign*lo, 0],
                 bbox={"min": [0, min(sign*lo, sign*hi), 0], "max": [0, max(sign*lo, sign*hi), 0]})
            for sign in (-1, 1)
            for name, lo, hi in [("Motor PCB", 168, 169.6), ("Motor AS5600", 166.5, 168),
                                 ("Motor magnet", 163, 165)]
        ]
        commands, _ = harness(layout(), LIBRARY/(SLOTTED_P03+".sc"), bodies)
        routes = [c["params"] for c in commands if c["command"] == "route.create"]
        self.assertEqual(len(routes), 10)
        inserts = [c["params"]["name"] for c in commands if c["command"] == "component.insert_design"]
        self.assertEqual(Counter(inserts), {"Controller rail": 2, "Harness eye": 2, "MKS-V32-PLUS": 1})
        sockets = [c["params"] for c in commands if c["command"] == "solid.box"
                   and c["params"].get("body_name", "").endswith(" socket")]
        cavities = [c["params"]["targets"][0] for c in commands if c["command"] == "solid.box"
                    and c["params"].get("operation") == "cut"]
        self.assertCountEqual(cavities, [c["body_name"] for c in sockets])
        self.assertEqual(len(sockets), 10)
        self.assertTrue(all(c["length"] == c["height"] == PITCH for c in sockets))
        self.assertEqual({c["name"] for c in routes}, {f"J{i} {s}" for i in (1, 2) for s in COLORS})
        for route in routes:
            anchors = route["anchors"]
            self.assertTrue(all(a["occurrence"] == "GROUND:1" for a in anchors))
            self.assertAlmostEqual(abs(anchors[0]["point"][1]), 186.14)
            joint, signal = route["name"].split()
            end = anchors[-1]["point"]
            if signal == "DIR":
                self.assertAlmostEqual(abs(end[1]), 199.14)
                continue
            xyz = station(int(joint[-1]), ROWS[signal])
            for v, local, origin in zip(end, xyz, (-160, 0, 150), strict=True):
                self.assertAlmostEqual(v, origin+local)
            self.assertTrue(all(a["radius"] == 10 for a in anchors[1:-1]))
        self.assertIn(LIBRARY/(SLOTTED_P03+".sc"), sources(slotted=True))
        self.assertNotIn(LIBRARY/(PRINTED["P03"]+".sc"), sources(slotted=True))

    def test_encoder_guards(self):
        from tools.encoder import check_fit, check_cli, wire_table, verify_interference
        params = dict(headerPitch=13.2, slotAcross=4.2, slotAlong=11.4, mountDia=2.55, mountPitch=17)
        self.assertEqual(check_fit(params), 13.2)
        for key, value in [("headerPitch", 21), ("slotAlong", 12.3), ("slotAlong", 10),
                           ("slotAcross", 3), ("mountDia", 3.2), ("mountPitch", 16)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_fit({**params, key: value})
        ids = [dict(id=k) for k in ("route.create", "route.body", "route.check", "inspect.interference")]
        check_cli("solidcraft-cli 0.75.0", ids)
        for version, commands in [("0.75.0", ids[:-1]), ("0.66.0", ids)]:
            with self.assertRaises(SystemExit):
                check_cli(version, commands)
        with self.assertRaises(ValueError):
            verify_interference([{}]*41, 138)
        sample = dict(rounded=dict(samples=[dict(result="fits")], length=dict(max_mm=449.53, swing_mm=0)))
        row, = wire_table(["J1 GND"], [sample], 1)
        self.assertEqual(row[3:], [30, 28, 478, 22.47])
        with self.assertRaises(ValueError):
            wire_table(["J1 GND"], [sample], 14)

    def test_encoder_argument_guards(self):
        from tools.arc import ROOT
        import subprocess
        import sys
        for args in [[], ["--review"], ["--model", "cad/J65.sc"]]:
            proc = subprocess.run([sys.executable, ROOT/"check.py", "--encoder", *args],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("--encoder requires --review --model", proc.stderr)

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
        for name, diameter in [(PRINTED["P03"], "2.55 mm"), (SLOTTED_P03, "2.55 mm"), ("Encoder-AS5600", "3.2 mm")]:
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
