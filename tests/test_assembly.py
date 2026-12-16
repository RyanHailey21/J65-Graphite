"""Check native parameters and joints independently of the CLI."""
import csv
import json
from pathlib import Path
import unittest
from zipfile import ZipFile

from cad.materials import definition_name
from cad.drive import ACTIVE as drive, PARTS, parameters
from cad.materials import CUSTOM, PLA_PARTS, PETG_PARTS, material

source = Path(__file__).resolve().parents[1]


class Assembly(unittest.TestCase):
    def test_interface(self):
        with ZipFile(source / "cad/J65.sc") as model:
            saved = json.loads(model.read("document.json"))
        params = {p["name"]: p["expr"] for p in parameters("P08")}
        with (source / "cad/J65.csv").open(encoding="utf8", newline="") as f:
            for row in csv.DictReader(f):
                if row["name"] == "caseDia":
                    self.assertEqual(row["expression"], f"{drive.case_diameter:g} mm")
                else:
                    self.assertEqual(params[row["name"]], row["expression"], row["name"])
        self.assertEqual(set(saved["appearances"]["bodies"]), set(saved["materials"]))
        assembly = saved["assembly"]
        joints = {j["id"]: j["name"] for j in assembly["joints"]}
        orbit = next(j for j in assembly["joints"] if j["name"] == "Orbit")
        self.assertEqual(orbit["a"]["snap"]["point"], [drive.eccentricity, 0, 0])
        commands = json.loads((source / "cad/J65.json").read_bytes())["commands"]
        links = [c["params"] for c in commands if c["command"] == "joint.motion_link"]
        self.assertCountEqual(
            [(joints[l["a"]], joints[l["b"]], l["ratio"]) for l in assembly["links"]],
            [(p["a"], p["b"], p["ratio"]) for p in links],
        )

    def test_physical_materials(self):
        with ZipFile(source / "cad/J65.sc") as model:
            saved = json.loads(model.read("document.json"))
        bodies = json.loads((source / "reports/measure.json").read_bytes())["bodies"]
        self.assertEqual(PLA_PARTS | PETG_PARTS, set(PARTS))
        self.assertFalse(PLA_PARTS & PETG_PARTS)
        self.assertEqual(saved["materials"], {definition_name(b["name"]): material(b["name"]) for b in bodies})
        self.assertEqual({m["name"]: m["density"] for m in saved["user_materials"]}, CUSTOM)
        with self.assertRaises(ValueError):
            material("P13 Unspecified")
