"""Patch policy fixtures; no model, network, real CAD or GitHub credentials."""
from pathlib import Path
import json
import os
import re
import subprocess
import unittest
from tests.git_fixture import GitFixture

from tools.graphite_cloud_handoff import allowed_path, validate_patch


class PatchPolicyTests(GitFixture):
    files = {"docs/topic.md": "before\n", "check.py": "# trusted check\n"}

    def test_cloud_handoff_does_not_require_a_second_reviewer(self):
        github = Path(__file__).resolve().parents[1] / ".github"
        schema = json.loads((github / "codex/prompts/neon-integration.schema.json").read_bytes())
        self.assertEqual(set(schema["required"]), {"decision", "summary", "limitations"})
        self.assertEqual(set(schema["properties"]), set(schema["required"]))
        self.assertFalse(schema["additionalProperties"])
        workflow = (github / "workflows/astra-neon-handoff.yml").read_text(encoding="utf-8")
        self.assertNotIn("sol_review", workflow)
        self.assertIn('d["decision"]=="accept"', workflow)

    def setUp(self):
        super().setUp()
        self.patch = self.root.parent / "candidate.patch"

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
        self.write("tests/test_discovery.py", "# new helper\n")
        self.snapshot()
        status = self.git("status", "--porcelain=v1", "-z")
        self.assertEqual(validate_patch(self.root, self.patch, 2),
                         ["docs/topic.md", "tests/test_discovery.py"])
        self.assertEqual(status, self.git("status", "--porcelain=v1", "-z"))

    def test_protected_check_rejected(self):
        self.write("check.py", "# weakened\n")
        self.snapshot()
        with self.assertRaisesRegex(ValueError, "protected"):
            validate_patch(self.root, self.patch)

    def test_workflow_and_native_paths_rejected(self):
        for path in (".github/workflows/ci.yml", "cad/J65.sc", "cad/drive.py",
                     "Controller/src/main.cpp", "tools/neon_sidecar.py", "tools/arm_spares.py",
                     "tools/build_storage.py", "tools/motion.py", "tools/prusa_release.py",
                     "tools/arm_slices.py", "tools/forearm.py", "tools/build_guide.py",
                     "tools/check_seats.py", "tools/new.py", "docs/assembly/arm.yaml",
                     ".agents/environment.json", "tools/graphite_cloud_handoff.py",
                     ".agents/skills/astra-harness-audit/SKILL.md",
                     "docs/.env", "docs/../README.md", "docs/bad\nname.md"):
            self.assertFalse(allowed_path(path), path)

    def test_handoff_tracks_stable_channels(self):
        workflow = Path(__file__).resolve().parents[1] / ".github/workflows/astra-neon-handoff.yml"
        text = workflow.read_text(encoding="utf-8")
        actions = re.findall(r"uses: (\S+)", text)
        self.assertTrue(actions)
        for action in actions:
            self.assertRegex(action, r"@v\d+$")
        self.assertNotIn("codex-version:", text)
        self.assertIn("image=python:3\n", text)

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
