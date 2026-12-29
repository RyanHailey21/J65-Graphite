"""Seal reviewed geometry once and assemble the current revision's evidence offline."""
import argparse
import csv
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re

from tools.parts import sources, live_links, verify, print_quantities, inventory, INDEX
from collections import Counter
from cad.drive import ACTIVE, ARC_PARTS, CHANGE, PARTS, REVISION


def affected_tests(paths):
    """Return unittest modules for iteration, or None for full offline verification."""
    groups = {
        "Library/compact.py": "parts",
        "tools/compact.py": "parts",
        "tools/encoder.py": "parts arc",
        "Library/Arm/Prototypes/electronics.py": "parts arc",
        "tools/printed_arm.py": "parts arc arm_slices build_guide",
        "tools/arm_slices.py": "arm_slices arm_lab",
        "tools/arm_lab.py": "arm_lab",
        "tools/print_status.py": "workflows arm_lab revision",
        "tools/prusa_release.py": "prusa_release",
        "tools/build_guide.py": "build_guide",
        "tools/build_storage.py": "build_storage",
        "tools/test_duty.py": "revision",
        "Controller/bench.py": "bench",
        "Controller/platformio.ini": "controller bench",
        "tests/homing.cpp": "controller",
        "tests/position.cpp": "controller",
        "tests/stage4_dashboard.py": "bench",
    }
    selected = set()
    for path in paths:
        if path in groups:
            selected.update("tests.test_"+name for name in groups[path].split())
        elif re.fullmatch(r"Controller/src/[^/]+\.(h|cpp)", path):
            selected.update(("tests.test_controller", "tests.test_bench"))
        elif re.fullmatch(r"tests/test_\w+\.py", path) and (ROOT/path).is_file():
            selected.add("tests."+Path(path).stem)
        elif path.startswith("docs/assembly/"):
            selected.add("tests.test_build_guide")
        elif (path in ("README.md", "AGENTS.md", "Print/README.md", "Library/README.md",
                       "Print/AGENTS.md", "cad/AGENTS.md")
              or re.fullmatch(r"Controller/[^/]+\.md", path)
              or path.startswith("docs/wiring/") and path.endswith((".md", ".png", ".tex", ".pdf", ".yaml"))):
            continue
        else:
            return None
    return sorted(selected)


ROOT = Path(__file__).resolve().parents[1]
SEAL = ROOT / "reports/Revision.json"
STATUS = ROOT / "Print/STATUS.md"
TESTS = ROOT / "tests/physical.csv"
OUTPUT = ROOT / "build" / f"rev-{REVISION}" / "manifest.json"
FIELDS = "revision,design_sha256,build,date,test,result,observation,evidence".split(",")


def compare_recipe(actual, saved, path="J65.json"):
    """Allow OS math-library roundoff only in regenerated floating-point values."""
    if type(actual) is type(saved):
        if isinstance(actual, dict) and actual.keys() == saved.keys():
            for key in actual:
                compare_recipe(actual[key], saved[key], f"{path}.{key}")
            return
        if isinstance(actual, list) and len(actual) == len(saved):
            for i, (left, right) in enumerate(zip(actual, saved)):
                compare_recipe(left, right, f"{path}[{i}]")
            return
        if isinstance(actual, float) and abs(actual - saved) <= 1e-12:
            return
        if actual == saved:
            return
    raise ValueError(f"Stale {path}: generated {str(actual)[:90]}, saved {str(saved)[:90]}")


def digest(path):
    data = path.read_bytes()
    if path.suffix in {".json", ".csv", ".txt", ".ini", ".md", ".py"}:
        data = data.replace(b"\r\n", b"\n")
    return sha256(data).hexdigest()


def design():
    files = [ROOT / "cad" / ("J65." + ext) for ext in ("sc", "step", "json", "csv")]
    files.extend(sources())
    files.extend((ROOT/"Library/ARC").glob("*.sc"))
    files.extend((ROOT / "Print").rglob("*.stl"))
    hashes = {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(files)}
    inputs = dict(parameters=asdict(ACTIVE), parts=PARTS, arc_parts=ARC_PARTS, files=hashes)
    identity = sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    return dict(revision=REVISION, change=CHANGE, design_sha256=identity, **inputs,
                print_log="Print/STATUS.md", physical_tests="tests/physical.csv")


