"""J65 recorded regression checks, saved-model review or full J65 replay."""
import argparse, zipfile
from tools.solidcraft_cli import solidcraft_cli
from headroom import limits
from cad.materials import definition_name
from cad.drive import ACTIVE as D, ENCODER_EXTRA_BODIES, PARTS, mesh_name
from tools.revision import compare_recipe, verify_revision
from tools.parts import verify, live_links, print_quantities
import csv, json, pathlib, shutil, subprocess, sys, tempfile
root = pathlib.Path(__file__).resolve().parent
assembly = root/"cad/J65.sc"

def require(ok, message):
    if not ok:
        raise SystemExit("FAIL: " + message)

def rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.reader(f))

def run_check(cmd, cwd):
    if not args.quiet:
        subprocess.run(cmd, cwd=cwd, check=True)
        return
    proc = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if proc.returncode:
        sys.stderr.buffer.write(proc.stdout)
        raise SystemExit(proc.returncode)


def check_controller_defaults():
    for file in ("main.cpp", "Stage4.h"):
        lines = [line.split("//", 1)[0].strip() for line in
                 (root / "Controller/src" / file).read_text(encoding="utf8").splitlines()]
        for flag in ("METER_VERIFIED", "POWER_STAGE"):
            require(lines.count(f"constexpr bool {flag}=false;") == 1, f"review {file} default {flag}")
        if file == "Stage4.h":
            require(lines.count("constexpr Bench board = {};") == 1, "Stage 4 default bench must be empty")


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("-q", "--quiet", action="store_true", help="Show one line on success and full check output on failure")
mode = parser.add_mutually_exclusive_group()
mode.add_argument("--live", action="store_true", help="Full J65 SolidCraft interference replay")
mode.add_argument("--review", action="store_true", help="Quick SolidCraft motion only")
mode.add_argument("--changed", action="store_true", help="Local iteration only. Select tests from staged, unstaged and new files")
mode.add_argument("--controller", action="store_true", help="Compile firmware and discard build files")
mode.add_argument("--controller-isolated", action="store_true", help="Also discard the temporary PlatformIO toolchain")
parser.add_argument("--model", type=pathlib.Path, help="Staged .sc file for --review")
variant = parser.add_mutually_exclusive_group()
variant.add_argument("--encoder", action="store_true", help="Expect the slotted P03 in a staged motion review")
variant.add_argument("--compact", action="store_true", help="Check a saved standalone compact drive")
args = parser.parse_args()
if args.encoder and not (args.model and args.review):
    parser.error("--encoder requires --review --model")
if args.compact and not (args.model and args.review):
    parser.error("--compact requires --review --model")
require(sys.flags.optimize == 0, "validation requires Python assertions")
if args.model and not args.review:
    parser.error("--model requires --review")
if args.changed:
    from tools.revision import affected_tests
    def git(*options):
        return subprocess.check_output(["git", *options], cwd=root)
    paths = set()
    for options in ((), ("--cached",)):
        git_output = git("diff", *options, "--name-only", "--no-renames", "-z")
        paths.update(git_output.decode("utf8").split("\0"))
        run_check(["git", "diff", *options, "--check"], root)
    paths.update(git("ls-files", "--others", "--exclude-standard", "-z").decode("utf8").split("\0"))
    paths.discard("")
    selected = affected_tests(paths)
    if paths.intersection({"Controller/src/Stage4Page.h", "tests/stage4_dashboard.py"}):
        run_check([sys.executable, "tests/stage4_dashboard.py"], root)
    if selected is not None:
        if "tests.test_controller" in selected:
            check_controller_defaults()
        if selected:
            print("Focused checks:", ", ".join(selected), flush=True)
            run_check([sys.executable, "-m", "unittest", "-q", *selected], root)
        else:
            print("Documentation only. Review edited outputs." if paths else "No local changes.")
        print("PARTIAL  Local edits only. No committed history, full baseline or CAD verification.")
        sys.exit()
    print("Shared or unknown inputs. Running full offline checks.", flush=True)
