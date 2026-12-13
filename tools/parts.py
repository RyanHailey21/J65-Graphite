"""Build insertable SolidCraft parts from the native catalog and reviewed J65 recipe."""
from collections import defaultdict
from hashlib import sha256
import csv
import io
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))
from cad.drive import ACTIVE, PARTS, REVISION

LIBRARY = ROOT / "Library"
INDEX = ROOT / "reports/Parts.csv"


def catalog(recipe):
    """Count purchased units, not individual solids in a bearing or motor."""
    groups = defaultdict(list)
    for c in recipe:
        p = c["params"]
        name = p.get("body_name")
        if not name:
            continue
        key = name.split()[0]
        if key in PARTS:
            item = f"J65-Rev{REVISION}-{key}-{PARTS[key]}"
        elif "screw" in name.split():
            item = f"M3x{p['height']}-socket-head"
        elif name.startswith("Track dowel "):
            item = f"Dowel-{2*ACTIVE.track_radius:g}x{ACTIVE.track_length}"
        elif name.startswith("Follower axle "):
            item = f"Dowel-{p['diameter']}x{p['height']}"
        elif key in ("625ZZ", "6005"):
            item = "Bearing-625ZZ" if key == "625ZZ" else "Bearing-6005ZZ"
        elif name in {"5010 stator", "5010 bell", "Rotor shaft", "Rear shaft end"}:
            item = "Motor-5010-360KV"
        elif name in {"Motor PCB", "Motor AS5600"}:
            item = "Encoder-AS5600"
        elif name == "Motor magnet":
            item = f"Magnet-{p['diameter']}x{p['height']}"
        else:
            raise ValueError(f"Uncatalogued body {name}")
        groups[item].append(name)

    for item, names in sorted(groups.items()):
        qty = len(names)
        source = "J65 envelope"
        if item.startswith("M3x"):
            length = int(item.split("-")[0][3:])
            source = "ISO 4762"
            spec = dict(family="socket_head_cap_screw", size="M3", length=length)
        elif item.startswith("Dowel-"):
            dia, length = item[6:].split("x")
            source = "ISO 8734"
            spec = dict(family="dowel_pin", size=dia, length=int(length))
        elif item == "Bearing-625ZZ":
            source = "ISO 15 envelope"
            spec = dict(family="bearing", size="625")
        elif item == "Bearing-6005ZZ":
            if qty % 2:
                raise ValueError("Unpaired 6005 race")
            qty //= 2
            spec = ["6005 crank inner", "6005 crank outer"]
        else:
            qty, spec = 1, names
            if item.startswith("J65-"):
                source = "J65 printed part"
        yield item, qty, source, spec


def isolate(recipe, names):
    """Keep only a part's construction operations, sketches, finishes and materials."""
    selected = set(names)
    printed = any(name.split()[0] in PARTS for name in selected)
    sketch = []
    used = {c["params"]["material"] for c in recipe if c["command"] == "material.assign"
            and selected.intersection(c["params"]["bodies"])}
    for c in recipe:
        op, p = c["command"], c["params"]
        if op.startswith("sketch."):
            sketch.append(c)
        elif op.startswith("solid."):
            targets = p.get("targets", [p.get("body_name", p.get("body"))])
            if selected.intersection(targets):
                if not selected.issuperset(targets):
                    raise ValueError("Feature spans multiple parts")
                yield from sketch
                yield c
            sketch = []
        elif (op == "parameters.import" and printed) or (op == "material.create" and p["name"] in used):
            yield c
        elif op in ("appearance.assign", "material.assign"):
            if "bodies" in p:
                keep = [n for n in p["bodies"] if n in selected]
                if keep:
                    yield dict(command=op, params=dict(p, bodies=keep))
            elif p.get("body") in selected:
                yield c
    if sketch:
        raise ValueError("Unconsumed sketch")


def inventory(items):
    text = io.StringIO()
    w = csv.writer(text, lineterminator="\n")
    w.writerow(["SolidCraft file", "Qty per joint", "Geometry source"])
    for item, qty, source, _ in items:
        w.writerow([item + ".sc", qty, source])
    return text.getvalue()


def recipe():
    return json.loads((ROOT / "cad/J65.json").read_bytes())["commands"]


def validate(bodies, spec, reference):
    if not bodies or not all(b["closed"] for b in bodies):
        raise ValueError("No closed solid")
    if isinstance(spec, list):
        if {b["name"] for b in bodies} != set(spec):
            raise ValueError("Body inventory mismatch")
        for b in bodies:
            base = reference[b["name"]]
            if b["material"] != base["material"] or not math.isclose(
                    b["volume_mm3"], base["volume_mm3"], rel_tol=1e-7):
                raise ValueError(f"Material or volume mismatch: {b['name']}")
    else:
        box = bodies[0]["bbox"]
        dims = [round(a-b, 5) for a, b in zip(box["max"], box["min"])]
        if spec["family"] == "bearing":
            expected = [16, 16, 5]
        elif spec["family"] == "dowel_pin":
            expected = [float(spec["size"])] * 2 + [spec["length"]]
        else:
            expected = [5.5, 5.5, spec["length"] + 3]
        if len(bodies) != 1 or dims != expected or bodies[0]["material"] != "Steel":
            raise ValueError(f"Unexpected stock part: {spec}, {dims}")


def instructions(commands, item, spec):
    if isinstance(spec, list):
        return list(isolate(commands, spec))
    return [dict(command="parts.insert", params=dict(spec, material="Steel",
                 point=[0,0,0], direction=[0,0,1], name=item))]


def signature(steps):
    return sha256(json.dumps(steps, sort_keys=True).encode()).hexdigest()


def main():
    commands = recipe()
    items = list(catalog(commands))
    reference = {b["name"]: b for b in json.loads((ROOT/"reports/measure.json").read_bytes())["bodies"]}
    LIBRARY.mkdir(exist_ok=True)
    cache = LIBRARY/".generated.json"
    records = json.loads(cache.read_bytes()) if cache.exists() else {}
    new = []
    for item, _, _, spec in items:
        dest = LIBRARY/(item+".sc")
        steps = instructions(commands, item, spec)
        if dest.exists():
            if records.get(item) != [signature(steps), sha256(dest.read_bytes()).hexdigest()]:
                sys.exit(f"Preserving changed or unmanaged {dest}. Review it before regenerating.")
        else:
            new.append((dest, spec, steps))
    if new:
        cli = shutil.which("solidcraft-cli") or Path(os.getenv("LOCALAPPDATA", "")) / "Programs/SolidCraft/solidcraft-cli.exe"
        if not Path(cli).is_file():
            sys.exit("SolidCraft CLI is required to generate missing parts")
        with tempfile.TemporaryDirectory(dir=LIBRARY) as tmp:
            stage = Path(tmp)
            for dest, spec, steps in new:
                subprocess.run([cli, "run", "-", "--save", dest.name, "--json-out", "report.json"],
                               cwd=stage, input=json.dumps(dict(commands=steps)), text=True, check=True)
                validate(json.loads((stage/"report.json").read_bytes())["bodies"], spec, reference)
                records[dest.stem] = [signature(steps), sha256((stage/dest.name).read_bytes()).hexdigest()]
            for dest, _, _ in new:
                with dest.open("xb") as f:
                    f.write((stage/dest.name).read_bytes())
            cache.write_text(json.dumps(records, indent=2, sort_keys=True)+"\n", encoding="utf8")
    INDEX.write_text(inventory(items), encoding="utf8")
    print(f"{len(items)} parts in {LIBRARY}, {len(new)} generated")


if __name__ == "__main__":
    main()
