"""Fixture tests: real Git worktrees, mocked Neon and Astra processes."""
from pathlib import Path
import json
import os
import unittest
from tests.git_fixture import AuditFixture, CONVERSATION
from unittest.mock import patch

from tools import neon_audit, neon_sidecar


class SidecarTests(AuditFixture):
    def setUp(self):
        original_env = patch.object(os, "environ", os.environ.copy())
        original_env.start()
        self.addCleanup(original_env.stop)
        os.environ.pop("J65_NEON_AUDIT", None)
        super().setUp()
        self.repo = self.root

    def git(self, *args):
        return neon_audit.git(self.repo, *args)

    def no_changes(self, _, worktree, prompt, minutes, archive, **kwargs):
        brief = (worktree / "build/neon-context.md").read_text(encoding="utf-8")
        receipt = brief.splitlines()[0].removeprefix("Completion line: ")
        return {"status": "SUCCESS", "conversation_id": CONVERSATION, "response": "fixture review\n" + receipt}

    def neon(self, agy, worktree, prompt, minutes, archive, **kwargs):
        (worktree / "code.py").write_text("NEON = 2\n", encoding="utf-8", newline="\n")
        return self.no_changes(agy, worktree, prompt, minutes, archive)

    def test_automatic_handoff_is_isolated(self):
        def astra(_, worktree, archive, output):
            self.assertEqual((worktree / "code.py").read_text(), "OLD = 1\n")
            neon_audit.git(worktree, "apply", "--check", archive / "candidate.patch")
            neon_audit.git(worktree, "apply", archive / "candidate.patch")
            (worktree / "code.py").write_text("ACCEPTED = 3\n", encoding="utf-8", newline="\n")
            (worktree / "new.py").write_text("NEW = 4\n", encoding="utf-8", newline="\n")
            (output / "astra-review.md").write_text("fixture verification", encoding="utf-8", newline="\n")

        with patch.object(neon_audit, "invoke_agent", side_effect=self.neon), \
                patch.object(neon_sidecar, "invoke_astra", side_effect=astra) as review:
            output = neon_sidecar.run(self.repo, "HEAD", "fake-agy", "fake-codex")
        review.assert_called_once()
        self.assertEqual((self.repo / "code.py").read_text(), "OLD = 1\n")
        self.assertFalse((self.repo / "new.py").exists())
        self.assertFalse(self.git("status", "--porcelain=v1", "-z"))
        state = json.loads((output / "handoff.json").read_text())
        self.assertEqual(state["status"], "ASTRA_FINISHED_RETAINED")
        integrated = (output / "integrated.patch").read_text()
        self.assertIn("+ACCEPTED = 3", integrated)
        self.assertIn("+NEW = 4", integrated)
        self.assertNotIn("+NEON = 2", integrated)
        self.git("apply", "--check", output / "integrated.patch")

    def test_no_patch_skips_astra(self):
        with patch.object(neon_audit, "invoke_agent", side_effect=self.no_changes), \
                patch.object(neon_sidecar, "invoke_astra") as review:
            output = neon_sidecar.run(self.repo, "HEAD", "fake-agy", "fake-codex")
        review.assert_not_called()
        self.assertEqual(json.loads((output / "handoff.json").read_text())["status"],
                         "NO_CANDIDATE_CHANGES")

    def test_integration_does_not_request_a_second_reviewer(self):
        output = self.repo / "audit"
        output.mkdir()
        (output / "astra-review.md").write_text("verified")
        with patch.object(neon_sidecar.subprocess, "run") as run:
            run.return_value.returncode = 0
            neon_sidecar.invoke_astra("fake", self.repo, output, output)
        prompt = run.call_args.kwargs["input"].decode()
        self.assertIn("Do not launch additional reviewers", prompt)
        self.assertNotRegex(prompt, r"\bSol\b|sol_reviewer")

    def test_failed_astra_never_exports_patch(self):
        with patch.object(neon_audit, "invoke_agent", side_effect=self.neon), \
                patch.object(neon_sidecar, "invoke_astra", side_effect=RuntimeError("failed")), \
                self.assertRaisesRegex(RuntimeError, "failed"):
            neon_sidecar.run(self.repo, "HEAD", "fake-agy", "fake-codex")
        [output] = (self.repo / "build" / "neon-scheduled").iterdir()
        self.assertFalse((output / "integrated.patch").exists())
        self.assertEqual(json.loads((output / "handoff.json").read_text())["status"], "ERROR")

    def test_lock_prevents_overlapping_run(self):
        lock = self.repo / "build" / "neon-scheduled" / "running.lock"
        lock.mkdir(parents=True)
        with self.assertRaisesRegex(RuntimeError, "already active"):
            neon_sidecar.run(self.repo, "HEAD", "fake-agy", "fake-codex")
        self.assertTrue(lock.is_dir())

    def test_recursive_handoff_is_blocked(self):
        with patch.object(os, "environ", {"J65_NEON_AUDIT": "1"}), \
                self.assertRaisesRegex(RuntimeError, "Recursive audit prohibited"):
            neon_sidecar.run(self.repo, "HEAD", "fake-agy", "fake-codex")

    def test_sidecar_config_uses_absolute_executables(self):
        config = neon_sidecar.sidecar_config(Path("C:/repo/tools/neon_sidecar.py"),
                                             Path("C:/Program Files/Python/python.exe"),
                                             "HEAD", "0 9 * * *")
        self.assertEqual(config["builtin"], "schedule")
        self.assertEqual(config["args"][-2:], ["--ref", "HEAD"])
        self.assertIn("Program Files", config["args"][1])


if __name__ == "__main__":
    unittest.main()
