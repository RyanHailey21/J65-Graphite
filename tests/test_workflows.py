import hashlib
import io
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.print_status import record, save_status, update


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

    def test_fit_receipt_and_refresh(self):
        from tools.revision import print_events
        log = record("<!-- end print events -->\n", "sliced", self.path, None, "T1", fit=True)
        receipt = dict(printer="steve", state="Printing", file=self.path.name,
                       sha256=hashlib.sha256(self.path.read_bytes()).hexdigest(),
                       bytes=self.path.stat().st_size)
        for key in receipt:
            with self.subTest(key=key), self.assertRaises(ValueError):
                record(log, "sent", self.path, "Steve", "T2", fit=True,
                       receipt={**receipt, key: "incorrect"})
        sent = record(log, "sent", self.path, "Steve", "T2", fit=True, receipt=receipt)
        self.assertIn("Printing at T2", sent)
        refreshed, matched = update(sent, "Steve Printing - - 7% part one.gcode", "T3")
        self.assertEqual(matched, {"steve"})
        self.assertIn("Printing 7% at T3", refreshed)
        self.assertEqual(print_events(refreshed), [])
        self.assertEqual(record(refreshed, "sent", self.path, "Steve", "T4",
                                fit=True, receipt=receipt), refreshed)
        self.path.write_text("different slice")
        with self.assertRaisesRegex(ValueError, "matching standalone"):
            record(log, "sent", self.path, "Steve", "T2", fit=True)

    def test_newer_production_job_beats_fit_table(self):
        log = record(self.log, "sliced", self.path, None, "T2", fit=True)
        log = record(log, "sent", self.path, "Steve", "T3", fit=True)
        part = self.path.with_name("P01.gcode")
        part.write_text("G28")
        log = record(log, "sent", part, "Steve", "T4")
        self.assertEqual(update(log, "Steve Printing - - 5% part one.gcode", "T5"), (log, set()))
        self.assertEqual(update(log, "Steve Printing - - 7% P01.gcode", "T5")[1], {"steve"})

    def test_start_hook_reads_status_after_waiting_for_receipt(self):
        log = record("<!-- end print events -->\n", "sliced", self.path, None, "T1", fit=True)
        receipt = dict(printer="steve", state="Printing", file=self.path.name,
                       sha256=hashlib.sha256(self.path.read_bytes()).hexdigest(),
                       bytes=self.path.stat().st_size)

        class ReceiptStream(io.StringIO):
            def read(stream):
                # A different job was logged while OctoPrint checked the start.
                read_status.return_value += "\nOperator checked Saed.\n"
                return super().read()

        argv = ["print_status.py", "--local", "sent", str(self.path),
                "--printer", "Steve", "--fit", "--from-ender"]
        with (patch.object(sys, "argv", argv),
              patch.object(sys, "stdin", ReceiptStream(json.dumps(receipt))),
              patch.object(Path, "read_text", return_value=log) as read_status,
              patch.object(Path, "write_text") as write_status,
              patch("tools.revision.verify_revision")):
            runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/print_status.py"),
                           run_name="__main__")
        self.assertIn("Operator checked Saed.", write_status.call_args.args[0])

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
        # Seed the tracking ref locally. Only the transport test needs a push.
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def test_log_commit_and_exact_push_target(self):
        (self.root / "other").write_text("private")
        self.git("add", "other")
        real = subprocess.check_output
        pushes = []

        def capture(command, **kwargs):
            if command[:2] == ["git", "push"]:
                pushes.append(command)
                return ""
            return real(command, **kwargs)

        with patch("tools.print_status.subprocess.check_output", side_effect=capture):
            commit = save_status(self.path, "new")
        self.assertEqual(commit, self.git("rev-parse", "HEAD"))
        self.assertEqual(pushes, [["git", "push", "--quiet", "origin", f"{commit}:refs/heads/main"]])
        self.assertEqual(self.git("show", "HEAD:Print/STATUS.md"), "new")
        self.assertEqual(self.git("ls-tree", "-r", "--name-only", "HEAD"), "Print/STATUS.md")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "other")

    def test_only_log_is_pushed(self):
        # The Windows AppContainer can deny Git for Windows' MSYS transport.
        # Skip only that fixture setup error. Every actual save_status failure
        # and other transport failure still fails the test.
        setup = subprocess.run(
            ["git", "push", "-q", "origin", "main"], cwd=self.root,
            capture_output=True, check=False,
        )
        if (sys.platform == "win32" and setup.returncode == 128
                and b"NtCreateDirectoryObject" in setup.stderr
                and b"0xc0000022" in setup.stderr.lower()):
            self.skipTest("Windows sandbox denied MSYS local Git transport")
        setup.check_returncode()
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
