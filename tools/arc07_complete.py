"""Compatibility entry point for the original ARC-07 packaging workflow."""
import sys
from pathlib import Path

from tools.prusa_release import OPTIONS, PRINTERS, build_sets, load_plan


def build(src, dest):
    build_sets(load_plan("ARC-07"), src, dest, list(PRINTERS), OPTIONS)


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
