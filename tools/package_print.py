"""Create a portable J65 print bundle from the reviewed repository files."""
from pathlib import Path
import subprocess
import sys
import zipfile

root = Path(__file__).resolve().parents[1]


sys.path.insert(0, str(root))
from cad.drive import REVISION
from tools.revision import OUTPUT

if __name__ == "__main__":
    subprocess.run([sys.executable, root/"check.py", "-q"], cwd=root, check=True)
    files = [*sorted((root/"Print").rglob("*.stl")), root/"Print/README.md", root/"Print/STATUS.md",
             root/"Controller/README.md", root/"Controller/Commissioning.md", root/"Controller/Bench-log.md",
             root/"docs/wiring/mks-install.pdf", root/"docs/wiring/stage2.pdf", root/"docs/wiring/stage1.pdf", root/"docs/wiring/stage1.png",
             root/"docs/figures/Shoulders.png", root/"docs/figures/Cover-key.png",
             root/"docs/figures/Assembly.png", root/"docs/figures/Rollers.png",
             root/"docs/materials.md", root/"reports/Materials.csv", root/"tests/data/F-01/STATUS.md",
             root/"reports/Fit-slices.csv", root/"reports/Revision.json", OUTPUT]
    target = root/f"build/J65-Rev{REVISION}-print.zip"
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
