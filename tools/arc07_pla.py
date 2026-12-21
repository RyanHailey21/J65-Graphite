"""Build the ARC-07 PLA review set with Debian PrusaSlicer 2.9.2."""

import json
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import re
import zipfile

from PIL import Image, ImageDraw, ImageFont

from tools.arm_slices import CONFIG, settings

font = "/usr/share/fonts/truetype/dejavu/DejaVuSans"


def drawfile(g, material="PLA"):
    s = g.read_text()
    k = g.parent.parent.name
    core = k in ["COREONE", "MK4S"]
    W, H = {"XLIS": (360, 360), "COREONE": (250, 220)}.get(k, (250, 210))
    model = {"XLIS": "XL", "MK4IS": "MK4"}.get(k, k)
    assert f'M862.3 P "{model}"' in s and "M862.1 P0.4 A0 F" + str(int(core)) in s
    assert (
        "M83" in s
        and "G28" in s
        and "M104 S0" in s
        and "M140 S0" in s
        and "; prusaslicer_config = end" in s
    )

    def get(k):
        return re.search("^; " + re.escape(k) + " = (.*)$", s, re.M)[1]

    assert get("post_process") == "" and get("filament_type") in g.name
    with zipfile.ZipFile(g.with_suffix(".3mf")) as z:
        assert z.testzip() == None
    if material == "PETG":
        assert get("first_layer_bed_temperature") == ("80" if k == "XLIS" else "85")
        assert get("bed_temperature") == {"XLIS": "80", "COREONE": "85"}.get(k, "90")
        assert (
            get("first_layer_temperature")
            == get("temperature")
            == ("240" if k == "XLIS" else "245")
        )
    else:
        assert (
            get("first_layer_bed_temperature") == "60"
            and get("bed_temperature") == "60"
        )
        assert get("first_layer_temperature") == "230"
        assert get("temperature") == ("225" if core else "220")
    out = Image.new("RGB", (1520, 930), "#f0f4f8")
    d = ImageDraw.Draw(out)

    def label(x, y, txt, size, bold=False, color="#173249"):
        d.text(
            (x, y),
            txt,
            font=ImageFont.truetype(font + ("-Bold" if bold else "") + ".ttf", size),
            fill=color,
        )

    label(36, 20, g.stem, 32, True)
    label(
        36,
        72,
        "   /   ".join(
            [
                get("printer_settings_id"),
                get("filament_type"),
                get("estimated printing time (normal mode)"),
                get("filament used [g]") + " g",
            ]
        ),
        23,
    )
    label(36, 132, "First layer", 24, True)
    label(784, 132, "All layers from above", 24, True)
    scale = 695 / max(W, H)
    for offset in (35, 784):
        d.rectangle(
            (offset, 175, offset + W * scale, 175 + H * scale),
            fill="white",
            outline="#9baab5",
            width=2,
        )
    x = y = None
    layer = 0
    typ = ""
    small = 1000
    support = 0
    part_layers = set()
    for l in s.splitlines():
        if l.startswith(";TYPE:"):
            typ = l[6:]
        if l.startswith(";LAYER_CHANGE"):
            layer += 1
        if not layer:
            continue
        if not l.startswith(("G1 ", "G0 ")):
            continue
        v = {k: float(n) for k, n in re.findall(r"([XYE])(-?[.\d]+)", l.split(";")[0])}
        a, b = v.get("X", x), v.get("Y", y)
        if typ != "Custom" and v.get("E", 0) > 0 and (a, b) != (x, y):
            small = min(small, a, b, W - a, H - b, x, y, W - x, H - y)
            sup = typ.startswith("Support")
            if sup:
                support += v["E"]
            else:
                part_layers.add(layer)
            for offset in ([35, 784] if layer == 1 else [784]):
                d.line(
                    (
                        offset + x * scale,
                        175 + (H - y) * scale,
                        offset + a * scale,
                        175 + (H - b) * scale,
                    ),
                    fill="#ec862f" if sup else "#146470",
                    width=2,
                )
        x, y = a, b
    assert small > 0.5 and len(part_layers) > 1 and 1 in part_layers
    # Automatic supports are enabled on the deck, but its ribs rise from the bed.
    assert (support == 0) == (
        "Forks-Palm" in g.name or "Ribbed-deck" in g.name
    ), support
    assert get("printer_model") == k and get("first_layer_height") == "0.2"
    assert (
        get("fill_density") == g.parent.name[1:] + "%"
        and get("fill_pattern") == "gyroid"
    )
    assert get("layer_height") == "0.28" and all(
        get(x) == "2" for x in ["perimeters", "top_solid_layers", "bottom_solid_layers"]
    )
    assert (
        get("support_material_style") == "organic"
        and get("support_material_buildplate_only") == "1"
    )
    assert get("filament_type") == material and get("nozzle_diameter") == "0.4"
    assert get("support_material") == str(int("Forks-Palm" not in g.name))
    label(
        36,
        883,
        f"{layer} layers   /   {get('layer_height')} mm   /   {get('perimeters')} walls   /   {get('fill_density')} gyroid",
        22,
    )
    label(784, 883, "Part", 22, True, "#146470")
    label(880, 883, "Supports", 22, True, "#b35304")
    print(
        g.name,
        "margin",
        round(small, 2),
        "support mm",
        round(support),
        get("filament used [g]"),
        get("estimated printing time (normal mode)"),
    )
    out.save(g.with_suffix(".png"))