if args.controller or args.controller_isolated:
    from tools.build_storage import controller_build
    raise SystemExit(controller_build(root, isolated=args.controller_isolated))
if args.live or args.review:
    cli = solidcraft_cli()
if args.review:
    from time import perf_counter
    from tools.motion import check_pose, linked_placements
    start = perf_counter()
    drive = D
    model = args.model or assembly
    require(model.is_file(), f"missing {model}")
    if args.compact:
        from tools.compact import verify as verify_compact
        with tempfile.TemporaryDirectory() as tmp:
            verify_compact(root, model.resolve(), pathlib.Path(tmp))
        sys.exit()
    verify(model.resolve(), slotted=args.encoder)
    live_links(model.resolve())
    commands = json.loads((root/"tests/J65-test.json").read_text())["commands"]
    poses = [c for c in commands if c["command"] == "motion.play"]
    require(len(poses) == 41, "expected 41 Joint poses")
    inspect = dict(command="document.inspect", params=dict(timeline="summary", bodies="names", measure=False))
    with tempfile.TemporaryDirectory() as tmp:
        result = pathlib.Path(tmp)/"review.json"
        subprocess.run([cli, "run", "-", "--in", model.resolve(), "--results", "--json-out", result],
                       input=json.dumps(dict(commands=[inspect, *(commands if args.encoder else poses)])), cwd=tmp,
                       text=True, stdout=subprocess.DEVNULL, check=True)
        doc, *frames = json.loads(result.read_text(encoding="utf-8"))
    issues = [f for f in doc["timeline"] if f.get("error") or f.get("warning")]
    require(not issues, str(issues))
    count = drive.body_count + (ENCODER_EXTRA_BODIES if args.encoder else 0)
    require(len(doc["bodies"]) == count, "unexpected body count")
    if args.encoder:
        from tools.encoder import verify_interference
        frames = verify_interference(frames, count)
    require(len(frames) == len(poses), "incomplete replay")
    expected = list(linked_placements(slotted=args.encoder))
    for i, frame in enumerate(frames):
        check_pose(frame, i, drive, placements=expected)
    print(f"PASS  {model.name}  {len(doc['bodies'])} bodies, 41 poses, {drive.ratio}:1, {drive.eccentricity:.2f} mm orbit in {perf_counter()-start:.2f}s")
    if args.encoder:
        print("Actuator motion and interference only. No print or release checks.")
    else:
        print("Motion only. No interference, print or release checks.")
    sys.exit()
with tempfile.TemporaryDirectory() as tmp:
    d = pathlib.Path(tmp)
    (d/"cad").mkdir()
    (d/"reports").mkdir()
    for name in ("reports/Motion.json", "reports/Print-check.csv", "reports/measure.json"):
        shutil.copyfile(root/name, d/name)
    if args.live:
        live_links()
        subprocess.run([cli, "run", root/"tests/J65-test.json", "--in", assembly,
                        "--results", "--json-out", d/"live.json"], cwd=d,
                       stdout=subprocess.DEVNULL, check=True)
        (d/"live.json").replace(d/"reports/Motion.json")
    for script in ("cad/make.py", "tools/validate.py"):
        run_check([sys.executable, "-X", "utf8", root/script], d)
    for name in ("cad/J65.csv", "reports/Sweep.csv", "reports/Torque.csv", "reports/Axles.csv", "reports/Materials.csv"):
        require(rows(root/name) == rows(d/name), "stale " + name)
    def parse(path):
        return json.loads(path.read_text(encoding="utf-8"))
    compare_recipe(parse(d/"cad/J65.json"), parse(root/"cad/J65.json"))
    definitions, placements = verify()
    with zipfile.ZipFile(assembly) as model:
        design = json.loads(model.read("document.json"))
        views = {v["name"]: v for v in design["assembly"]["exploded"]}
        require("Axial stack" in views and len({move[1][2] for move in views["Axial stack"]["moves"]}) == 8,
                "missing exploded groups")
        require(any(v["name"] == "Assembly overview" for v in design["named_views"]), "missing assembly camera")
        appearance = design["appearances"]
        looks = appearance["bodies"]
        marks = [f for f in appearance["faces"] if f["body"].startswith("P04 ")]
        require(len(marks) == 1, "cover home index")
    names = {body["name"] for body in parse(root/"reports/measure.json")["bodies"]}
    require(len(names) == D.body_count and {definition_name(n) for n in names} == set(looks),
            "appearance coverage")
    require({"Motor AS5600","Motor magnet","Motor PCB"} <= names and
            not any(n.startswith(("Load ", "P05 ", "Arm screw")) for n in names),
            "motor-only encoder inventory")
    if not args.quiet:
        print(f"PASS  {definitions} linked sources, {placements} placements, {len(names)} solids")
    poses = rows(d/"reports/Sweep.csv")[1:]
    require(len(poses)==41 and all(p[4:]==["0"]*3 for p in poses), "motion report")
    if not args.quiet: print("PASS  Generator, torque table and", "live CAD replay" if args.live else "recorded motion replay")
