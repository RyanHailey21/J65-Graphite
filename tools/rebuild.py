"""Stage a native SolidCraft preview and check its motion under build/."""
import argparse
from pathlib import Path
import os
import shutil
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cad.drive import REVISION, ENCODER_REVISION, COMPACT_REVISION, PARTS, mesh_name
from tools.parts import sources
from tools.solidcraft_cli import solidcraft_cli
from tools.build_storage import completed_preview, pack_analysis

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
mode = parser.add_mutually_exclusive_group()
mode.add_argument("--compact", action="store_true", help="Build and check the standalone compact drive")
mode.add_argument("--encoder", action="store_true", help="Stage slotted P03 and the ARC-07 encoder routes")
mode.add_argument("--encoder-fit", action="store_true", help="Static encoder and base fit only, no motion or release checks")
mode.add_argument("--cad-only", action="store_true", help="Export SC, STEP and measurements only")
mode.add_argument("--release", action="store_true", help="Run full interference, engineering, mesh and slice checks")
parser.add_argument("--inspection-cli", type=Path,
                    help="Use a compatible SolidCraft CLI for the read-only interference replay")
args = parser.parse_args()
encoder = args.encoder or args.encoder_fit
cli = solidcraft_cli()
slicer = shutil.which("prusa-slicer") or Path(os.getenv("ProgramFiles","")) / "Prusa3D/PrusaSlicer/prusa-slicer-console.exe"
if (args.release or args.compact) and not Path(slicer).is_file():
    parser.error("Install PrusaSlicer for compact comparisons and full releases")
if args.inspection_cli is not None:
    if not args.release:
        parser.error("--inspection-cli requires --release")
    if not args.inspection_cli.is_file():
        parser.error(f"Inspection CLI does not exist: {args.inspection_cli}")
inspection_cli = args.inspection_cli.resolve() if args.inspection_cli is not None else cli
if encoder:
    from tools.encoder import preflight, build
    version = preflight(cli)
mode_name = "release" if args.release else "cad" if args.cad_only else "preview"
if args.encoder_fit:
    mode_name = "fit"
revision = COMPACT_REVISION if args.compact else ENCODER_REVISION if encoder else REVISION
for run_id in range(1, 10000):
    out = root / "build" / f"rev-{revision}" / f"{mode_name}-{run_id:03}"
    try:
        out.mkdir(parents=True)
        break
    except FileExistsError:
        continue
else:
    parser.error("No available build number")
print(out, flush=True)
for folder in (("cad","reports","Print/trials","slice") if args.release else ("cad","reports")):
    (out/folder).mkdir(parents=True,exist_ok=True)


if args.compact:
    from tools.compact import build
    build(root, out, cli, slicer)
    completed_preview(root, out)
    sys.exit()


def run(*cmd, log=None):
    if log:
        with (out/"reports"/log).open("w") as stream:
            subprocess.run(cmd, cwd=out, stdout=stream, stderr=subprocess.STDOUT, check=True)
    else:
        subprocess.run(cmd, cwd=out, check=True)


py = sys.executable
model = "cad/J65.sc"
# Mirror the published relative layout. A staged assembly never writes into a source part.
for part in sources(slotted=encoder):
    dest = out / part.relative_to(root)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(part, dest)
if encoder:
    import json
    from cad.make import assembly
    (out/"solidcraft-cli.log").write_text(version+"\n", encoding="utf8")
    (out/"cad/J65.json").write_text(json.dumps(dict(commands=assembly(slotted=True))), encoding="utf8")
else:
    run(py, root/"cad/make.py")
if not (args.release or args.cad_only):
    run(cli, "run", "cad/J65.json", "--script-relative", "--save", model, "--quiet")
    if not args.encoder_fit:
        run(py, root/"check.py", "--review", "--model", model, *(["--encoder"] if encoder else []))
    if encoder:
        build(out, fit_only=args.encoder_fit)
    completed_preview(root, out)
    sys.exit()
run(cli, "run", "cad/J65.json", "--script-relative", "--save", model, "--out", "cad/J65.step", "--json-out", "reports/measure.json")
if args.cad_only:
    completed_preview(root, out)
    sys.exit()
run(inspection_cli, "--version", log="inspection-cli.log")
run(inspection_cli, "run", root/"tests/J65-test.json", "--in", model, "--results", "--json-out", "reports/Motion.json", log="motion.log")
for tool in ("print","verify","coupon","curvature","quick"):
    run(py,root/"tools"/(tool+".py"),log=tool+".log")
for tool, log in [("check_seats","Seats.txt"), ("check_disc","Disc.txt"), ("check_finish","Finish.txt"), ("validate","Results.txt")]:
    run(py,root/"tools"/(tool+".py"),log=log)
run(py,root/"tools/gauge.py",log="gauge.log")
analysis_files = []
for mesh in sorted((out/"Print").rglob("*.stl")):
    part = mesh.stem
    support = part in ("P01","P04","P09")
    opts = ["--support-material"] if support else []
    if part in ("P06","P07","P08","P09","P11"):
        opts.extend(["--fill-density","100%","--fill-pattern","rectilinear"])
    run(slicer,"--load",root/"Print/profile.ini","--export-gcode",*opts,"-o","slice/"+part+".gcode",mesh,log=part+".log")
    analysis_files.append(part + ".gcode")
run(py,root/"tools/fastpaths.py",log="pathcheck.log")

# Analysis tools use short part IDs until the release set is complete.
for part in PARTS:
    (out/"Print"/f"{part}.stl").rename(out/"Print"/mesh_name(part))
pack_analysis(root, out, analysis_files)
