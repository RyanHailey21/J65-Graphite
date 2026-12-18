import unittest
from tools.revision import compare_recipe, print_events, validate_row, pack_cost, joint_metrics
from cad.drive import REVISION


class Traceability(unittest.TestCase):
    def test_joint_metrics(self):
        m = joint_metrics()
        self.assertEqual((m["cots_types"], m["cots_units"], m["printed_units"]), (13, 113, 22))
        self.assertEqual(m["fit_petg_g"], 156.60)

    def test_whole_packs(self):
        quote = dict(offer="kit", units_in_pack="4", pack_usd="3.50",
                     quoted_on="2026-12-15", source="fixture")
        parts = {"a": 5, "b": 3}
        rows = [dict(quote, file=k) for k in parts]
        self.assertIsNone(pack_cost(parts, rows[:1])["quoted_hardware_usd"])
        self.assertEqual(pack_cost(parts, rows)["quoted_hardware_usd"], "7.00")
        with self.assertRaises(ValueError):
            pack_cost(parts, rows + rows)

    def setUp(self):
        self.identity = "b" * 64
        self.row = dict(revision=REVISION, design_sha256=self.identity,
                        build=REVISION + "-01", date="2026-12-13", test="print",
                        result="pass", observation="fixture", evidence="a" * 64)

    def test_spacer_quantity(self):
        from cad.drive import PARTS
        line = "| date | J65-J-P12-x12.gcode | " + "a"*64 + " | Sliced | - | - | - | - |"
        self.assertEqual(print_events(line)[0]["parts"], ["P12"]*12)
        plate = dict(sha256="a"*64, event="Sent", status="Finished", parts=list(PARTS))
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            validate_row(self.row, self.identity, [plate])
        plate["parts"].extend(["P12"]*11)
        validate_row(self.row, self.identity, [plate])

    def test_stale_record(self):
        with self.assertRaisesRegex(ValueError, "different design"):
            validate_row(self.row, "other", [])

    def test_incomplete_print(self):
        plate = dict(sha256="a" * 64, event="Sent", status="Finished", parts=["P01"])
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            validate_row(self.row, self.identity, [plate])
        plate["status"] = "Stopped"
        with self.assertRaisesRegex(ValueError, "Unconfirmed"):
            validate_row(self.row, self.identity, [plate])

    def test_unmatched_transfer(self):
        with self.assertRaisesRegex(ValueError, "matching slice"):
            print_events("| 2026 | P01.gcode | " + "a" * 64 + " | Sent | K2 | - | - | - |")

    def test_raw_file_boundary(self):
        self.row.update(test="fit", evidence="cad/J65.json")
        with self.assertRaisesRegex(ValueError, "raw evidence"):
            validate_row(self.row, self.identity, [])

    def test_unknown_part(self):
        with self.assertRaisesRegex(ValueError, "P numbers"):
            print_events("| 2026 | P05.gcode | " + "a" * 64 + " | Sliced | - | - | - | - |")

    def test_retry_is_preserved(self):
        from tools.print_status import update
        key = "a" * 64
        row = f"| 2026 | `P01.gcode` | {key} | Restarted | K2 | - | - | Finished (visual inspection) |\n"
        self.assertEqual(update(row, "K2 Operational - - 100% P01.gcode", "now"), (row, set()))

    def test_math_library_roundoff(self):
        compare_recipe({"point": [0.1 + 0.2]}, {"point": [0.3]})
        for changed in (0.30000001, "0.3", 0, False):
            with self.assertRaisesRegex(ValueError, "point"):
                compare_recipe({"point": [changed]}, {"point": [0.3]})
