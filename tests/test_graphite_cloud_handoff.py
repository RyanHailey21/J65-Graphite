"""Patch policy fixtures; no model, network, real CAD or GitHub credentials."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

from tools.graphite_cloud_handoff import allowed_path, validate_patch


class PatchPolicyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "repo"
        self.root.mkdir()
        self.patch = Path(temp.name) / "candidate.patch"
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.write("docs/topic.md", "before\n")
        self.write("check.py", "# trusted check\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args])

    def write(self, path, value):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(value, encoding="utf-8")

    def snapshot(self):
        self.git("add", "-N", ".")
        self.patch.write_bytes(self.git("diff", "--binary", "--full-index", "HEAD"))

    def test_safe_text_and_index_unchanged(self):
        self.write("docs/topic.md", "after\n")
        self.write("tools/discovery.py", "# new helper\n")
        self.snapshot()
        status = self.git("status", "--porcelain=v1", "-z")
        self.assertEqual(validate_patch(self.root, self.patch, 2),
                         ["docs/topic.md", "tools/discovery.py"])
        self.assertEqual(status, self.git("status", "--porcelain=v1", "-z"))

    def test_protected_check_rejected(self):
        self.write("check.py", "# weakened\n")
        self.snapshot()
        with self.assertRaisesRegex(ValueError, "protected"):
            validate_patch(self.root, self.patch)

    def test_workflow_and_native_paths_rejected(self):
        for path in (".github/workflows/ci.yml", "cad/J65.sc", "cad/drive.py",
                     "Controller/src/main.cpp", "tools/neon_sidecar.py", "tools/arm_spares.py",
                     "tools/build_storage.py",
                     ".agents/environment.json", "tools/graphite_cloud_handoff.py",
                     ".agents/skills/astra-harness-audit/SKILL.md",
                     "docs/.env", "docs/../README.md", "docs/bad\nname.md"):
            self.assertFalse(allowed_path(path), path)

    def test_binary_rejected(self):
        (self.root / "docs" / "binary.json").write_bytes(b"\x00\x01\x02")
        self.snapshot()
        with self.assertRaisesRegex(ValueError, "Binary"):
            validate_patch(self.root, self.patch)

    @unittest.skipIf(os.name == "nt", "symlink fixture needs Unix permissions")
    def test_symlink_rejected(self):
        (self.root / "docs" / "link.md").symlink_to("topic.md")
        self.snapshot()
        with self.assertRaisesRegex(ValueError, "Non-regular"):
            validate_patch(self.root, self.patch)

    def test_file_count_mismatch_fails_closed(self):
        self.write("docs/topic.md", "after\n")
        self.snapshot()
        with self.assertRaisesRegex(ValueError, "file counts"):
            validate_patch(self.root, self.patch, 2)


if __name__ == "__main__":
    unittest.main()
