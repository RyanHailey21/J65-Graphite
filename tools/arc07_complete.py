"""Package the seven released ARC-07 plates without reslicing or changing G-code."""

import hashlib
import re
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

from tools.arc07_add_links import checksums, manifest, digest, REPO, TAG

PRINTERS = {
    "COREONE": "CORE One high-flow",
    "MK4IS": "MK4 Input Shaper standard",
    "MK4S": "MK4S high-flow",
    "XLIS": "XL single-tool Input Shaper standard",
}
GROUPS = {
    "Base-": ("Ribbed-deck",),
    "Links-": ("Upper-Keyed-Ties-Locks", "Drive-Level-Rods-Locks"),
    "": ("Forearm-1-Sleeve", "Forearm-2", "Forks-Palm", "Cradle-Jaws"),
}
OPTIONS = [(m, i) for m in ("PETG", "PLA") for i in (4, 10)]


def pack(src, dest, original, printer, material, infill):
    nozzle = "HF04" if printer in ("COREONE", "MK4S") else "04"
    variant = f"{printer}-{material}-I{infill}"
    files = {}
    grams = seconds = 0
    checklist = []
    for group, plates in GROUPS.items():
        source = src / f"ARC07-{group}{variant}.zip"
        if digest(source) != original[source.name]:
            raise ValueError(f"Source digest mismatch for {source}")
        with ZipFile(source) as z:
            for plate in plates:
                stem = f"ARC07-{printer}-{nozzle}-{material}-I{infill}-{plate}"
                for ext in (".gcode", ".3mf", ".png"):
                    name = stem + ext
                    files[name] = z.read(name)
                name = stem + ".gcode"
                data = files[name]
                if hashlib.sha256(data).hexdigest() != original[name]:
                    raise ValueError(f"Released G-code mismatch for {name}")
                for setting in (
                    f"printer_model = {printer}",
                    f"filament_type = {material}",
                    f"fill_density = {infill}%",
                    "perimeters = 2",
                    "fill_pattern = gyroid",
                    "nozzle_diameter = 0.4",
                ):
                    if f"; {setting}\n".encode() not in data:
                        raise ValueError(f"{name} missing {setting}")
                t = re.search(
                    rb"; estimated printing time \(normal mode\) = ([^\n]+)", data
                )[1].decode()
                g = float(re.search(rb"; filament used \[g\] = ([0-9.]+)", data)[1])
                seconds += sum(
                    int(n) * {"h": 3600, "m": 60, "s": 1}[u]
                    for n, u in re.findall(r"(\d+)([hms])", t)
                )
                grams += g
                checklist.append(f"[ ] {plate:<25} {t:>14}  {g:6.2f} g")
    if len(files) != 21:
        raise ValueError("Expected seven distinct plate sets")
    duration = f"{seconds//3600}h {(seconds%3600)//60:02d}m {seconds%60:02d}s"
    readme = (
        f"""ARC-07   Complete print set   |   {PRINTERS[printer]} ({printer})
0.4 mm nozzle   |   Generic {material}   |   2 walls   |   {infill}% gyroid
Seven plates, 42 printed pieces   |   {duration}   |   {grams:.2f} g

Print each G-code file once. The matching 3MF projects are editable alternatives.
Check the printer, nozzle flow, filament, build sheet and preview before printing.
Times exclude plate changes. Open 3MF files as projects to retain settings.

"""
        + "\n".join(checklist)
        + f"""

All seven locking sleeves are included. Two wide sleeves are on Upper,
four narrow sleeves on Rods and one long sleeve on Forearm-1.
The ribbed deck has no sleeves. Do not also print the separate group ZIPs.

Unpowered, unloaded prototype only. PLA is for fit checks. Use PETG for
spring tabs and the clip. Do not force catches. Physical fit and strength
are unverified. Hardware, bearings, motors and electronics are separate.
https://github.com/{REPO}/blob/{TAG}/Library/README.md#arc-07--printed-arm-and-wrist
"""
    )
    files["README.txt"] = readme.encode()
    files["SHA256SUMS.txt"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in files.items()
    ).encode()
    out = dest / f"ARC07-Complete-{variant}.zip"
    with ZipFile(out, "x") as z:
        for name, data in files.items():
            z.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED, compresslevel=3)
    print(out.name, duration, round(grams, 2), flush=True)


def build(src, dest):
    original = manifest() | checksums("PLA") | checksums("Links") | checksums("Base")
    dest.mkdir(parents=True, exist_ok=False)
    for printer in PRINTERS:
        for material, infill in OPTIONS:
            pack(src, dest, original, printer, material, infill)
    sums = "".join(f"{digest(p)}  {p.name}\n" for p in sorted(dest.glob("*.zip")))
    (dest / "Complete-SHA256SUMS.txt").write_text(sums)


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