def hms(secs):
    return f"{secs//3600}h {secs//60%60:02d}m {secs%60:02d}s"


def package(k, inf):
    p = Path(k) / ("I" + inf)
    gs = [next(p.glob("*" + n + ".gcode")) for n in PLATES]
    return pack_plates(
        k,
        inf,
        gs,
        "PLA",
        "Forearm, wrist and gripper",
        OUT / f"ARC07-{k}-PLA-I{inf}.zip",
        FOREARM_NOTES,
    )


def pack_plates(k, inf, gs, material, title, zpath, notes):
    p = gs[0].parent
    lines = []
    duration = 0
    mass = 0
    for g in gs:
        s = g.read_text()

        def get(key):
            return re.search("^; " + re.escape(key) + " = (.*)$", s, re.M)[1]

        t = get("estimated printing time (normal mode)")
        duration += sum(
            int(n) * dict(h=3600, m=60, s=1)[u]
            for n, u in re.findall(r"(\d+)([hms])", t)
        )
        grams = float(get("filament used [g]"))
        mass += grams
        lines.append(f"{g.name}   {t}   {grams:.2f} g")
        assert get("printer_model") == k and get("fill_density") == inf + "%"
        with Image.open(g.with_suffix(".png")) as im:
            im.verify()
    summary = f"{k} {material}  {inf}%  {hms(duration)}  {mass:.2f} g"
    print(summary, flush=True)
    info = f"""ARC-07    {title}    |    J65-Graphite b85e296
{get('printer_settings_id')}   |   Input Shaper   |   Single tool
PrusaSlicer 2.9.2   |   Generic {material} 1.75 mm   |   0.4 mm nozzle
2 walls, {inf}% gyroid, two top and bottom layers, 0.28 mm layers after a 0.20 mm first layer.
Nozzle {get('first_layer_temperature')} C first layer, then {get('temperature')} C. Bed {get('first_layer_bed_temperature')} C first layer, then {get('bed_temperature')} C.
Estimated total for one set   {hms(duration)}   {mass:.2f} g

""" + "\n".join(lines) + notes
    r = p / "README.txt"
    r.write_text(info)
    files = [g.with_suffix(x) for g in gs for x in [".gcode", ".3mf", ".png"]] + [r]
    sha = p / "SHA256SUMS.txt"
    sha.write_text(
        "".join(
            hashlib.sha256(f.read_bytes()).hexdigest() + "  " + f.name + "\n"
            for f in files
        )
    )
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=2) as z:
        for f in files + [sha]:
            z.write(f, f.name)
    with zipfile.ZipFile(zpath) as z:
        assert len(z.namelist()) == len(files) + 1 and z.testzip() is None
        for f in files:
            assert z.read(f.name) == f.read_bytes()
    return gs


