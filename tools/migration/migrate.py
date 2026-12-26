"""Reproduce the ARC conversion in an empty build/arm-import directory only."""

from pathlib import Path
import argparse
import json
import math
import os
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from tools.solidcraft_cli import solidcraft_cli

W = ROOT / "build/arm-import"
PIN = "da6bff2faafd46b6251fc08847e6e8d6f7c43961"


def convert(arm):
    arm = arm.resolve()

    def git(*args):
        return subprocess.check_output(["git", "-C", arm, *args], text=True).strip()

    if git("rev-parse", "HEAD") != PIN or git("status", "--porcelain"):
        raise ValueError("Expected clean printed ARC source at " + PIN)
    W.mkdir(parents=True, exist_ok=False)
    src = W / "source"
    src.mkdir()
    env = dict(
        os.environ,
        ARC_ROOT=str(arm),
        ARC_OUT=str(src),
        BASE_DRIVE="CYCLOIDAL",
        BUILD="PRINTED",
        GRIP="FOURBAR",
    )

    def extract(name):
        subprocess.run(
            [
                sys.executable,
                "-I",
                arm / "cad/tools/run.py",
                "--timeout",
                "500",
                HERE / name,
            ],
            check=True,
            env=env,
            cwd=ROOT,
        )

    for side in "LR":
        part = "Shoulder-" + side
        shutil.copyfile(HERE / (part + ".json"), W / (part + ".json"))
        subprocess.run(
            [
                solidcraft_cli(),
                "run",
                "-",
                "--quiet",
                "--in",
                ROOT / "Library/ARC" / (part + ".sc"),
                "--out",
                W / (part + ".step"),
            ],
            input='{"commands":[]}',
            text=True,
            check=True,
        )

    def translate(name):
        subprocess.run([sys.executable, HERE / name], check=True, cwd=ROOT)

    extract("arc_reference.py")
    translate("arc_translate.py")
    extract("arc_history.py")
    translate("arc_replay.py")


def prepare():
    data = json.loads((W / "mapped.json").read_bytes())
    if data["source"] != PIN:
        raise ValueError("Wrong source")
    output = W / "translated"
    arm = output / "Library/Arm"
    (output / "cad").mkdir(parents=True, exist_ok=True)
    conversion = W / "conversion"
    seen = set()
    for item in data["parts"]:
        path = item["path"]
        if path in seen:
            continue
        seen.add(path)
        mode, err = json.loads((W / (item["file"] + ".result")).read_bytes())
        source = W / "Arm" / path
        if mode == "stock":
            key = str(int(Path(item["file"]).stem))
            err = float((conversion / (key + ".ok")).read_text())
            source = conversion / Path(path).name
        if mode != "catalog" and not 0 <= err <= 0.001:
            raise ValueError(path)
        dest = arm / path
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(source, dest)
    for side in "LR":
        if not 0 <= float((conversion / (side + ".ok")).read_text()) <= 0.001:
            raise ValueError(side)
        shutil.copyfile(
            conversion / (side + ".sc"), arm / "Parts" / ("Shoulder-" + side + ".sc")
        )
    poses = data["poses"]
    q = poses["STOW"]["q"]
    grip = poses["STOW"]["grip"]
    data["drive_station"] = 131
    # Convert source joint limits to displacements from the assembly's STOW pose.
    data["limits"] = {
        name: [a - start, b - start]
        for name, (a, b), start in zip(
            ["Lift", "Reach", "Pitch", "Roll"],
            [(0, 180), (-86, 51), (-30, 120), (-95, 95)],
            q,
        )
    }
    data["limits"]["Grip LD"] = [
        poses["PIPE_GRASP"]["grip"] - grip - 1e-7,
        math.degrees(math.asin((112 / 2 + 10 - 38.5) / 47)) - grip,
    ]
    parts = data.pop("parts")
    rows = [
        json.dumps(
            {
                k: p[k]
                for k in ("name", "group", "path", "kind", "source", "local", "solids")
            },
            ensure_ascii=False,
        )
        for p in parts
    ]
    head = json.dumps(data, indent=2)[:-2]
    (output / "cad/arm.json").write_text(
        head + ',\n  "parts": [\n    ' + ",\n    ".join(rows) + "\n  ]\n}\n",
        encoding="utf8",
    )
    print("Translated library and layout:", output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", type=Path)
    convert(parser.parse_args().arm)
    prepare()
