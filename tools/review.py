"""Rebuild Compact65 papers or verify the fixed P08 case in FieldCraft."""

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "variants/Compact65"
FEA = DESIGN / "fea"
CASE = FEA / "P08-5Nm.zip"


def verify(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(
            f"{path.name} differs from the reviewed case. Review before publishing."
        )


def fieldcraft():
    cli = os.getenv("FIELDCRAFT_CLI") or shutil.which("fieldcraft-cli")
    if cli:
        return Path(cli).resolve()
    install = Path(os.getenv("LOCALAPPDATA", "")) / "Programs/FieldCraft/0.10.1"
    cli = next(install.rglob("fieldcraft-cli.exe"), None)
    if not cli:
        raise FileNotFoundError(
            "Set FIELDCRAFT_CLI to the FieldCraft 0.10.1 executable"
        )
    return cli


def replay(work, result):
    cli = fieldcraft()
    with ZipFile(CASE) as archive:
        archive.extract("P08.msh", work)
        commands = json.loads(archive.read("P08.json"))
    hidden = [
        {"kind": cmd["command"].split(".")[1], "name": cmd["params"]["name"]}
        for cmd in commands
        if cmd["command"] in {"model.load.create", "model.boundary_condition.create"}
    ]
    commands.append({"command": "view.hide", "params": {"items": hidden}})
    commands.extend(json.loads((FEA / "plots.json").read_text()))
    (work / "run.json").write_text(json.dumps(commands), encoding="utf-8")
    subprocess.run(
        [cli, "run", "run.json", "--results"],
        cwd=work,
        stdout=subprocess.DEVNULL,
        check=True,
    )
    verify(work / "P08.vtu", result["vtu_sha256"])
    print("FieldCraft solution matches the reviewed VTU.")


def metrics(result):
    with (DESIGN / "reports/Comparison.csv").open(newline="") as stream:
        *parts, total = csv.DictReader(stream)
    if total["Part"] != "Total" or len(parts) != 10:
        raise ValueError("Expected a complete comparison of ten parts")
    solve = result["solve"]
    values = {
        "smoothMass": total["Smooth g"],
        "compactMass": total["Compact g"],
        "savedMass": total["Saved g"],
        "smoothTime": total["Smooth H:MM:SS"],
        "compactTime": total["Compact H:MM:SS"],
        "peakStress": f"{solve['max_von_mises']['value']:.3f}",
        "peakMotion": f"{solve['max_displacement']['value']:.3f}",
    }
    return "".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in values.items())


def papers(work, result, solve):
    if solve:
        replay(work, result)
    else:
        for plot in (FEA / "figures").glob("*.png"):
            shutil.copy(plot, work)
    (work / "metrics.tex").write_text(metrics(result))
    latex = shutil.which("pdflatex")
    if not latex:
        raise FileNotFoundError("Install pdfLaTeX with geometry, graphicx and booktabs")
    flags = ["-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode"]
    if "miktex" in latex.lower():
        flags.append("--disable-installer")
    outputs = [DESIGN / "views/Compact65-review.pdf", FEA / "P08-stress.pdf"]
    env = dict(
        os.environ,
        TEXINPUTS=os.pathsep.join(
            [".", str(ROOT / "docs"), str(DESIGN / "views"), os.getenv("TEXINPUTS", "")]
        ),
    )
    for output in outputs:
        source = output.with_suffix(".tex")
        proc = subprocess.run(
            [latex, *flags, source],
            cwd=work,
            env=env,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        if proc.returncode or b"Overfull" in proc.stdout:
            raise RuntimeError(proc.stdout.decode(errors="replace")[-2000:])
    if solve:
        outputs.extend(FEA / "figures" / p.name for p in work.glob("*.png"))
    for output in outputs:
        output.parent.mkdir(exist_ok=True)
        (work / output.name).replace(output)
        print(output.relative_to(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--solve",
        action="store_true",
        help="Replay and verify before rebuilding figures and PDFs",
    )
    args = parser.parse_args()
    result = json.loads((FEA / "results/fieldcraft.json").read_text(encoding="utf-8"))
    verify(CASE, result["input_sha256"])
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        papers(Path(tmp), result, args.solve)


if __name__ == "__main__":
    main()
