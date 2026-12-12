"""Compare Smooth and Compact65 using temporary analysis slices."""

import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

if __package__:
    from .screen import screen
else:
    from screen import screen

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARTS = [f"P{i:02}" for i in range(1, 12) if i != 5]


def stage(work, name):
    """Patch only a private copy of the release inputs."""
    source = work / name
    for folder in ("cad", "tools", "variants", "tests"):
        for path in (ROOT / folder).glob("*.py"):
            target = source / folder / path.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(path, target)
    for path in ("Print/profile.ini", "tests/J65-test.json"):
        (source / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / path, source / path)
    patch = (
        HERE / "compact.patch"
        if name == "Compact65"
        else HERE.parent / "Smooth/smooth.patch"
    )
    subprocess.run(
        ["git", "apply", "--directory=" + source.relative_to(ROOT).as_posix(), patch],
        cwd=ROOT,
        check=True,
    )
    return source


def release(source):
    subprocess.run(
        [sys.executable, "variants/rebuild.py", "--release"], cwd=source, check=True
    )
    (output,) = (source / "build").glob("Graphite-*/Print")
    return output


def slice_part(path, *, slicer, lean):
    support = path.stem in {"P01", "P04", "P09"}
    profile = HERE / ("lean.ini" if lean else "prototype.ini")
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "part.gcode"
        cmd = [slicer, "--load", profile, "--export-gcode"]
        if support:
            cmd.append("--support-material")
        subprocess.run(
            [*cmd, "-o", target, path], stdout=subprocess.DEVNULL, check=True
        )
        with target.open("rb") as stream:
            stream.seek(max(0, target.stat().st_size - 60000))
            footer = stream.read().decode(errors="ignore").replace("\r", "")
    meta = dict(re.findall("^; (.*?) = (.*)$", footer, re.MULTILINE))
    expected = {
        "support_material": str(int(support)),
        "layer_height": "0.28",
        "fill_density": "10%" if lean else "15%",
        "perimeters": "2" if lean else "3",
    }
    for key, value in expected.items():
        if meta.get(key) != value:
            raise ValueError(f"{path}: expected {key}={value}, got {meta.get(key)}")
    units = {"d": 86400, "h": 3600, "m": 60, "s": 1}
    seconds = sum(
        int(n) * units[u]
        for n, u in re.findall(
            r"(\d+)([dhms])", meta["estimated printing time (normal mode)"]
        )
    )
    if not seconds:
        raise ValueError(f"No duration for {path}")
    return float(meta["filament used [g]"]), seconds


def duration(seconds):
    return f"{seconds // 3600}:{seconds // 60 % 60:02}:{seconds % 60:02}"


def compare(old, new, output, lean):
    slicer = (
        shutil.which("prusa-slicer")
        or Path(os.getenv("ProgramFiles", ""))
        / "Prusa3D/PrusaSlicer/prusa-slicer-console.exe"
    )
    parts = ["P01", "P04"] if lean else PARTS
    paths = [base / (part + ".stl") for base in (old, new) for part in parts]
    for path in paths:
        if not path.is_file():
            raise FileNotFoundError(path)
    with ThreadPoolExecutor(3) as pool:
        vals = list(pool.map(partial(slice_part, slicer=slicer, lean=lean), paths))
    data = [[part, *a, *b] for part, a, b in zip(parts, vals, vals[len(parts) :])]
    data.append(["Total"] + [sum(col) for col in list(zip(*data))[1:]])
    with output.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "Part",
                "Smooth g",
                "Compact g",
                "Saved g",
                "Smooth H:MM:SS",
                "Compact H:MM:SS",
            ]
        )
        for name, g, t, h, u in data:
            writer.writerow(
                [
                    name,
                    round(g, 2),
                    round(h, 2),
                    round(g - h, 2),
                    duration(t),
                    duration(u),
                ]
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "prints",
        nargs="*",
        type=Path,
        help="Existing Smooth and Compact65 Print directories",
    )
    parser.add_argument(
        "--release",
        action="store_true",
        help="Build both variants in isolation and run both comparisons",
    )
    parser.add_argument(
        "--lean",
        action="store_true",
        help="With existing meshes, compare only the lean shells",
    )
    args = parser.parse_args()
    if args.release:
        if args.prints or args.lean:
            parser.error("--release takes no additional options")
        (ROOT / "build").mkdir(exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix="compare-", dir=ROOT / "build"))
        sources = [stage(work, name) for name in ("Smooth", "Compact65")]
        old, new = map(release, sources)
    elif len(args.prints) == 2:
        old, new = args.prints
        if old.resolve() == new.resolve():
            parser.error("Choose two distinct builds")
    else:
        parser.error("Use --release or provide Smooth and Compact65 Print paths")
    out = new.parent / "reports"
    out.mkdir(exist_ok=True)
    screen(out / "Screen.csv")
    if not args.lean:
        compare(old, new, out / "Comparison.csv", False)
    if args.lean or args.release:
        compare(old, new, out / "Lean.csv", True)
    print(out.resolve())


if __name__ == "__main__":
    main()
