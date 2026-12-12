import json
import tempfile
import unittest
from pathlib import Path

from tools.print_status import record, update
from tools.review import CASE, FEA, metrics, verify
from variants.Compact65.compare import HERE, screen


class PrintLog(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "part one.gcode"
        self.path.write_text("; total filament used [g] = 12.34")
        self.log = record(
            "<!-- end print events -->\n", "sent", self.path, "Steve", "T1"
        )

    def test_repeat_after_snapshot(self):
        log, matches = update(self.log, "steve Printing - - 37% part one.gcode", "T2")
        self.assertEqual(matches, {"steve"})
        self.assertIn("12.34 g | Printing 37% at T2", log)
        self.assertEqual(log, record(log, "sent", self.path, "Steve", "T3"))

    def test_only_latest_transfer(self):
        second = self.path.with_name("second.gcode")
        second.write_text("G28")
        log = record(self.log, "sliced", second, "Steve", "T2")
        output = "Steve Operational - - - part one.gcode"
        self.assertIn("Idle, verify outcome", update(log, output, "T3")[0])
        log = record(log, "sent", second, "Steve", "T4")
        self.assertEqual(update(log, output, "T5"), (log, set()))

    def test_preserve_manual_result(self):
        row = "| Kate | P01 <!-- job: case.gcode --> | 15h | 168 g | Finished (operator report) | T1 |\n"
        self.assertEqual(
            update(row, "kate Printing - - 12% case.gcode", "T2"), (row, set())
        )


class Evidence(unittest.TestCase):
    def test_screen(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "screen.csv"
            screen(path)
            self.assertEqual(
                path.read_text(), (HERE / "reports/Screen.csv").read_text()
            )

    def test_review_inputs(self):
        result = json.loads(
            (FEA / "results/fieldcraft.json").read_text(encoding="utf-8")
        )
        verify(CASE, result["input_sha256"])
        self.assertIn("peakStress", metrics(result))
        with self.assertRaises(ValueError):
            verify(CASE, "incorrect")
