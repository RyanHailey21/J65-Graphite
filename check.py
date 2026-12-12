"""J65 recorded regression checks, saved-model review or full Graphite replay."""
import argparse, os, zipfile
from headroom import limits
from tools.package_print import mesh_manifest
import csv, json, pathlib, shutil, subprocess, sys, tempfile
root = pathlib.Path(__file__).resolve().parent
assembly = root/"variants/Graphite/J65-Graphite.sc"

def require(ok, message):
    if not ok:
        raise SystemExit("FAIL: " + message)

def rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.reader(f))

parser = argparse.ArgumentParser(description=__doc__)
mode = parser.add_mutually_exclusive_group()
mode.add_argument("--live", action="store_true", help="Full Graphite SolidCraft interference replay")
mode.add_argument("--review", nargs="?", const="graphite", metavar="VARIANT",
                  help="Quick SolidCraft motion only (default Graphite)")
parser.add_argument("--model", type=pathlib.Path, help="Staged .sc file for --review")
args = parser.parse_args()
require(sys.flags.optimize == 0, "validation requires Python assertions")
if args.model and not args.review:
    parser.error("--model requires --review")
if args.live or args.review:
    cli = shutil.which("solidcraft-cli") or pathlib.Path(os.getenv("LOCALAPPDATA", "")) / "Programs/SolidCraft/solidcraft-cli.exe"
    require(pathlib.Path(cli).is_file(), "solidcraft-cli missing from PATH and local installation")
if args.review:
    from time import perf_counter
    from tools.motion import BODY_COUNTS, check_pose
    start = perf_counter()
    variant = args.review.lower()
    require(variant in BODY_COUNTS, "choose " + ", ".join(BODY_COUNTS))
    require(variant == "graphite" or args.model, "legacy designs require --model PATH.sc")
    model = args.model or assembly
    require(model.is_file(), f"missing {model}")
    commands = json.loads((root/"tests/J65-test.json").read_text())["commands"]
    poses = [c for c in commands if c["command"] == "motion.play"]
    require(len(poses) == 41, "expected 41 Joint poses")
    inspect = dict(command="document.inspect", params=dict(timeline="summary", bodies="names", measure=False))
    with tempfile.TemporaryDirectory() as tmp:
        result = pathlib.Path(tmp)/"review.json"
        subprocess.run([cli, "run", "-", "--in", model.resolve(), "--results", "--json-out", result],
                       input=json.dumps(dict(commands=[inspect, *poses])), cwd=tmp,
                       text=True, stdout=subprocess.DEVNULL, check=True)
        doc, *frames = json.loads(result.read_text(encoding="utf-8"))
    issues = [f for f in doc["timeline"] if f.get("error") or f.get("warning")]
    require(not issues, str(issues))
    require(len(doc["bodies"]) == BODY_COUNTS[variant], "unexpected body count")
    require(len(frames) == len(poses), "incomplete replay")
    for i, frame in enumerate(frames):
        check_pose(frame, i)
    print(f"PASS  {model.name}  {len(doc['bodies'])} bodies, 41 poses, 65:1, 0.60 mm orbit in {perf_counter()-start:.2f}s")
    print("Motion only. No interference, print or release checks.")
    sys.exit()
