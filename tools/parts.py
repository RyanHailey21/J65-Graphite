"""Verify the native library, the assembly's external links and the unit inventory."""
from collections import Counter
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))
from tools.solidcraft_cli import solidcraft_cli
from cad.drive import LIBRARY, PRINTED, REVISION
from cad.make import assembly

MODEL = ROOT / "cad/J65.sc"
INDEX = ROOT / "reports/Parts.csv"
# Count each purchased module once, even when its halves move independently.
MODULES = ("Motor-5010-360KV.sc", "Bearing-6005ZZ.sc")


def document(path):
    with ZipFile(path) as archive:
        return json.loads(archive.read("document.json"))


def placements(*, slotted=False, compact=False):
    return [c["params"] for c in assembly(slotted=slotted, compact=compact) if c["command"] == "component.insert_design"]


def print_quantities():
    counts = Counter(p["name"] for p in placements())
    return {key: counts[name] for key, name in PRINTED.items()}


def sources(*, slotted=False):
    paths = {ROOT / "cad" / p["path"] for p in placements(slotted=slotted)}
    # Keep the stock module links intact even with a different rotor in the preview.
    paths.update(LIBRARY / link["path"] for m in MODULES for link in document(LIBRARY/m)["links"].values())
    return sorted({p.resolve() for p in paths} | {LIBRARY / m for m in MODULES})


def inventory():
    counts = Counter((ROOT/"cad"/p["path"]).resolve() for p in placements())
    for name in MODULES:
        module = LIBRARY/name
        halves = [module.parent/link["path"] for link in document(module)["links"].values()]
        if len(set(halves)) != 2 or not counts[halves[0]] or counts[halves[0]] != counts[halves[1]]:
            raise ValueError(f"Unmatched components for {name}")
        counts[module] = counts[halves[0]]
        for path in halves:
            del counts[path]
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["SolidCraft file", "Qty per joint", "Representation"])
    for path, qty in sorted(counts.items()):
        kind = "Printed part" if path.stem in PRINTED.values() else "Hardware envelope"
        writer.writerow([path.relative_to(LIBRARY).as_posix(), qty, kind])
    return out.getvalue()


def verify(model=MODEL, *, slotted=False, compact=False):
    """Match every link, parent, transform and shank configuration to the layout."""
    saved = document(model)
    links = {int(k): v for k,v in saved["links"].items()}
    expected = placements(slotted=slotted, compact=compact)
    if len(links) != len({(p["path"], json.dumps(p.get("parameters"), sort_keys=True)) for p in expected}):
        raise ValueError("A library definition is missing or duplicated")
    features = {f["id"] for f in saved["features"] if f["type"] == "import"}
    if len(saved["features"]) != len(links) or features != {v["feature"] for v in links.values()}:
        raise ValueError("Assembly must contain linked imports only")
    parents = {c["id"]: c["name"] for c in saved["components"]}
    actual = [o for o in saved["occurrences"] if o["component"] in links]
    if len(actual) != len(expected):
        raise ValueError("Wrong number of linked placements")
    for occurrence, p in zip(actual, expected):
        link = links[occurrence["component"]]
        path = link["path"].replace(chr(92), "/")
        if (path != p["path"] or not (model.parent/path).is_file()
                or parents[occurrence["parent"]] != p["parent"]
                or link.get("parameters") != p.get("parameters")):
            raise ValueError(f"Wrong source, fit or motion group for {occurrence['name']}")
        sign = -1 if p.get("angle") == "180 deg" else 1
        # SolidCraft serializes matrices by column.
        for i, row in enumerate(list(zip(*occurrence["transform"]))[:3]):
            target = [0, 0, 0, p["translate"][i]]
            target[i] = 1 if i == 0 else sign
            if any(abs(a-b) > 1e-7 for a,b in zip(row, target)):
                raise ValueError(f"Wrong placement for {occurrence['name']}")
    return len(links), len(actual)


def live_links(model=MODEL):
    """Ask SolidCraft to check its own content fingerprints, including nested sources."""
    cli = solidcraft_cli()
    for path in [model, *(model.parent.parent/"Library"/name for name in MODULES)]:
        with tempfile.TemporaryDirectory() as tmp:
            result = Path(tmp)/"links.json"
            subprocess.run([cli, "run", "-", "--in", path.resolve(), "--results", "--json-out", result],
                           input='{"commands":[{"command":"component.links"}]}',
                           text=True, check=True, stdout=subprocess.DEVNULL, cwd=tmp)
            links = json.loads(result.read_bytes())[0]["links"]
            if len(links) != len(document(path)["links"]):
                raise ValueError(f"Incomplete link inspection for {path.name}")
            for link in links:
                if not link["found"] or link["changed"]:
                    raise ValueError(f"Missing or stale SolidCraft link: {link['path']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Refresh the inventory after a reviewed rebuild")
    parser.add_argument("--package", action="store_true", help="Bundle the linked assembly for sharing")
    args = parser.parse_args()
    definitions, occurrences = verify()
    live_links()
    if args.refresh:
        INDEX.write_text(inventory(), encoding="utf8")
    elif inventory() != INDEX.read_text(encoding="utf8"):
        sys.exit("Stale parts inventory")
    if args.package:
        package = ROOT / "build" / f"J65-Rev{REVISION}-linked.zip"
        package.parent.mkdir(exist_ok=True)
        with ZipFile(package, "w", ZIP_DEFLATED) as archive:
            for path in [MODEL, INDEX, *sources()]:
                archive.write(path, path.relative_to(ROOT))
        with tempfile.TemporaryDirectory() as tmp:
            with ZipFile(package) as archive:
                archive.extractall(tmp)
            copy = Path(tmp) / MODEL.relative_to(ROOT)
            verify(copy)
            live_links(copy)
        print(package)
    print(f"PASS  {definitions} linked definitions, {occurrences} placements")
