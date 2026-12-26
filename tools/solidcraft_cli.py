"""Resolve the native CLI only for operations that need SolidCraft."""
import os
from pathlib import Path
import shutil


def solidcraft_cli():
    if cli := shutil.which("solidcraft-cli"):
        return str(Path(cli).resolve())
    if local := os.getenv("LOCALAPPDATA"):
        installed = Path(local) / "Programs/SolidCraft/solidcraft-cli.exe"
        if installed.is_file():
            return str(installed.resolve())
    raise FileNotFoundError("solidcraft-cli missing from PATH and local installation")