def print_events(text):
    events = []
    sliced = {}
    for line in text.splitlines():
        if not line.startswith("|") or line.startswith(("| Local time", "| ---")):
            continue
        stamp, file, key, event, printer, duration, weight, state = (
            x.strip() for x in line.strip("|").split("|"))
        if not re.fullmatch("[a-f0-9]{64}", key):
            raise ValueError("Expected full G-code SHA-256")
        if event == "Sliced":
            sliced[key] = file
        elif event not in {"Sent", "Restarted"} or sliced.get(key) != file:
            raise ValueError(f"Missing matching slice for {file}")
        ids = []
        for part, copies in re.findall(r"\b([PA][0-9]{2})\b(?:-x(\d+)\b)?", file):
            count = int(copies or 1)
            if not 1 <= count <= 999:
                raise ValueError("Invalid plate quantity")
            ids.extend([part] * count)
        if not ids or set(ids) - PARTS.keys() - ARC_PARTS.keys():
            raise ValueError(f"Use hyphen-separated P or ARC A numbers in {file}")
        events.append(dict(time=stamp, file=file.strip("`"), sha256=key,
                           parts=ids, event=event, printer=printer, estimate=duration,
                           filament=weight, status=state))
    return events


def validate_row(row, identity, events):
    if set(row) != set(FIELDS) or not all(row.values()):
        raise ValueError("Missing or extra physical test fields")
    if row["revision"] != REVISION or row["design_sha256"] != identity:
        raise ValueError("Physical result belongs to a different design")
    date.fromisoformat(row["date"])
    if not re.fullmatch(REVISION + r"-[0-9]{2,}", row["build"]):
        raise ValueError("Expected a revision and build number")
    if row["result"] not in {"pass", "fail", "inconclusive"}:
        raise ValueError("Invalid result")
    if row["test"] == "print":
        completed = {e["sha256"]: e for e in events if e["event"] in {"Sent","Restarted"}
                     and e["status"].startswith("Finished")}
        keys = row["evidence"].split()
        if not set(keys) <= completed.keys():
            raise ValueError("Unconfirmed plate")
        parts = [p for key in keys for p in completed[key]["parts"] if p in PARTS]
        if row["result"] == "pass" and Counter(parts) != print_quantities():
            raise ValueError("Incomplete or duplicate production parts")
    else:
        path = (ROOT / row["evidence"]).resolve()
        if not path.is_relative_to(ROOT / "tests/data") or not path.is_file():
            raise ValueError("Provide a raw evidence file under tests/data/")
        if not path.stat().st_size:
            raise ValueError("Empty evidence file")
        row["evidence_sha256"] = digest(path)


def encode(obj):
    return json.dumps(obj, indent=2, sort_keys=True) + "\n"


