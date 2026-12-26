"""Exercise retention on disposable checkouts without SolidCraft or printers."""

import io
import os
import stat
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

from tools import build_storage as storage


class StorageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.rev = self.root / "build/rev-M"
        subprocess.run(["git", "init", "--quiet", self.root], check=True)
        output = redirect_stdout(io.StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)

    def stage(self, index, kind="preview"):
        stage = self.rev / f"{kind}-{index:03}"
        (stage / "cad").mkdir(parents=True)
        (stage / "cad/J65.sc").write_bytes(b"generated")
        return stage

    def mark(self, stage):
        marker = stage / storage.MARK
        marker.write_text(storage.snapshot(stage)[0], encoding="ascii")
        os.utime(marker, (1, 1))

    def test_auto_prune_only_unchanged_older_managed_previews(self):
        untouched = [self.stage(1), self.stage(1, "release"), self.stage(1, "cad")]
        for p in untouched[1:]:
            self.mark(p)
        for i in (2, 3, 4):
            storage.completed_preview(self.root, self.stage(i))
        self.assertFalse((self.rev / "preview-002").exists())
        for p in [*untouched, self.rev / "preview-003", self.rev / "preview-004"]:
            self.assertTrue((p / "cad/J65.sc").exists())

    def test_protected_stages_and_dry_run(self):
        stages = [self.stage(i) for i in range(1, 10)]
        for p in stages:
            self.mark(p)
        (stages[0] / "cad/J65.sc").write_bytes(b"modified!")
        (stages[1] / "notes").write_text("manual")
        (stages[2] / "cad/.~J65.sc.lock").touch()
        (stages[3] / storage.MARK).write_text("../../outside")
        subprocess.run(
            ["git", "add", "-f", stages[4] / "cad/J65.sc"], cwd=self.root, check=True
        )
        (stages[5] / ".keep").touch()
        self.assertEqual(storage.prune(self.root), 9)
        self.assertTrue(all(p.exists() for p in stages))
        self.assertEqual(storage.prune(self.root, apply=True), 9)
        self.assertEqual([p for p in stages if not p.exists()], [stages[6]])
        self.assertEqual(storage.prune(self.root, apply=True), 0)

    def test_link_never_followed(self):
        outside = self.root / "private"
        outside.mkdir()
        (outside / "important").touch()
        self.rev.mkdir(parents=True)
        link = self.rev / "preview-001"
        if os.name == "nt":
            # CPython's native fixture exposes actual Windows permission errors.
            from _winapi import CreateJunction

            try:
                CreateJunction(str(outside), str(link))
            except PermissionError:
                # Windows AppContainer prohibits creating a real junction.
                # Exercise the same reparse-point guard on a disposable directory.
                link.mkdir(exist_ok=True)
                original = Path.lstat

                def attribute(path):
                    info = original(path)
                    if path != link:
                        return info
                    return SimpleNamespace(
                        st_mode=info.st_mode,
                        st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT,
                    )

                self.enterContext(patch.object(Path, "lstat", attribute))
        else:
            link.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(ValueError):
            storage.check_stage(self.root, link)
        self.assertEqual(storage.prune(self.root, apply=True), 0)
        self.assertTrue((outside / "important").exists())

    def test_build_finishing_with_protection_keeps_its_stage(self):
        stage = self.stage(1)
        (stage / "cad/.~J65.sc.lock").touch()
        storage.completed_preview(self.root, stage)
        self.assertFalse((stage / storage.MARK).exists())
        self.assertTrue((stage / "cad/J65.sc").exists())

    def test_release_archive_and_untouched_reports(self):
        p = self.stage(1, "release")
        (p / "slice").mkdir()
        raw = p / "slice/P01.gcode"
        raw.write_bytes(b"\x00data\r\n")
        log = p / "reports"
        log.mkdir()
        (log / "review.txt").write_bytes(b"ok")
        with self.assertRaises(ValueError):
            storage.pack_analysis(self.root, p, ["P02.gcode"])
        self.assertTrue(raw.exists())

        def changed(stream):
            with stream:
                return stream.name

        with (
            patch.object(storage, "digest", new=changed),
            self.assertRaises(ValueError),
        ):
            storage.pack_analysis(self.root, p, [raw.name])
        self.assertTrue(raw.exists())
        self.assertFalse((p / "analysis.zip").exists())
        self.assertEqual(
            sorted(f.name for f in p.iterdir()), ["cad", "reports", "slice"]
        )
        (p / "analysis.zip").write_bytes(b"previous")
        with self.assertRaises(FileExistsError):
            storage.pack_analysis(self.root, p, [raw.name])
        self.assertEqual((p / "analysis.zip").read_bytes(), b"previous")
        self.assertTrue(raw.exists())
        (p / "analysis.zip").unlink()
        storage.pack_analysis(self.root, p, [raw.name])
        self.assertFalse(raw.exists())
        with ZipFile(p / "analysis.zip") as z:
            self.assertEqual(z.read("slice/P01.gcode"), b"\x00data\r\n")
        self.assertEqual((log / "review.txt").read_bytes(), b"ok")
