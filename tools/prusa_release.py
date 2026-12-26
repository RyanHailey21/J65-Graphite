"""Build complete print sets from revision-specific reviewed Prusa groups."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import urllib.request
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

if __package__:
    from .print_metrics import digest, duration, print_seconds
else:
    from print_metrics import digest, duration, print_seconds

ROOT = Path(__file__).resolve().parents[1] / "Print"
REPO = "RyanHailey21/J65-Graphite"


def load_plan(revision, root=ROOT):
    if not re.fullmatch(r"[A-Z][A-Z0-9]*-[A-Z0-9]+", revision):
        raise ValueError("Enter a registered revision such as ARC-07")
    folder = root / revision
    if not (folder / "prusa.json").is_file():
        raise ValueError(f"No reviewed Prusa configuration for {revision}")
    plan = json.loads((folder / "prusa.json").read_text())
    groups = plan["groups"]
    plates = [p for parts in groups.values() for p in parts]
    if (
        not plates
        or not all(groups.values())
        or len(set(plates)) != len(plates)
        or not all(
            re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", n) for n in [*groups, *plates]
        )
        or plan["pieces"] < len(plates)
        or not re.fullmatch("[0-9a-f]{40}", plan["commit"])
        or not re.fullmatch("[A-Za-z0-9][A-Za-z0-9._-]*", plan["tag"])
        or not isinstance(plan["release_id"], int)
        or plan["release_id"] <= 0
    ):
        raise ValueError("Invalid release identity or duplicate/invalid plate names")
    plan.update(folder=folder, revision=revision, prefix=revision.replace("-", ""))
    return plan


def hashes(plan, paths):
    result = {}
    for name in paths:
        path = (plan["folder"] / name).resolve()
        if not path.is_relative_to(plan["folder"].resolve()):
            raise ValueError("Manifest outside revision")
        for line in path.read_text().splitlines():
            sha, filename = line.split("  ", 1)
            if (
                filename in result
                or not re.fullmatch("[0-9a-f]{64}", sha)
                or Path(filename).name != filename
            ):
                raise ValueError(f"Invalid checksum entry {filename}")
            result[filename] = sha
    return result


PRINTERS = {
    "COREONE": "CORE One high-flow",
    "MK4IS": "MK4 Input Shaper standard",
    "MK4S": "MK4S high-flow",
    "XLIS": "XL single-tool Input Shaper standard",
}
OPTIONS = [(m, i) for m in ("PETG", "PLA") for i in (4, 10)]


def pack(plan, src, dest, original, printer, material, infill):
    prefix = plan["prefix"]
    plates_count = sum(len(v) for v in plan["groups"].values())
    count = "Seven" if plates_count == 7 else str(plates_count)
    notes = "\n".join(plan["notes"])
    nozzle = "HF04" if printer in ("COREONE", "MK4S") else "04"
    variant = f"{printer}-{material}-I{infill}"
    files = {}
    grams = seconds = 0
    checklist = []
    for group, plates in plan["groups"].items():
        group = "" if group == "default" else group + "-"
        source = src / f"{prefix}-{group}{variant}.zip"
        if digest(source) != original[source.name]:
            raise ValueError(f"Source digest mismatch for {source}")
        with ZipFile(source) as z:
            for plate in plates:
                stem = f"{prefix}-{printer}-{nozzle}-{material}-I{infill}-{plate}"
                for ext in (".gcode", ".3mf", ".png"):
                    name = stem + ext
                    files[name] = z.read(name)
                name = stem + ".gcode"
                data = files[name]
                if hashlib.sha256(data).hexdigest() != original[name]:
                    raise ValueError(f"Released G-code mismatch for {name}")
                model = {"MK4IS": "MK4", "XLIS": "XL"}.get(printer, printer)
                if not re.search(
                    rf'^M862\.3 P "{model}"(?: |$)'.encode(), data, re.M
                ) or not re.search(
                    rf"^M862\.1 P0\.4 A0 F{int(nozzle=='HF04')}(?: |$)".encode(),
                    data,
                    re.M,
                ):
                    raise ValueError(f"Printer or nozzle check mismatch for {name}")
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
                estimate = re.search(
                    rb"(?m)^; estimated printing time \(normal mode\) = ([^\r\n]+)", data
                )
                if not estimate:
                    raise ValueError(f"{name} missing print duration")
                t = estimate[1].decode()
                seconds += print_seconds(t)
                g = float(re.search(rb"; filament used \[g\] = ([0-9.]+)", data)[1])
                grams += g
                checklist.append(f"[ ] {plate:<25} {t:>14}  {g:6.2f} g")
    if len(files) != 3 * plates_count:
        raise ValueError("Expected distinct plate sets")
    elapsed = duration(seconds)
    readme = (
        f"""{plan['revision']}   Complete print set   |   {PRINTERS[printer]} ({printer})