def pack_cost(required, quotes):
    """One joint, whole packs. Rows with a common offer share a mixed pack."""
    offers = {}
    missing = set(required)
    for row in quotes:
        item, offer = row["file"], row["offer"]
        if item not in missing or not offer or not row["source"]:
            raise ValueError(f"Duplicate, unknown or incomplete quote for {item}")
        missing.remove(item)
        size, price = int(row["units_in_pack"]), Decimal(row["pack_usd"])
        stamp = date.fromisoformat(row["quoted_on"]).isoformat()
        if size <= 0 or not price.is_finite() or price <= 0:
            raise ValueError(f"Invalid pack for {item}")
        terms = (price, stamp, row["source"])
        previous, count = offers.get(offer, (terms, 0))
        if terms != previous:
            raise ValueError(f"Inconsistent terms for {offer}")
        offers[offer] = (terms, max(count, (required[item] + size - 1) // size))
    total = sum(terms[0] * count for terms, count in offers.values())
    return dict(unpriced=sorted(missing), quoted_hardware_usd=None if missing else str(total),
                packs={key: dict(count=count, quoted_on=terms[1]) for key, (terms, count) in offers.items()})


def joint_metrics():
    """Use the verified assembly quantities and one consistent PETG study."""
    if INDEX.read_text(encoding="utf8") != inventory():
        raise ValueError("Stale parts inventory")
    with INDEX.open(encoding="utf8", newline="") as f:
        hardware = {name: int(qty) for name, qty, kind in list(csv.reader(f))[1:]
                    if kind == "Hardware envelope"}
    qty = print_quantities()
    with (ROOT/"reports/Fit-slices.csv").open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    grams = {r["part"]: Decimal(r["g"]) for r in rows}
    if len(grams) != len(rows) or grams.keys() != qty.keys() or any(
            not g.is_finite() or g <= 0 for g in grams.values()):
        raise ValueError("Expected one positive PETG fit estimate per part")
    supplied = {"Motor-5010-360KV.sc", "Encoder-AS5600.sc"}
    required = {k: v for k, v in hardware.items() if k not in supplied}
    with (ROOT/"reports/Pack-prices.csv").open(encoding="utf8", newline="") as f:
        cost = pack_cost(required, csv.DictReader(f))
    return dict(cots_types=len(hardware), cots_units=sum(hardware.values()),
                supplied=sorted(supplied & hardware.keys()), printed_units=sum(qty.values()),
                fit_petg_g=float(sum(grams[k] * n for k, n in qty.items())), **cost)


def verify_revision(status=None):
    spec = design()
    if json.loads(SEAL.read_text(encoding="utf8")) != spec:
        raise ValueError("Design differs from reviewed revision. Review the staged release first.")
    if status is None:
        status = STATUS.read_text(encoding="utf8")
    if not status.startswith(f"# J65 Rev {REVISION} ") or spec["design_sha256"] not in status:
        raise ValueError("Print log belongs to a different design")
    if status.count("<!-- end print events -->") != 1:
        raise ValueError("Missing print log marker")
    events = print_events(status)
    with TESTS.open(encoding="utf8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            raise ValueError("Physical test schema changed")
        results = list(reader)
    for row in results:
        validate_row(row, spec["design_sha256"], events)
    paths = [TESTS, *sorted((ROOT/"Print").glob("*.ini")),
             *sorted((ROOT/"reports").glob("*.csv")), *sorted((ROOT/"reports").glob("*.txt")),
             ROOT/"reports/Motion.json", ROOT/"reports/measure.json"]
    report = dict(**spec, events=events, results=results, joint=joint_metrics(),
                  evidence={p.relative_to(ROOT).as_posix(): digest(p) for p in paths})
    report["evidence"]["Print/STATUS.md"] = sha256(status.encode("utf8")).hexdigest()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(encode(report), encoding="utf8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seal", action="store_true", help="Freeze reviewed files under a new revision")
    parser.add_argument("--record", nargs=6, metavar=("BUILD","DATE","TEST","RESULT","OBSERVATION","FILE"))
    args = parser.parse_args()
    if args.seal and args.record:
        parser.error("Seal the revision before recording results")
    if args.seal:
        verify()
        live_links()
        spec = design()
        if SEAL.exists():
            previous = json.loads(SEAL.read_text(encoding="utf8"))
            if previous["revision"] == REVISION and previous != spec:
                parser.error("Increment REVISION for a changed design")
        SEAL.write_text(encode(spec), encoding="utf8")
        print(spec["design_sha256"])
        return
    report = verify_revision()
    if args.record:
        values = [REVISION, report["design_sha256"], *args.record]
        row = dict(zip(FIELDS, values))
        validate_row(row, report["design_sha256"], report["events"])
        if row not in report["results"]:
            with TESTS.open("a", newline="", encoding="utf8") as f:
                csv.writer(f, lineterminator="\n").writerow(values)
            verify_revision()
    print(OUTPUT)


if __name__ == "__main__":
    main()
