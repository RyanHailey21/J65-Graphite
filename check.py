"""J65 regression checks. Add --live to run SolidCraft in a temporary directory."""
import argparse, os, zipfile
from headroom import limits
import csv, json, pathlib, shutil, subprocess, sys, tempfile
root = pathlib.Path(__file__).resolve().parent

def require(ok, message):
    if not ok:
        raise SystemExit("FAIL: " + message)

def rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.reader(f))

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--live", action="store_true", help="Replay the native SolidCraft assembly")
args = parser.parse_args()
require(sys.flags.optimize == 0, "validation requires Python assertions")
with tempfile.TemporaryDirectory() as tmp:
    d = pathlib.Path(tmp)
    (d/"cad").mkdir()
    (d/"reports").mkdir()
    for name in ("reports/Motion.json", "reports/Print-check.csv"):
        shutil.copyfile(root/name, d/name)
    if args.live:
        cli = shutil.which("solidcraft-cli") or pathlib.Path(os.getenv("LOCALAPPDATA", "")) / "Programs/SolidCraft/solidcraft-cli.exe"
        require(pathlib.Path(cli).is_file(), "solidcraft-cli missing from PATH and local installation")
        subprocess.run([cli, "run", root/"tests/J65-test.json", "--in", root/"J65.sc",
                        "--results", "--json-out", d/"live.json"], cwd=d,
                       stdout=subprocess.DEVNULL, check=True)
        (d/"live.json").replace(d/"reports/Motion.json")
    for script in ("cad/make.py", "tools/validate.py"):
        subprocess.run([sys.executable, "-X", "utf8", root/script], cwd=d, check=True)
    for name in ("cad/J65.csv", "reports/Sweep.csv", "reports/Torque.csv"):
        require(rows(root/name) == rows(d/name), "stale " + name)
    def parse(path):
        return json.loads(path.read_text(encoding="utf-8"))
    require(parse(root/"cad/J65.json")==parse(d/"cad/J65.json"), "stale J65.json")
    expected = {}
    for item in parse(d/"cad/J65.json")["commands"]:
        if item["command"] == "appearance.assign":
            look = item["params"]
            for body in look["bodies"]:
                require(body not in expected, "duplicate appearance " + body)
                expected[body] = list(bytes.fromhex(look["color"][1:]))
    with zipfile.ZipFile(root/"J65.sc") as model:
        looks = json.loads(model.read("document.json"))["appearances"]["bodies"]
    names = {body["name"] for body in parse(root/"reports/measure.json")["bodies"]}
    require(len(names) == 53 and set(expected) == names, "appearance coverage")
    require(expected == {name: v["color"] for name, v in looks.items()}, "native colors differ from palette")
    print("PASS  Native appearances on 53 bodies")
    poses = rows(d/"reports/Sweep.csv")[1:]
    require(len(poses)==41 and all(p[4:]==["0"]*3 for p in poses), "motion report")
    print("PASS  Generator, torque table and", "live CAD replay" if args.live else "recorded motion replay")
meshes = rows(root/"reports/Print-check.csv")[1:]
require(len(meshes)==10 and all(p[5]=="0" and (root/"Print"/(p[0]+".stl")).is_file() for p in meshes), "mesh inventory or recorded edges")
paths = {p[0]:p for p in rows(root/"reports/Slice-estimates.csv")[1:]}
for prefix in ("", "Trial-"):
    require(paths[prefix+"P01"][3]=="66" and paths[prefix+"P08"][3]=="65", "slice counts")
    require(abs(float(paths[prefix+"P08"][4])-1.2)<.02,"lobe rise")
fw = (root/"Controller/src/main.cpp").read_text(encoding="utf-8")
for flag in ("RATIO=65;", "METER_VERIFIED=false;", "POWER_STAGE=false;", "IQ_MAX=0.5f;", "CENTER_RAW=-1;"):
    require(flag in fw, "review firmware default " + flag)
print("PASS  Inventory, recorded slice counts and firmware defaults")
require(limits(.5, 1.3) == (2.6, 2.6) and limits(.2, 1.3) == (6.5, 4.9)
        and limits(.2, .8) == (4, 4), "current range model")
print("PASS  Current range calculations. Hardware remains unverified.")
print("No slicing, hardware, price or endurance checks performed.")
