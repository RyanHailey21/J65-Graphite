"""Strict host tests for the controller. No serial or motor access."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class ControllerTests(unittest.TestCase):
    def test_host(self):
        if not shutil.which("g++"):
            if os.environ.get("CI"):
                self.fail("CI requires g++ for the controller regression")
            self.skipTest("Install g++ for the controller regression")
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / ("homing.exe" if os.name == "nt" else "homing")
            for test in ("homing.cpp", "position.cpp"):
                subprocess.run(["g++", "-std=c++11", "-Wall", "-Wextra", "-Werror",
                                Path(__file__).with_name(test), "-o", exe], check=True)
                history = Path(tmp) / "results"
                history.mkdir(exist_ok=True)
                subprocess.run([exe, history], check=True)