FOREARM_NOTES = """

For unpowered fit checks only. Use PETG for working spring tabs and the clip.
Do not force PLA catches or rely on them to hold a load.
Print each G-code file once for a full set of 21 pieces. The infill options and
printer models are alternatives. Use just one version of each plate. Check the
printer, nozzle type, PLA-compatible sheet and filament before starting.
Open each 3MF as a project to preserve placement. Review G-code before printing.
PNG previews show extrusion paths from above. Orange marks supports. Purge is omitted.

1. Elbow half and forearm locking sleeve. Clear all slots and windows.
2. Wrist half. Align the slopes and seat both halves 32 mm into the sleeve.
   Check both catches at each end. Retain the rear pivot tube and shaft interfaces.
3. Forks and palm, 15 pieces. Supports off by design. Inspect bridges, the upright
   roll stem and clip slots before assembly.
4. Cradle and jaws, 3 pieces. Clear the bearing seat and jaw gaps.
Plates 1, 2 and 4 use automatic organic supports from the build plate.
See Library/README.md for ARC-07 assembly and reused hardware.
Unloaded prototype only. Keep power off and check motion by hand.
"""

SOURCE = Path(__file__).resolve().parents[1] / "Print/ARC-07"
OUT = Path("assets")
PLATES = ["Forearm-1-Sleeve", "Forearm-2", "Forks-Palm", "Cradle-Jaws"]


def prepare(project, profile, target):
    # Preserve all placements and the reviewed per-plate support overrides.
    with zipfile.ZipFile(project) as src, zipfile.ZipFile(
        target, "w", zipfile.ZIP_DEFLATED
    ) as dst:
        original = settings(src.read(CONFIG).decode())
        cfg = profile.copy()
        for key in original:
            if key.startswith(("support_", "dont_support")) or key in {
                "arc_fitting",
                "binary_gcode",
                "layer_height",
                "perimeters",
                "fill_density",
                "fill_pattern",
                "top_solid_layers",
                "bottom_solid_layers",
                "top_solid_min_thickness",
                "bottom_solid_min_thickness",
                "skirts",
                "thumbnails",
            }:
                cfg[key] = original[key]
        for key in (
            "bed_shape",
            "printer_model",
            "nozzle_high_flow",
            "nozzle_diameter",
            "printer_variant",
        ):
            assert cfg[key] == original[key], key
        assert cfg["filament_type"] == "PLA" and not cfg["post_process"]
        for name in src.namelist():
            if name != CONFIG:
                dst.writestr(name, src.read(name))
        dst.writestr(
            CONFIG, "".join(f"; {key} = {value}\n" for key, value in cfg.items())
        )


def build(k):
    profile = json.loads((SOURCE / "PLA" / f"{k}.json").read_text())
    for inf in ["4", "10"]:
        dest = Path(k) / ("I" + inf)
        dest.mkdir(parents=True, exist_ok=True)
        src = SOURCE / f"ARC07-{k}-PETG-I{inf}"
        for label in PLATES:
            (original,) = src.glob(f"*-{label}.3mf")
            project = dest / original.name.replace("-PETG-", "-PLA-")
            prepare(original, profile, project)
            g = project.with_suffix(".gcode")
            subprocess.run(
                ["prusa-slicer", "--dont-arrange", "--export-gcode", "-o", g, project],
                check=True,
            )
            drawfile(g)
            shutil.copyfile(g, OUT / g.name)
        gs = package(k, inf)
        if k == "MK4S" and inf == "4":
            im = Image.new("RGB", (3040, 1860), "white")
            for i, g in enumerate(gs):
                im.paste(
                    Image.open(g.with_suffix(".png")), (i % 2 * 1520, i // 2 * 930)
                )
            im.save(OUT / "PLA-Plate-layouts.png")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Verification requires Python assertions")
    OUT.mkdir()
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(build, ["COREONE", "MK4IS", "MK4S", "XLIS"]))
    files = sorted(OUT.iterdir())
    assert len(files) == 41
    (OUT / "PLA-SHA256SUMS.txt").write_text(
        "".join(
            hashlib.sha256(f.read_bytes()).hexdigest() + "  " + f.name + "\n"
            for f in files
        )
    )