0.4 mm nozzle   |   Generic {material}   |   2 walls   |   {infill}% gyroid
{count} plates, {plan['pieces']} printed pieces   |   {elapsed}   |   {grams:.2f} g

Print each G-code file once. The matching 3MF projects are editable alternatives.
Check the printer, nozzle flow, filament, build sheet and preview before printing.
Times exclude plate changes. Open 3MF files as projects to retain settings.

"""
        + "\n".join(checklist)
        + f"""

{notes}
https://github.com/{REPO}/blob/{plan['tag']}/{plan['guide']}
"""
    )
    files["README.txt"] = readme.encode()
    files["SHA256SUMS.txt"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in files.items()
    ).encode()
    out = dest / f"{prefix}-Complete-{variant}.zip"
    with ZipFile(out, "x") as z:
        for name, data in files.items():
            z.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED, compresslevel=3)
    print(out.name, elapsed, round(grams, 2), flush=True)
    return (
        f"| {PRINTERS[printer]} | {material} | {infill}% | {elapsed} | {grams:.2f} g |"
    )


def build_sets(plan, src, dest, printers, options):
    original = hashes(plan, plan["sources"])
    dest.mkdir(parents=True, exist_ok=False)
    rows = []
    for printer in printers:
        for material, infill in options:
            rows.append(pack(plan, src, dest, original, printer, material, infill))
    sums = "".join(f"{digest(p)}  {p.name}\n" for p in sorted(dest.glob("*.zip")))
    (dest / "Complete-SHA256SUMS.txt").write_bytes(sums.encode("utf-8"))
    return rows


def select(inputs):
    printers = [k for k in PRINTERS if inputs.get(k.lower()) is True]
    options = [
        (m, i)
        for m, i in OPTIONS
        if inputs["material"] in ("Both", m) and inputs["infill"] in ("Both", str(i))
    ]
    if not printers or not options:
        raise ValueError("Select at least one printer and valid material and infill")
    return printers, options


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPO}/{path}"]))


def inventory(plan):
    rid = plan["release_id"]
    r = api(f"releases/{rid}")
    if (
        r["id"] != rid
        or r["tag_name"] != plan["tag"]
        or not (r["draft"] or r["prerelease"])
        or r.get("immutable")
    ):
        raise ValueError("Expected the registered mutable draft or prerelease")
    tag = f"tags/{plan['tag']}"
    refs = api(f"git/matching-refs/{tag}")
    commit = next(
        (ref["object"]["sha"] for ref in refs if ref["ref"] == f"refs/{tag}"), None
    )
    if commit is None and r["draft"]:
        if r["target_commitish"] != plan["commit"]:
            raise ValueError("Draft target does not match the registered commit")
    elif commit != plan["commit"]:
        raise ValueError("Release tag is missing or has moved")
    assets = {}
    page = 1
    while True:
        items = api(f"releases/{rid}/assets?per_page=100&page={page}")
        for item in items:
            if item["name"] in assets or item["state"] != "uploaded":
                raise ValueError("Duplicate or incomplete release asset")
            assets[item["name"]] = item
        if len(items) < 100:
            return assets
        page += 1


def download(plan, src, printers, options):
    assets = inventory(plan)
    expected = hashes(plan, plan["sources"])
    src.mkdir(parents=True)
    for printer in printers:
        for mat, inf in options:
            for group in plan["groups"]:
                label = "" if group == "default" else group + "-"
                name = f"{plan['prefix']}-{label}{printer}-{mat}-I{inf}.zip"
                item = assets.get(name)
                if not item or item.get("digest") != "sha256:" + expected[name]:
                    raise ValueError(f"Missing or unverified source {name}")
                with (src / name).open("xb") as output:
                    subprocess.run(
                        [
                            "gh",
                            "api",
                            "-H",
                            "Accept: application/octet-stream",
                            f"repos/{REPO}/releases/assets/{item['id']}",
                        ],
                        stdout=output,
                        check=True,
                    )


def approved(plan, folder, printers, options):
    # A subset never replaces the release-wide checksum file.
    manifest = "Complete-SHA256SUMS.txt"
    path = Path("Complete") / manifest
    reviewed = hashes(plan, [path])
    names = {
        f"{plan['prefix']}-Complete-{p}-{m}-I{i}.zip"
        for p in printers
        for m, i in options
    }
    if {p.name for p in folder.iterdir()} != names | {manifest}:
        raise ValueError("Unexpected package inventory")
    expected = {}
    for name in sorted(names):
        file = folder / name
        if file.is_symlink() or digest(file) != reviewed.get(name):
            raise ValueError(f"Missing approval or digest mismatch for {name}")
        expected[name] = reviewed[name]
    sums = "".join(f"{sha}  {name}\n" for name, sha in expected.items())
    if (folder / manifest).read_bytes() != sums.encode():
        raise ValueError("Invalid package checksums")
    if names == reviewed.keys() and len(names) == len(PRINTERS) * len(OPTIONS):
        if digest(plan["folder"] / path) != digest(folder / manifest):
            raise ValueError("Approved manifest must be sorted and LF terminated")
        expected[manifest] = digest(folder / manifest)
    return expected


def missing(assets, expected):
    for name, sha in expected.items():
        if name in assets and assets[name].get("digest") != "sha256:" + sha:
            raise ValueError(f"Will not overwrite {name}")
    return [name for name in expected if name not in assets]


def append(plan, folder, printers, options):
    expected = approved(plan, folder, printers, options)
    for name in missing(inventory(plan), expected):
        request = urllib.request.Request(
            f"https://uploads.github.com/repos/{REPO}/releases/{plan['release_id']}/assets?name={name}",
            data=(folder / name).read_bytes(),
            headers={
                "Authorization": "Bearer " + os.environ["GH_TOKEN"],
                "Content-Type": "application/octet-stream",
            },
        )
        with urllib.request.urlopen(request, timeout=240) as response:
            item = json.load(response)
        if item["name"] != name or item.get("digest") != "sha256:" + expected[name]:
            raise ValueError(f"Unexpected upload result for {name}")
        print("Verified upload", name)
    if missing(inventory(plan), expected):
        raise ValueError("Incomplete upload")
    print("All selected assets verified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["review", "append"])
    args = parser.parse_args()
    inputs = json.loads(os.environ["PRINT_INPUTS"])
    plan = load_plan(inputs["revision"])
    printers, options = select(inputs)
    src = Path("build/prusa-groups")
    dest = Path("build/prusa-sets")
    if args.mode == "review":
        download(plan, src, printers, options)
        rows = build_sets(plan, src, dest, printers, options)
        if os.getenv("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
                print(f"## {plan['revision']} · {len(rows)} complete sets", file=f)
                print(
                    "Download the review artifact and choose one ZIP. Times exclude plate changes.\n",
                    file=f,
                )
                print(
                    "| Printer | Material | Infill | Time | Filament |\n|---|---|---|---|---|",
                    file=f,
                )
                print(*rows, sep="\n", file=f)
    else:
        if (
            inputs.get("append") is not True
            or os.getenv("GITHUB_REF") != "refs/heads/main"
            or os.getenv("GITHUB_REPOSITORY") != REPO
            or os.getenv("GITHUB_EVENT_NAME") != "workflow_dispatch"
        ):
            raise ValueError("Append requires an explicit dispatch from main")
        append(plan, dest, printers, options)


if __name__ == "__main__":
    main()