meshes = rows(root/"reports/Print-check.csv")[1:]
require({m[0]: int(m[1]) for m in meshes} == print_quantities(), "printed quantities differ from assembly")
require(len(meshes)==len(PARTS) and all(p[5]=="0" and (root/"Print"/mesh_name(p[0])).is_file() for p in meshes), "mesh inventory or recorded edges")
paths = {p[0]:p for p in rows(root/"reports/Slice-estimates.csv")[1:]}
parts = set(PARTS)
trials = {"Pin-fit", "Trial-P01", "Trial-P08"}
require({m[0] for m in meshes} == parts and set(paths) == parts | trials, "J65 slice inventory")
require({f.stem for f in (root/"Print/trials").glob("*.stl")} == trials, "trial meshes")
require({f.name for f in (root/"Print").glob("*.stl")} == {mesh_name(p) for p in parts}, "production meshes")
metrics = verify_revision()["joint"]
if not args.quiet:
    cost = metrics["quoted_hardware_usd"]
    price = f"${cost} quoted" if cost is not None else f"{len(metrics['unpriced'])} unpriced"
    print(f"Joint  {metrics['cots_types']} hardware types, {metrics['cots_units']} pieces, "
          f"{metrics['fit_petg_g']:.2f} g PETG fit estimate, {price}")
for prefix in ("", "Trial-"):
    require(paths[prefix+"P01"][3]==str(D.lands) and paths[prefix+"P08"][3]==str(D.ratio), "slice counts")
    require(abs(float(paths[prefix+"P08"][4])-2*D.eccentricity)<.02,"lobe rise")
fw = (root/"Controller/src/main.cpp").read_text(encoding="utf-8")
require("Wire1" not in fw and "loadRaw" not in fw and "CENTER_RAW" not in fw, "obsolete load sensor")
require('!strcmp(line,"HOME")' in fw and "!joint.homed()" in fw, "manual home interlock")
require(f"RATIO={D.ratio};" in (root/"Controller/src/JointReference.h").read_text(), "reduction ratio")
check_controller_defaults()
loop = (root/"Controller/src/CurrentLoop.h").read_text(encoding="utf-8")
require("constexpr float IQ_MAX = 0.5f;" in loop and "j65::configureCurrentLoop(motor)" in fw,
        "review shared current limit")
if not args.quiet: print("PASS  Inventory, recorded slice counts and firmware defaults")
require(limits(.5, 1.3) == (2.6, 2.6) and limits(.2, 1.3) == (6.5, 4.9)
        and limits(.2, .8) == (4, 4), "current range model")
if not args.quiet: print("PASS  Current range calculations. Hardware remains unverified.")
run_check([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"], root)
if args.quiet:
    print("PASS  Project checks and tests (" + ("live interference" if args.live else "recorded geometry") + ")")
else:
    print("No slicing, hardware, price or endurance checks performed.")
