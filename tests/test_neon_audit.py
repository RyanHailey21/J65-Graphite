"""Exercise patch isolation without launching a real model or touching J65."""
from argparse import Namespace
import io
import json
import subprocess
import os
from pathlib import Path
import unittest
from tests.git_fixture import AuditFixture
from unittest.mock import MagicMock, patch

from tools import neon_audit


class NeonAuditTests(AuditFixture):
    def setUp(self):
        # These fixtures simulate a separate agent process. An actual nested
        # audit must still be blocked, including when the suite runs in AGY.
        original_env = patch.object(os, "environ", os.environ.copy())
        original_env.start()
        self.addCleanup(original_env.stop)
        os.environ.pop("J65_NEON_AUDIT", None)
        super().setUp()
        self.repo = self.root
        self.args = Namespace(mode="change", focus="Test", minutes=1,
                              include_untracked=[], context_file=None)

    def git(self, *args):
        return neon_audit.git(self.repo, *args)

    def test_status_write_retries_a_transient_sharing_conflict(self):
        record = self.repo / "audit.json"
        record.write_text('{"status": "RUNNING"}', encoding="utf-8")
        replace = Path.replace
        attempts = 0

        def retry(pending, target):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                self.assertEqual(json.loads(target.read_bytes())["status"], "RUNNING")
                raise PermissionError("status reader has the file open")
            return replace(pending, target)

        with patch.object(Path, "replace", retry), patch.object(neon_audit.time, "sleep"):
            neon_audit.save_json(record, {"status": "SUCCESS"})
        self.assertEqual(attempts, 2)
        self.assertEqual(json.loads(record.read_bytes())["status"], "SUCCESS")
        self.assertFalse(record.with_suffix(".tmp").exists())

    def simulate(self, response, *, model=neon_audit.MODEL, code=0, cwd=None, minutes=0):
        def run(command, **kwargs):
            self.assertIn("--sandbox", command)
            self.assertNotIn("--dangerously-skip-permissions", command)
            self.assertIn("stream-json", command)
            self.assertEqual(command[command.index("--print-timeout") + 1],
                             f"{minutes}m" if minutes else "0")
            events = [
                {"event": "init", "init": dict(agent=neon_audit.AGENT, model=model,
                                                cwd=cwd or self.repo.as_posix(),
                                                permission_mode="request-review")},
                {"event": "step_update", "step_update": dict(step_type="tool", state="DONE",
                                                             tool_name="read_file", tool_info="private")},
                {"event": "result", "result": dict(status="ERROR" if code else "SUCCESS",
                                                   error="timeout" if code else "", response=response)},
            ]
            proc = MagicMock(returncode=code)
            proc.__enter__.return_value = proc
            proc.stdout = io.BytesIO(b"".join((json.dumps(e) + "\n").encode() for e in events))
            return proc

        with patch.object(neon_audit.subprocess, "Popen", side_effect=run):
            return neon_audit.invoke_agent("fake", self.repo, "review", minutes, self.repo)

    def test_cli_result_and_runtime(self):
        result = self.simulate("review")
        self.assertEqual(result["runtime"]["tools"], {"read_file": 1})
        self.assertNotIn("private", (self.repo / "agy.json").read_text())
        self.assertNotIn("private", (self.repo / "progress.json").read_text())
        self.simulate("review", minutes=35)
        with self.assertRaisesRegex(RuntimeError, "nonempty review"):
            self.simulate("  ")
        with self.assertRaisesRegex(RuntimeError, "Unverified"):
            self.simulate("review", model="wrong")
        with self.assertRaisesRegex(RuntimeError, "detached working directory"):
            self.simulate("review", cwd=self.repo.parent.as_posix())
        with self.assertRaisesRegex(RuntimeError, "timeout"):
            self.simulate("", code=3)

    def receipt(self, worktree, prompt):
        brief = worktree / "build/neon-context.md"
        self.assertIn(brief.as_posix(), prompt)
        text = brief.read_text(encoding="utf-8")
        self.assertIn(self.args.focus, text)
        self.assertIn("Git HEAD: ", text)
        self.assertIn("Tracked files: ", text)
        self.assertNotIn("omitted.py", text)
        self.assertIn("Do not run Git", prompt)
        receipt = text.splitlines()[0].removeprefix("Completion line: ")
        self.assertNotIn(receipt, prompt)
        return "fixture review\n" + receipt

    def test_background_snapshot_and_status(self):
        # Capture only the detached launch. Snapshot and export use real Git.
        original = subprocess.Popen
        received = []
        def launch(command, **kwargs):
            if command[-1] != "--worker":
                return original(command, **kwargs)
            worker = MagicMock()
            worker.stdin.write.side_effect = lambda payload: received.append(json.loads(payload))
            return worker

        self.args.minutes = 0
        with patch.object(neon_audit.subprocess, "Popen", side_effect=launch):
            archive = neon_audit.run_audit(self.repo, self.args, "fake", background=True)
        self.assertEqual(len(received), 1)
        self.assertNotIn("minute limit", received[0][2])
        (self.repo / "code.py").write_text("later edit\n")
        self.assertFalse((archive / "candidate.patch").exists())
        with patch("sys.stdout", new_callable=io.StringIO) as output:
            self.assertEqual(neon_audit.status(self.repo, "latest"), 0)
            self.assertIn("RUNNING", output.getvalue())
        def complete(_, worktree, prompt, minutes, target):
            self.assertEqual((worktree / "code.py").read_text(), "OLD = 1\n")
            return {"response": self.receipt(worktree, prompt)}
        with patch.object(neon_audit, "invoke_agent", side_effect=complete):
            neon_audit.finish_audit(archive, *received[0])
        with patch("sys.stdout", new_callable=io.StringIO) as output:
            self.assertEqual(neon_audit.status(self.repo, archive.name), 0)
            self.assertIn("SUCCESS", output.getvalue())
        self.assertEqual((self.repo / "code.py").read_text(), "later edit\n")
        with self.assertRaises(ValueError):
            neon_audit.status(self.repo, "../outside")

    def test_stall_does_not_export_a_patch(self):
        proc = MagicMock()
        proc.__enter__.return_value = proc
        proc.stdout = io.BytesIO()
        proc.wait.side_effect = subprocess.TimeoutExpired("agy", 15)
        proc.poll.return_value = None
        with patch.object(neon_audit.subprocess, "Popen", return_value=proc), \
                patch.object(neon_audit, "STALL_SECONDS", 0), \
                self.assertRaisesRegex(RuntimeError, "No AGY stream events"):
            neon_audit.invoke_agent("fake", self.repo, "review", 0, self.repo)
        proc.kill.assert_called_once()

    def test_reject_read_only_edits_and_bad_whitespace(self):
        for readonly, content, reason in [(True, "new\n", "Read-only"),
                                          (False, "new  \n", "whitespace or conflict")]:
            self.args.read_only = readonly

            def fake_agent(_, worktree, prompt, minutes, archive):
                self.assertEqual("Read-only review" in prompt, readonly)
                self.assertEqual("Implement only" in prompt, not readonly)
                (worktree / "new.py").write_bytes(content.encode())
                return {"response": self.receipt(worktree, prompt)}

            with patch.object(neon_audit, "invoke_agent", side_effect=fake_agent), \
                    self.assertRaisesRegex(RuntimeError, reason):
                neon_audit.run_audit(self.repo, self.args, "fake")
            self.assertFalse(list((self.repo / "build").rglob("candidate.patch")))

    def test_soft_denial_cannot_export_a_patch(self):
        refused = {"status": "SUCCESS", "response": "Error: read_file denied"}
        with patch.object(neon_audit, "invoke_agent", return_value=refused), \
                self.assertRaisesRegex(RuntimeError, "workspace receipt"):
            neon_audit.run_audit(self.repo, self.args, "fake")
        archive = next((self.repo / "build/neon-audits").iterdir())
        self.assertFalse((archive / "candidate.patch").exists())
        self.assertEqual((archive / "review.md").read_text(), refused["response"])

    def test_only_neon_delta_is_exported(self):
        (self.repo / "code.py").write_text("PARENT = 2\n", encoding="utf-8")
        self.git("add", "code.py")
        (self.repo / "code.py").write_text("PARENT = 3\n", encoding="utf-8")
        (self.repo / "included.py").write_text("PARENT_NEW = 4\n", encoding="utf-8")
        (self.repo / "omitted.py").write_text("not sent\n", encoding="utf-8")
        self.args.include_untracked = ["included.py"]
        before = self.git("status", "--porcelain=v1", "-z")

        def fake_agent(_, worktree, prompt, minutes, archive):
            self.assertEqual((worktree / "code.py").read_text(), "PARENT = 3\n")
            self.assertEqual((worktree / "included.py").read_text(), "PARENT_NEW = 4\n")
            self.assertFalse((worktree / "omitted.py").exists())
            (worktree / "code.py").write_text("PARENT = 3\nNEON = 5\n", encoding="utf-8")
            (worktree / "new.py").write_text("NEON_NEW = 6\n", encoding="utf-8")
            return {"status": "SUCCESS", "response": self.receipt(worktree, prompt), "conversation_id": "test"}

        with patch.object(neon_audit, "invoke_agent", side_effect=fake_agent):
            archive = neon_audit.run_audit(self.repo, self.args, "fake")
        self.assertEqual(self.git("status", "--porcelain=v1", "-z"), before)
        self.assertEqual((self.repo / "code.py").read_text(), "PARENT = 3\n")
        self.assertFalse((self.repo / "new.py").exists())
        result = json.loads((archive / "audit.json").read_text())
        self.assertEqual(result["status"], "SUCCESS")
        self.assertEqual(result["changed_files"], ["code.py", "new.py"])
        self.assertEqual(result["omitted_untracked_count"], 1)
        delta = (archive / "candidate.patch").read_text()
        self.assertIn("+NEON = 5", delta)
        self.assertNotIn("OLD = 1", delta)
        self.assertNotIn("included.py", delta)
        self.git("apply", "--check", archive / "candidate.patch")
        self.git("apply", archive / "candidate.patch")
        self.assertEqual((self.repo / "code.py").read_text(), "PARENT = 3\nNEON = 5\n")
        self.assertTrue((self.repo / "new.py").is_file())

    def test_staged_neon_edit_blocks_candidate_patch(self):
        def fake_agent(_, worktree, prompt, minutes, archive):
            (worktree / "code.py").write_text("unexpected\n", encoding="utf-8")
            neon_audit.git(worktree, "add", "code.py")
            return {"status": "SUCCESS", "response": self.receipt(worktree, prompt)}

        with patch.object(neon_audit, "invoke_agent", side_effect=fake_agent), \
                self.assertRaisesRegex(RuntimeError, "snapshot index"):
            neon_audit.run_audit(self.repo, self.args, "fake")
        self.assertEqual((self.repo / "code.py").read_text(), "OLD = 1\n")
        archive = next((self.repo / "build" / "neon-audits").iterdir())
        self.assertFalse((archive / "candidate.patch").exists())
        self.assertEqual(json.loads((archive / "audit.json").read_text())["status"], "ERROR")

    def test_failed_agent_does_not_export(self):
        with patch.object(neon_audit, "invoke_agent", side_effect=RuntimeError("failed")), \
                self.assertRaisesRegex(RuntimeError, "failed"):
            neon_audit.run_audit(self.repo, self.args, "fake")
        archive = next((self.repo / "build" / "neon-audits").iterdir())
        self.assertFalse((archive / "candidate.patch").exists())

    def test_recursion_guard_blocks_real_nested_invocation(self):
        with patch.object(os, "environ", {"J65_NEON_AUDIT": "1"}), \
                self.assertRaisesRegex(RuntimeError, "Do not invoke an audit"):
            neon_audit.run_audit(self.repo, self.args, "fake")


if __name__ == "__main__":
    unittest.main()
