"""Build a Git template once per class. Each test owns a full independent copy."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class GitFixture(unittest.TestCase):
    files = {}
    remote = False

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.template = Path(tmp.name)

        def git(*args):
            subprocess.run(["git", *args], cwd=cls.template, check=True)

        git("init", "-q", "-b", "main")
        with (cls.template / ".git/config").open("a", encoding="utf-8") as config:
            config.write("[user]\n\tname = Fixture\n\temail = test@users.noreply.github.com\n"
                         "[core]\n\tautocrlf = input\n[commit]\n\tgpgsign = false\n")
        for name, content in cls.files.items():
            path = cls.template / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
        if cls.files:
            git("add", ".")
            git("commit", "-qm", "Base")
        if cls.remote:
            git("init", "-q", "--bare", "remote.git")
            git("remote", "add", "origin", "remote.git")
            git("update-ref", "refs/remotes/origin/main", "HEAD")

    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "repo"
        shutil.copytree(self.template, self.root)


CONVERSATION = "a8bba3d3-35c0-4228-be99-5d45c6d90391"


class AuditFixture(GitFixture):
    files = {".gitignore": "/build/\n", "code.py": "OLD = 1\n",
             ".agents/agents/astra-harness-auditor.md": "fixture\n"}
