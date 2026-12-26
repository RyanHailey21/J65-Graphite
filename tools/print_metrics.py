"""Shared print artifact hashes and PrusaSlicer normal-mode estimates."""
import hashlib
import re


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def print_seconds(value):
    match = re.fullmatch(r"(?:(\d+)d\s*)?(?:(\d+)h\s*)?(?:(\d+)m\s*)?(?:(\d+)s)?", value.strip())
    if match:
        total = sum(int(n) * scale for n, scale in zip(match.groups("0"), (86400, 3600, 60, 1)))
        if total:
            return total
    raise ValueError(f"Invalid print duration: {value!r}")


def duration(seconds):
    return f"{seconds // 3600}h {seconds // 60 % 60:02d}m {seconds % 60:02d}s"
