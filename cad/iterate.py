"""Stage a SolidCraft iteration without overwriting the open assembly."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("mode", choices=["paint", "rebuild"])
args = parser.parse_args()
cli = shutil.which("solidcraft-cli") or Path(os.getenv("LOCALAPPDATA", "")) / "Programs/SolidCraft/solidcraft-cli.exe"
if not Path(cli).is_file():
    parser.error("Install SolidCraft or put solidcraft-cli on PATH")
out = root / "build" / args.mode
if (out / ".~J65.sc.lock").exists():
    parser.error(f"Close {out / 'J65.sc'} before replacing this preview")
for folder in ("cad", "reports", "docs"):
    (out / folder).mkdir(parents=True, exist_ok=True)


def run(*cmd):
    subprocess.run(cmd, cwd=out, check=True)


def document(path):
    with zipfile.ZipFile(path) as archive:
        data = json.loads(archive.read("document.json"))
    data.pop("appearances", None)
    return data


run(sys.executable, root / "cad/make.py")
recipe = json.loads((out / "cad/J65.json").read_text())["commands"]
source = ["cad/J65.json"]
if args.mode == "paint":
    paint = [c for c in recipe if c["command"] == "appearance.assign"]
    (out / "paint.json").write_text(json.dumps(dict(commands=paint)))
    source = ["paint.json", "--in", root / "J65.sc"]
run(cli, "run", *source, "--save", "J65.sc", "--out", "cad/J65.step",
    "--json-out", "reports/measure.json")
if args.mode == "paint" and document(root / "J65.sc") != document(out / "J65.sc"):
    raise SystemExit("Unexpected non-appearance change in staged assembly")
run(cli, "snapshot", "J65.sc", "--out", "docs/preview.png", "--width", "1100",
    "--height", "800", "--no-grid", "--no-axes")
print("Review", out / "J65.sc")
