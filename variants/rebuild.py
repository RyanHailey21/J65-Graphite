"""Stage a native SolidCraft preview and check its motion under build/."""
import argparse
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("variant", nargs="?", default="graphite", choices=["rollers", "hybrid", "supported", "centered", "graphite"])
mode = parser.add_mutually_exclusive_group()
mode.add_argument("--cad-only", action="store_true", help="Export SC, STEP and measurements only")
mode.add_argument("--release", action="store_true", help="Run full interference, engineering, mesh and slice checks")
args = parser.parse_args()
name = args.variant.title()
cli = shutil.which("solidcraft-cli") or Path(os.getenv("LOCALAPPDATA","")) / "Programs/SolidCraft/solidcraft-cli.exe"
slicer = shutil.which("prusa-slicer") or Path(os.getenv("ProgramFiles","")) / "Prusa3D/PrusaSlicer/prusa-slicer-console.exe"
if not Path(cli).is_file() or (args.release and not Path(slicer).is_file()):
    parser.error("Install SolidCraft CLI and, for a full run, PrusaSlicer")
(root/"build").mkdir(exist_ok=True)
out = Path(tempfile.mkdtemp(prefix=name+"-",dir=root/"build"))
print(out, flush=True)
for folder in (("cad","reports","Print/trials","slice") if args.release else ("cad","reports")):
    (out/folder).mkdir(parents=True,exist_ok=True)


def run(*cmd, log=None):
    if log:
        with (out/"reports"/log).open("w") as stream:
            subprocess.run(cmd, cwd=out, stdout=stream, stderr=subprocess.STDOUT, check=True)
    else:
        subprocess.run(cmd, cwd=out, check=True)


py = sys.executable
model = "J65-"+name+".sc"
run(py, root/"cad/make.py", "--variant", args.variant)
if not (args.release or args.cad_only):
    run(cli, "run", "cad/J65.json", "--save", model, "--quiet")
    run(py, root/"check.py", "--review", args.variant, "--model", model)
    sys.exit()
run(cli, "run", "cad/J65.json", "--save", model, "--out", "cad/J65.step", "--json-out", "reports/measure.json")
if args.cad_only:
    sys.exit()
run(cli, "run", root/"tests/J65-test.json", "--in", model, "--results", "--json-out", "reports/Motion.json", log="motion.log")
for tool in ("print","verify","coupon","curvature","quick"):
    run(py,root/"tools"/(tool+".py"),log=tool+".log")
if args.variant in ("supported","centered","graphite"):
    run(py,root/"variants/check_seats.py",log="Seats.txt")
    run(py,root/"variants/check_disc.py",log="Disc.txt")
if args.variant == "graphite":
    run(py,root/"variants/check_finish.py",log="Finish.txt")
run(py,root/"tools/validate.py","--variant",args.variant,log="Results.txt")
run(py,root/"variants/gauge.py",log="gauge.log")
for mesh in sorted((out/"Print").rglob("*.stl")):
    part = mesh.stem
    support = part in ("P01","P04","P09") or (args.variant == "graphite" and part == "P05")
    opts = ["--support-material"] if support else []
    if part in ("P06","P07","P08","P09","P10","P11"):
        opts.extend(["--fill-density","100%","--fill-pattern","rectilinear"])
    run(slicer,"--load",root/"Print/profile.ini","--export-gcode",*opts,"-o","slice/"+part+".gcode",mesh,log=part+".log")
run(py,root/"variants/fastpaths.py",log="pathcheck.log")
