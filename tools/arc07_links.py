"""Slice native ARC-07 link plates or the standalone base for the work printers."""

import hashlib
import json
import shutil
import subprocess
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

from tools.arc07_pla import OUT, SOURCE, drawfile, pack_plates, prepare
from tools.arm_slices import CONFIG, settings

PLATES = {"Upper": "Upper-Keyed-Ties-Locks", "Rods": "Drive-Level-Rods-Locks"}
NOTES = """

Print each plate once. Choose the matching machine, nozzle, filament and build sheet.
Open 3MF files as projects and review the G-code before starting. Orange paths
in the PNG previews are organic supports from the bed. Purge paths are omitted.

Upper (8)    Four upper halves, two keyed ties and two wide locking sleeves.
Rods (12)    Eight drive and leveling halves and four narrow locking sleeves.
Both plates include sleeves. Do not duplicate them from the base plate.

For unpowered fit checks only. Use PETG for spring tabs. Do not force PLA catches.
Clear the windows and slots, align the roof slopes and seat 20 mm on each side.
Check both catches at each end. Use the three 340 mm links for the two drives
and first leveling rod. Face the raised sections inward on the drives and outward
on the first leveling rod. The notched 350 mm link goes to the wrist.
See Library/README.md for assembly. No load rating has been established.
"""


BASE_NOTES = """
Print this single ribbed deck once. No locking sleeves are on this plate.
The Links set includes six sleeves and the forearm set includes the seventh.
Check the printer, nozzle, material and sheet. Open the 3MF as a project.
Preview the first layer, pockets, mounting holes and bridges
before printing. No support paths were generated. Purge lines are omitted.
Unpowered, unloaded prototype only. Physical fit and strength are unverified.
See Library/README.md for ARC-07 assembly.
"""


def build(k, group="Links"):
    if group == "Base":
        plates = {"Ribbed-deck": "Ribbed-deck"}
        notes, title = BASE_NOTES, "Ribbed base deck"
    else:
        assert group == "Links"
        plates = PLATES
        notes, title = NOTES, "Upper links, ties and rods"
    center = {"XLIS": "180,180", "COREONE": "125,110"}.get(k, "125,105")
    nozzle = "HF04" if k in {"COREONE", "MK4S"} else "04"
    profile = json.loads((SOURCE / "PLA" / f"{k}.json").read_text())
    for plate in plates:
        # Quarter-turn the upper plate to leave room for organic supports on short beds.
        mesh = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "arc07"
            / f"ARC-07-{plate}.stl"
        )
        if plate == "Upper":
            # PrusaSlicer 2.9.2 applies --center before --rotate in one invocation.
            rotated = Path(f"{k}-Upper.stl")
            subprocess.run(
                ["prusa-slicer", "--rotate", "90", "--export-stl", "-o", rotated, mesh],
                check=True,
            )
            mesh = rotated
        subprocess.run(
            [
                "prusa-slicer",
                "--center",
                center,
                "--export-3mf",
                "-o",
                f"{k}-{plate}.3mf",
                mesh,
            ],
            check=True,
        )
    for inf in ["4", "10"]:
        # Both forearm and link plates use the same organic support settings.
        (template,) = (SOURCE / f"ARC07-{k}-PETG-I{inf}").glob("*Forearm-1-Sleeve.3mf")
        with zipfile.ZipFile(template) as z:
            config = z.read(CONFIG)
            assert not settings(config.decode())["post_process"]
        for material in ["PETG", "PLA"]:
            dest = Path(material) / k / f"I{inf}"
            dest.mkdir(parents=True)
            gs = []
            for plate, label in plates.items():
                g = dest / f"ARC07-{k}-{nozzle}-{material}-I{inf}-{label}.gcode"
                project = g.with_suffix(".3mf")
                if material == "PETG":
                    shutil.copyfile(f"{k}-{plate}.3mf", project)
                    with zipfile.ZipFile(project, "a", zipfile.ZIP_DEFLATED) as z:
                        assert CONFIG not in z.namelist()
                        z.writestr(CONFIG, config)
                else:
                    petg = (
                        Path("PETG")
                        / k
                        / dest.name
                        / project.name.replace("-PLA-", "-PETG-")
                    )
                    prepare(petg, profile, project)
                subprocess.run(
                    [
                        "prusa-slicer",
                        "--dont-arrange",
                        "--export-gcode",
                        "-o",
                        g,
                        project,
                    ],
                    check=True,
                )
                drawfile(g, material)
                shutil.copyfile(g, OUT / g.name)
                gs.append(g)
            pack_plates(
                k,
                inf,
                gs,
                material,
                title,
                OUT / f"ARC07-{group}-{k}-{material}-I{inf}.zip",
                notes,
            )
            if k == "MK4S" and inf == "4":
                im = Image.new("RGB", (1520, 930 * len(gs)), "white")
                for row, g in enumerate(gs):
                    im.paste(Image.open(g.with_suffix(".png")), (0, row * 930))
                im.save(OUT / f"{group}-{material}-layouts.png")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--group", choices=["Links", "Base"], default="Links")
    group = parser.parse_args().group
    OUT.mkdir()
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda k: build(k, group), ["MK4IS", "MK4S", "COREONE", "XLIS"]))
    files = sorted(OUT.iterdir())
    assert len(files) == (34 if group == "Base" else 50)
    (OUT / f"{group}-SHA256SUMS.txt").write_text(
        "".join(
            hashlib.sha256(f.read_bytes()).hexdigest() + "  " + f.name + "\n"
            for f in files
        )
    )
