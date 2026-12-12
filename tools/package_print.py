"""Create a portable Graphite print bundle from the reviewed repository files."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import zipfile

root = Path(__file__).resolve().parents[1]


def mesh_manifest():
    return "".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root).as_posix()}\n"
                   for p in sorted((root/"Print").rglob("*.stl")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Record reviewed replacement mesh hashes")
    args = parser.parse_args()
    manifest = root/"reports/Meshes.sha256"
    if args.refresh:
        manifest.write_text(mesh_manifest(), encoding="ascii", newline="\n")
    subprocess.run([sys.executable, root/"check.py"], cwd=root, check=True)
    files = [*sorted((root/"Print").rglob("*.stl")), root/"Print/README.md", root/"Controller/README.md", root/"Controller/Home.png",
             root/"purchasing/Amazon-US-2026-12-11.csv", root/"reports/Slice-estimates.csv",
             root/"variants/Graphite/Graphite.png", manifest]
    target = root/"build/J65-Graphite-print.zip"
    target.parent.mkdir(exist_ok=True)
    stage = target.with_suffix(".tmp")
    with zipfile.ZipFile(stage, "w", zipfile.ZIP_DEFLATED) as bundle:
        for p in files:
            bundle.write(p, p.relative_to(root).as_posix())
    with zipfile.ZipFile(stage) as bundle:
        if bundle.testzip() or any(bundle.read(p.relative_to(root).as_posix()) != p.read_bytes() for p in files):
            raise SystemExit("Archive verification failed")
    stage.replace(target)
    print("Verified", target)
