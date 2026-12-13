"""Check reusable parts and per-joint quantities without running SolidCraft."""
from hashlib import sha256
import json
import unittest
from tools.parts import INDEX, LIBRARY, catalog, instructions, inventory, recipe, signature
from cad.drive import PARTS, REVISION


class Parts(unittest.TestCase):
    def test_inventory(self):
        commands = recipe()
        items = list(catalog(commands))
        self.assertEqual(inventory(items), INDEX.read_text(encoding="utf8"))
        quantities = {item: qty for item, qty, _, _ in items}
        self.assertEqual(len(quantities), len(items))
        self.assertEqual(sum(q for n, q in quantities.items() if n.startswith("M3x")), 29)
        self.assertEqual(quantities["Bearing-6005ZZ"], 4)
        self.assertEqual(quantities["Bearing-625ZZ"], 18)
        self.assertEqual(quantities["Dowel-3x30"], 66)
        self.assertEqual(quantities["Dowel-5x25"], 6)
        for code, name in PARTS.items():
            self.assertEqual(quantities[f"J65-Rev{REVISION}-{code}-{name}"], 1)

    def test_native_library(self):
        commands = recipe()
        records = json.loads((LIBRARY / ".generated.json").read_bytes())
        for item, _, _, spec in catalog(commands):
            with self.subTest(part=item):
                path = LIBRARY / (item + ".sc")
                self.assertEqual(records[item], [
                    signature(instructions(commands, item, spec)),
                    sha256(path.read_bytes()).hexdigest(),
                ])

    def test_extraction(self):
        commands = recipe()
        for item, _, _, spec in catalog(commands):
            with self.subTest(part=item):
                steps = instructions(commands, item, spec)
                if isinstance(spec, list):
                    names = [s["params"]["body_name"] for s in steps if "body_name" in s["params"]]
                    assigned = [n for s in steps if s["command"] == "material.assign"
                                for n in s["params"]["bodies"]]
                    self.assertEqual(any(s["command"] == "parameters.import" for s in steps),
                                     item.startswith("J65-"))
                    self.assertCountEqual(names, spec)
                    self.assertCountEqual(assigned, spec)
                else:
                    self.assertEqual(steps[0]["command"], "parts.insert")

    def test_unknown_body(self):
        with self.assertRaisesRegex(ValueError, "Uncatalogued"):
            list(catalog([dict(params=dict(body_name="Unknown part"))]))
