import unittest
from tools.revision import compare_recipe, print_events, validate_row
from cad.drive import REVISION


class Traceability(unittest.TestCase):
    def setUp(self):
        self.identity = "b" * 64
        self.row = dict(revision=REVISION, design_sha256=self.identity,
                        build=REVISION + "-01", date="2026-12-13", test="print",
                        result="pass", observation="fixture", evidence="a" * 64)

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