with tempfile.TemporaryDirectory() as tmp:
    d = pathlib.Path(tmp)
    (d/"cad").mkdir()
    (d/"reports").mkdir()
    for name in ("reports/Motion.json", "reports/Print-check.csv", "reports/measure.json"):
        shutil.copyfile(root/name, d/name)
    if args.live:
        subprocess.run([cli, "run", root/"tests/J65-test.json", "--in", assembly,
                        "--results", "--json-out", d/"live.json"], cwd=d,
                       stdout=subprocess.DEVNULL, check=True)
        (d/"live.json").replace(d/"reports/Motion.json")
    for script in ("cad/make.py", "tools/validate.py"):
        subprocess.run([sys.executable, "-X", "utf8", root/script], cwd=d, check=True)
    for name in ("cad/J65.csv", "reports/Sweep.csv", "reports/Torque.csv", "reports/Axles.csv"):
        require(rows(root/name) == rows(d/name), "stale " + name)
    def parse(path):
        return json.loads(path.read_text(encoding="utf-8"))
    require(parse(root/"cad/J65.json")==parse(d/"cad/J65.json"), "stale J65.json")
    expected = {}
    markings = []
    for item in parse(d/"cad/J65.json")["commands"]:
        if item["command"] == "appearance.assign":
            look = item["params"]
            rgb = list(bytes.fromhex(look["color"][1:]))
            for point in look.get("faces", []):
                markings.append((look["body"], point, rgb))
            for body in look.get("bodies", []):
                require(body not in expected, "duplicate appearance " + body)
                expected[body] = rgb
    with zipfile.ZipFile(assembly) as model:
        design = json.loads(model.read("document.json"))
        views = {v["name"]: v for v in design["assembly"]["exploded"]}
        require("Axial stack" in views and len({move[1][2] for move in views["Axial stack"]["moves"]}) == 9,
                "missing exploded groups")
        require(any(v["name"] == "Assembly overview" for v in design["named_views"]), "missing assembly camera")
        appearance = design["appearances"]
        looks = appearance["bodies"]
        actual = [(f["body"], f["point"], f["look"]["color"]) for f in appearance["faces"]]
        require(len(markings) == 5 and sorted(markings) == sorted(actual), "link signature and home indices")
    names = {body["name"] for body in parse(root/"reports/measure.json")["bodies"]}
    require(len(names) == 156 and set(expected) == names, "appearance coverage")
    require({"Motor AS5600","Motor magnet","Motor PCB"} <= names and
            not any(n.startswith(("Load ", "P05 ", "Arm screw")) for n in names),
            "motor-only encoder inventory")
    require(expected == {name: v["color"] for name, v in looks.items()}, "native colors differ from palette")
    print("PASS  Native appearances on 156 bodies, one encoder and two home indices")
    poses = rows(d/"reports/Sweep.csv")[1:]
    require(len(poses)==41 and all(p[4:]==["0"]*3 for p in poses), "motion report")
    print("PASS  Generator, torque table and", "live CAD replay" if args.live else "recorded motion replay")
meshes = rows(root/"reports/Print-check.csv")[1:]
require(len(meshes)==10 and all(p[5]=="0" and (root/"Print"/(p[0]+".stl")).is_file() for p in meshes), "mesh inventory or recorded edges")
paths = {p[0]:p for p in rows(root/"reports/Slice-estimates.csv")[1:]}
parts = {f"P{i:02d}" for i in range(1,12) if i != 5}
trials = {"Pin-fit", "Trial-P01", "Trial-P08"}
require({m[0] for m in meshes} == parts and set(paths) == parts | trials, "Graphite slice inventory")
require({f.stem for f in (root/"Print/trials").glob("*.stl")} == trials, "trial meshes")
require({f.stem for f in (root/"Print").glob("*.stl")} == parts, "production meshes")
require(mesh_manifest() == (root/"reports/Meshes.sha256").read_text(encoding="ascii"), "mesh hashes differ from reviewed set")
for prefix in ("", "Trial-"):
    require(paths[prefix+"P01"][3]=="66" and paths[prefix+"P08"][3]=="65", "slice counts")
    require(abs(float(paths[prefix+"P08"][4])-1.2)<.02,"lobe rise")
fw = (root/"Controller/src/main.cpp").read_text(encoding="utf-8")
require("Wire1" not in fw and "loadRaw" not in fw and "CENTER_RAW" not in fw, "obsolete load sensor")
require('!strcmp(line,"HOME")' in fw and "!joint.homed()" in fw, "manual home interlock")
require("RATIO=65;" in (root/"Controller/src/JointReference.h").read_text(), "reduction ratio")
for flag in ("METER_VERIFIED=false;", "POWER_STAGE=false;", "IQ_MAX=0.5f;"):
    require(flag in fw, "review firmware default " + flag)
print("PASS  Inventory, recorded slice counts and firmware defaults")
require(limits(.5, 1.3) == (2.6, 2.6) and limits(.2, 1.3) == (6.5, 4.9)
        and limits(.2, .8) == (4, 4), "current range model")
print("PASS  Current range calculations. Hardware remains unverified.")
subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"], cwd=root, check=True)
print("No slicing, hardware, price or endurance checks performed.")
