import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.print_status import record, save_status, update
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


class PrintPublication(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q", "-b", "main")
        self.git("init", "-q", "--bare", "remote.git")
        self.git("remote", "add", "origin", "remote.git")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@users.noreply.github.com")
        self.path = self.root / "Print/STATUS.md"
        self.path.parent.mkdir()
        self.path.write_text("initial")
        self.git("add", "Print")
        self.git("commit", "-qm", "Initial")
        self.git("push", "-q", "origin", "main")

    def test_only_log_is_pushed(self):
        (self.root / "other").write_text("private")
        self.git("add", "other")
        save_status(self.path, "new")
        self.assertEqual(self.git("show", "origin/main:Print/STATUS.md"), "new")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "other")
        self.assertEqual(
            self.git("ls-tree", "-r", "--name-only", "origin/main"), "Print/STATUS.md"
        )

    def test_pending_changes_stay_local(self):
        save_status(self.path, "private", local=True)
        with self.assertRaisesRegex(SystemExit, "existing edits"):
            save_status(self.path, "private plus event")
        self.assertEqual(self.path.read_text(), "private plus event")
        self.assertEqual(self.git("show", "origin/main:Print/STATUS.md"), "initial")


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
