"""Exercise retention on disposable checkouts without SolidCraft or printers."""

import io
import os
import stat
import subprocess
import sys
import unittest
from tests.git_fixture import GitFixture
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

from tools import build_storage as storage


class StorageTests(GitFixture):
    def test_planetary_stage_guard(self):
        stage = self.root / "build/arc-07/planetary/hardware-0001"
        stage.mkdir(parents=True)
        model = stage / "model.sc"
        model.write_bytes(b"verified")
        (stage / storage.MARK).write_text(storage.snapshot(stage)[0], encoding="ascii")
        model.write_bytes(b"edited")
        self.assertEqual(storage.prune_stage(self.root, stage, apply=True), 0)
        model.write_bytes(b"verified")
        lock = stage / ".~model.sc.lock"
        lock.touch()
        self.assertEqual(
            storage.snapshot(stage, live_model=model)[0], (stage / storage.MARK).read_text()
        )
        with self.assertRaises(ValueError):
            storage.prune_stage(self.root, stage, apply=True)
        lock.unlink()
        with self.assertRaises(ValueError):
            storage.check_stage(self.root, stage.parent / "wired")
        self.assertGreater(storage.prune_stage(self.root, stage, apply=True), 0)
        self.assertFalse(stage.exists())

    def setUp(self):
        super().setUp()
        self.rev = self.root / "build/rev-M"
        output = redirect_stdout(io.StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)

    def test_controller_scratch_and_log(self):
        build = self.root / "build"
        for folder in (build / "pio-active", self.root / "Controller/.pio", self.root / "shared"):
            folder.mkdir(parents=True)
            (folder / "keep").write_text("existing")
        shared = str(self.root / "shared")
        spawn = subprocess.Popen

        def compile_fixture(cmd, *, env, **kwargs):
            self.assertEqual(cmd, ["pio", "run", "-d", str(self.root / "Controller"),
                                   "-e", "stage1", "-e", "stage2", "-e", "stage3", "-e", "stage4", "-e", "stage5", "-e", "j65"])
            work = Path(env["PLATFORMIO_WORKSPACE_DIR"])
            self.assertEqual(work.parent.parent, build)
            self.assertNotIn("PLATFORMIO_BUILD_DIR", env)
            self.assertNotIn("PLATFORMIO_LIBDEPS_DIR", env)
            work.mkdir()
            (work / "firmware.bin").write_bytes(b"firmware")
            if isolated:
                self.assertNotIn("PLATFORMIO_PACKAGES_DIR", env)
                core = Path(env["PLATFORMIO_CORE_DIR"])
                self.assertEqual(core.parent, work.parent)
                (core / "packages").mkdir(parents=True)
            else:
                self.assertEqual(env["PLATFORMIO_PACKAGES_DIR"], shared)
            script = f"import sys; print('diagnostic {code}', file=sys.stderr); sys.exit({code})"
            return spawn([sys.executable, "-c", script], env=env, **kwargs)

        overrides = dict.fromkeys(("PLATFORMIO_BUILD_DIR", "PLATFORMIO_LIBDEPS_DIR",
                                   "PLATFORMIO_PACKAGES_DIR"), shared)
        with (
            patch.object(os, "environ", {**os.environ, **overrides}),
            patch.object(storage, "platformio", return_value="pio"),
            patch.object(subprocess, "Popen", side_effect=compile_fixture),
        ):
            for isolated, code in [(False, 0), (True, 7)]:
                self.assertEqual(storage.controller_build(self.root, isolated=isolated), code)
                self.assertEqual((build / "controller.log").read_text().strip(), f"diagnostic {code}")
                self.assertEqual(sorted(p.name for p in build.iterdir()), ["controller.log", "pio-active"])
        self.assertEqual(len(list(self.root.rglob("keep"))), 3)

    @patch.object(storage, "platformio", return_value="pio")
    @patch.object(subprocess, "Popen")
    def test_controller_interrupt(self, popen, _pio):
        child = popen.return_value.__enter__.return_value
        child.stdout.__iter__.side_effect = KeyboardInterrupt
        child.communicate.side_effect = subprocess.TimeoutExpired("pio", 5)
        with self.assertRaises(KeyboardInterrupt):
            storage.controller_build(self.root, isolated=True)
        child.communicate.assert_called_once_with(timeout=5)
        child.kill.assert_called_once()
        child.wait.assert_called_once()
        self.assertEqual(list((self.root / "build").iterdir()), [])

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
        untouched = [self.stage(1), self.stage(1, "release"), self.stage(1, "cad"), self.stage(1, "fit")]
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
