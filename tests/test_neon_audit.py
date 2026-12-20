"""Exercise patch isolation without launching a real model or touching J65."""
from argparse import Namespace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import neon_audit


class NeonAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name) / "repo"
        self.repo.mkdir()
        self.git("init", "--quiet")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Test fixture")
        self.git("config", "core.autocrlf", "false")
        (self.repo / ".gitignore").write_text("/build/\n", encoding="utf-8")
        (self.repo / "code.py").write_text("OLD = 1\n", encoding="utf-8")
        profile = self.repo / ".agents" / "agents" / f"{neon_audit.AGENT}.md"
        profile.parent.mkdir(parents=True)
        profile.write_text("fixture\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Base")
        self.args = Namespace(mode="change", focus="Test", minutes=1,
                              include_untracked=[], context_file=None)

    def git(self, *args):
        return neon_audit.git(self.repo, *args)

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
            return {"status": "SUCCESS", "response": "fixture review", "conversation_id": "test"}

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
            return {"status": "SUCCESS", "response": "fixture review"}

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


if __name__ == "__main__":
    unittest.main()
