"""Exercise patch isolation without launching a real model or touching J65."""
from argparse import Namespace
import json
import os
from pathlib import Path
import unittest
from tests.git_fixture import AuditFixture
from unittest.mock import patch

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

    def simulate(self, response, *, model=neon_audit.MODEL, code=0, cwd=None):
        def run(command, **kwargs):
            self.assertIn("--sandbox", command)
            self.assertNotIn("--dangerously-skip-permissions", command)
            self.assertIn("stream-json", command)
            events = [
                {"event": "init", "init": dict(agent=neon_audit.AGENT, model=model,
                                                cwd=cwd or self.repo.as_posix(),
                                                permission_mode="request-review")},
                {"event": "step_update", "step_update": dict(step_type="tool", state="DONE",
                                                             tool_name="read_file", tool_info="private")},
                {"event": "result", "result": dict(status="ERROR" if code else "SUCCESS",
                                                   error="timeout" if code else "", response=response)},
            ]
            for event in events:
                kwargs["stdout"].write((json.dumps(event) + "\n").encode())
            return Namespace(returncode=code)

        with patch.object(neon_audit.subprocess, "run", side_effect=run):
            return neon_audit.invoke_agent("fake", self.repo, "review", 1, self.repo)

    def test_cli_result_and_runtime(self):
        result = self.simulate("review")
        self.assertEqual(result["runtime"]["tools"], {"read_file": 1})
        self.assertNotIn("private", (self.repo / "agy.json").read_text())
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
