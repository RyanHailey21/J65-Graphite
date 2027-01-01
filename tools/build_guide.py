# /// script
# requires-python = ">=3.11"
# dependencies = ["PyYAML", "typst", "Pillow"]
# ///
"""Build offline assembly instructions from a saved SolidCraft design and a YAML recipe."""

import argparse
import base64
import csv
import hashlib
import json
import math
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from fnmatch import fnmatchcase
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ASSETS = ROOT / "docs/assembly"
if not __package__:
    sys.path.insert(0, str(ROOT))
from tools.solidcraft_cli import solidcraft_cli

NEW = "#f39a35"
CONTEXT = "#adbfce"
STOCK = "Off-the-shelf"
ROUTES = {"Printed", "Fit print", "Custom", "Kit", STOCK}
HARDWARE_ROWS = 34


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def key(*objects):
    return hashlib.sha256(json.dumps(objects, sort_keys=True).encode()).hexdigest()


def command(op, **kw):
    return {"command": op, "params": kw}


def invoke(args, data=None):
    run = subprocess.run(
        [solidcraft_cli(), *args],
        input=data,
        capture_output=True,
        encoding="utf-8",
        timeout=240,
        check=False,
    )
    if run.returncode:
        raise RuntimeError((run.stderr or run.stdout)[-1600:])
    return run.stdout


def inspect(model, out, watch_links=None):
    report = out / "assembly.json"
    script = [
        command("component.list", compact=True, bodies=True),
        command("component.links"),
        command("assembly.bom", group_by=["definition"]),
    ]
    invoke(
        ["run", "-", "--in", model, "--quiet", "--results", "--json-out", report],
        json.dumps({"commands": script}),
    )
    tree, links, bom = json.loads(report.read_bytes())
    if watch_links is not None:
        watch_links(Path(item["file"]) for item in links["links"] if item.get("file"))
    if tree.get("pending_moves"):
        raise ValueError("Save or discard pending placements before illustrating")
    for item in links["links"]:
        if not item["found"] or item["changed"]:
            raise ValueError(f"Resolve stale SolidCraft link: {item['path']}")
    return tree, links, bom


def inventory(metadata, modules):
    """Expand the occurrence tree, stopping at the named prebuilt modules."""
    tree, links, bom = metadata
    files = {r["component"]: r["file"] for r in links["links"]}
    rows = {cid: r for r in bom["rows"] for cid in r["components"]}
    parts = {part["id"]: part for part in tree["components"]}
    placements = {
        o["id"]: (part, o) for part in parts.values() for o in part["occurrences"]
    }
    found = []

    def walk(parent, ids, prefix):
        for child in parent["children"]:
            part, occ = placements[child]
            path = ids + [child]
            name = "/".join([*prefix, part["name"]])
            if name in modules or part["bodies"]:
                if part["children"] and name not in modules:
                    raise ValueError(f"Declare mixed assembly {name} as a module")
                row = rows.get(part["id"], {})
                if name not in modules and not row:
                    raise ValueError(f"Missing native BOM entry for {name}")
                found.append(
                    {
                        "path": path,
                        "name": name,
                        "occurrence": occ["name"],
                        "origin": tuple(occ["transform"][-1][:3]) if "transform" in occ else (0, 0, 0),
                        "bodies": part["bodies"],
                        "definition": part["id"],
                        "source": files.get(part["id"]),
                        "material": row.get("material", ""),
                        "number": row.get("part_number", ""),
                    }
                )
            else:
                walk(part, path, [*prefix, part["name"]])

    walk(parts[0], [], [])
    if not found or set(modules) - {p["name"] for p in found}:
        raise ValueError("Empty assembly or missing module")
    return found


def drive_inventory(rows):
    """Join split moving bodies into physical units using the library links."""
    from collections import Counter
    from tools.parts import MODULES, INDEX, document

    def origin(part):
        # Moving parents can introduce roundoff at the same nominal seat.
        return tuple(round(v, 5) for v in part["origin"])

    for file in MODULES:
        module = ROOT / "Library" / file
        a, b = [Path(link["path"]).name for link in document(module)["links"].values()]
        halves = [r for r in rows if Path(r["source"]).name in (a, b)]
        rows = [r for r in rows if Path(r["source"]).name not in (a, b)]
        left = [r for r in halves if Path(r["source"]).name == a]
        right = {origin(r): r for r in halves if Path(r["source"]).name == b}
        if len(left) != len(right) or len(halves) != 2 * len(right):
            raise ValueError(f"Unmatched halves of {file}")
        for first in left:
            other = right.pop(origin(first), None)
            if not other:
                raise ValueError(f"Unmatched halves of {file} at {first['origin']}")
            rows.append(dict(first, name=module.stem, source=str(module),
                             mate=other["path"], bodies=first["bodies"] + other["bodies"]))
    with INDEX.open(encoding="utf-8-sig") as f:
        expected = {r["SolidCraft file"]: int(r["Qty per joint"]) for r in csv.DictReader(f)}
    if Counter(Path(r["source"]).name for r in rows) != expected:
        raise ValueError("Drive does not match the per-joint parts register")
    return rows


def sourcing(recipe, placements):
    """Match one catalog record per definition, including repeated placements."""
    entries = {}
    for name, route, spec, *extra in recipe.get("catalog", []):
        if (
            name in entries
            or route not in ROUTES
            or not isinstance(spec, str)
            or not spec.strip()
            or len(extra) > 1
            or (extra and (route != STOCK or not isinstance(extra[0], str)))
        ):
            raise ValueError(f"Invalid or duplicate catalog record for {name}")
        entries[name] = (route, spec, extra[0] if extra else "")
    used = {}
    for p in placements:
        name = p["name"]
        key = name if name in entries else name.rsplit("/", 1)[-1]
        if key not in entries:
            raise ValueError(f"Missing catalog record for {name}")
        if used.setdefault(key, p["definition"]) != p["definition"]:
            raise ValueError(f"Ambiguous catalog record for {key}. Use full paths.")
        p["route"], p["spec"], p["note"] = entries[key]
        if (name in recipe.get("modules", [])) != (p["route"] == "Kit"):
            raise ValueError(f"Check kit designation for {name}")
    if unused := entries.keys() - used.keys():
        raise ValueError(f"Unused catalog records: {sorted(unused)}")


def hardware(pages, cards=(), *, start=1):
    """Counts are installed quantities, independent of stock on hand or pack size."""
    totals = {}
    for step, page in enumerate([*pages, *cards], start):
        for item in page["items"]:
            if item["route"] == STOCK:
                spec = " · ".join(filter(None, (item["spec"], item["note"])))
                row = totals.setdefault(spec, {"spec": spec, "qty": 0, "steps": []})
                row["qty"] += item["qty"] if "qty" in item else item.get("units", len(item["parts"])) * page.get("repeat", 1)
                if step not in row["steps"]:
                    row["steps"].append(step)
    return [
        dict(r, steps=", ".join(map(str, r["steps"])))
        for _, r in sorted(totals.items())
    ]


def setup_cards(recipe, recipe_path, pages, watch_links=None):
    """Single-page bench instructions with explicit stock outside the CAD BOM."""
    ids = {page["id"] for page in pages}
    cards = []
    for raw in recipe.get("cards", []):
        name = raw["id"]
        if name in ids or not raw["title"].strip() or not raw["section"].strip():
            raise ValueError(f"Duplicate or incomplete setup card: {name}")
        ids.add(name)
        path = (recipe_path.parent / raw["pdf"]).resolve()
        if watch_links:
            watch_links([path])
        if path.suffix.lower() != ".pdf" or not path.is_file():
            raise ValueError(f"Missing setup PDF: {path.name}")
        items = []
        for label, qty, spec, note in raw.get("stock", []):
            if type(qty) is not int or qty <= 0 or not label.strip() or not spec.strip():
                raise ValueError(f"Invalid stock in {name}")
            items.append(dict(label=label, qty=qty, spec=spec, note=note, route=STOCK))
        cards.append(dict(id=name, title=raw["title"], section=raw["section"],
                          path=path, items=items))
    validate_sections([*pages, *cards])
    return cards


def plan(recipe, metadata):
    inventory_rows = inventory(metadata, recipe.get("modules", []))
    if "drive" in recipe:
        mounts = {name + "/" + recipe["drive"]["mount"] for name in recipe["modules"]}
        inventory_rows.extend(p for p in inventory(metadata, []) if p["name"] in mounts)
    return plan_rows(recipe, inventory_rows)


def validate_sections(steps):
    sections = []
    for step in steps:
        section = step.get("section")
        if section is not None and (not sections or section != sections[-1]):
            if section in sections:
                raise ValueError(f"{step['id']}: noncontiguous section {section}")
            sections.append(section)


def plan_rows(recipe, inventory_rows):
    prior = {}
    if "drive" in recipe:
        modules = recipe["modules"]
        drives = [p for p in inventory_rows if p["name"] in modules]
        if sorted(p["name"] for p in drives) != sorted(modules):
            raise ValueError("Missing or repeated shoulder drive")
        prior["drives"] = [dict(key="A", parts=drives)]
        inventory_rows = [p for p in inventory_rows if p["name"] not in modules]
    sourcing(recipe, inventory_rows)
    pages = []
    used = {}
    validate_sections(recipe["steps"])
    for step in recipe["steps"]:
        name = step["id"]
        if name in prior or name.casefold() == "cover" or not name.isidentifier():
            raise ValueError(f"Invalid or duplicate step id {name}")
        def previous(ref):
            group, _, letter = ref.partition(".")
            if group not in prior:
                raise ValueError(f"{name}: unknown or forward reference {ref}")
            subset = [item for item in prior[group] if not letter or item["key"] == letter]
            if not subset:
                raise ValueError(f"{name}: unknown row {ref}")
            return [p for row in subset for p in row["parts"]]

        context = [p for ref in step.get("show", []) for p in previous(ref)]
        items = []
        for index, (selector, qty, label, *delta) in enumerate(step.get("add", [])):
            if len(delta) > 1 or (
                delta
                and (len(delta[0]) != 3 or not all(math.isfinite(x) for x in delta[0]))
            ):
                raise ValueError(f"{name}: invalid displacement")
            pattern, _, occurrence = selector.partition("@")
            selected = [
                p
                for p in inventory_rows
                if fnmatchcase(p["name"], pattern)
                and (not occurrence or fnmatchcase(p["occurrence"], occurrence))
            ]
            if not selected or len(selected) != qty:
                raise ValueError(
                    f"{name}: {selector} expected {qty}, found {len(selected)}"
                )
            if len({p["definition"] for p in selected}) > 1:
                raise ValueError(
                    f"{name}: split {selector} into one row per definition"
                )
            if len({(p["route"], p["spec"], p["note"]) for p in selected}) > 1:
                raise ValueError(f"{name}: split {selector} by specification")
            for p in selected:
                ident = (tuple(p["path"]), p.get("body"))
                if ident in used:
                    raise ValueError(
                        f"{name}: {selector} already used by {used[ident]}"
                    )
                used[ident] = name
            items.append(
                {
                    "key": chr(65 + index),
                    "label": label,
                    "route": selected[0]["route"],
                    "spec": selected[0]["spec"],
                    "note": selected[0]["note"],
                    "parts": selected,
                    "shift": delta[0] if delta else None,
                }
            )
        for group, label, spec, shift in step.get("move", []):
            if not group or len(shift) != 3 or not all(map(math.isfinite, shift)):
                raise ValueError(f"{name}: invalid subassembly move {group}")
            refs = [group] if isinstance(group, str) else group
            parts = [p for ref in refs for p in previous(ref)]
            items.append(dict(key=chr(65 + len(items)), label=label, spec=spec,
                              route="Built", parts=parts, shift=shift))
        if not 1 <= len(items) <= 7 or not step["do"] or not step["check"]:
            raise ValueError(f"{name}: need 1–7 rows, operations and a fit check")
        old = {b for p in context for b in p["bodies"]}
        new = {b for item in items for p in item["parts"] for b in p["bodies"]}
        if old & new:
            raise ValueError(
                f"{name}: remove repeated bodies from show to avoid false highlights: {sorted(old & new)}"
            )
        prior[name] = items
        pages.append(dict(step, items=items, context=context))
    missing = {p["name"] for p in inventory_rows if (tuple(p["path"]), p.get("body")) not in used}
    if missing:
        raise ValueError(f"Unassigned parts: {sorted(missing)}")
    return pages


def scene(step, model, exploded):
    moves = []
    cmds = []
    colors = {}
    parts = step["context"] + [p for i in step["items"] for p in i["parts"]]
    if step.get("by_body"):
        cmds.append(command("browser.visibility", visible=True, isolate=True,
                            items=[p["body"] for p in parts]))
        colors = {p["body"]: CONTEXT for p in step["context"]}
        for item in step["items"]:
            bodies = [p["body"] for p in item["parts"]]
            colors.update(dict.fromkeys(bodies, NEW))
            if exploded and item["shift"]:
                cmds.append(command("solid.move", bodies=bodies, translate=item["shift"]))
        return model, cmds, colors, step.get("view", "iso")
    cmds.append(
        command(
            "browser.visibility",
            visible=True,
            isolate=True,
            paths=[path for p in parts for path in paths(p)],
        )
    )
    for p in step["context"]:
        colors.update(dict.fromkeys(p["bodies"], CONTEXT))
        if exploded and p.get("shift"):
            moves.append({"occurrence": p["path"][-1], "translate": p["shift"]})
    for item in step["items"]:
        for p in item["parts"]:
            colors.update(dict.fromkeys(p["bodies"], NEW))
            if exploded and item["shift"]:
                shift = list(item["shift"])
                if step.get("spread"):
                    shift[2] += step["spread"] * (p["origin"][2] - min(
                        part["origin"][2] for part in item["parts"]))
                moves.extend({"occurrence": path[-1], "translate": shift} for path in paths(p))
    if moves:
        cmds.extend(
            [
                command("explode.create", name="Guide", moves=moves),
                command("explode.show", view="Guide"),
            ]
        )
    return model, cmds, colors, step.get("view", "iso")


def paths(part):
    return [part["path"], part["mate"]] if "mate" in part else [part["path"]]


def detail(step):
    """A local cut-in on an actual linked multipart design, without saving edits."""
    item = step["items"][0]["parts"][0]
    spec = step["detail"]
    return (
        Path(item["source"]),
        [
            command("solid.move", bodies=[name], translate=xyz)
            for name, xyz in spec["move"].items()
        ],
        {name: CONTEXT for name in spec["move"]} | {spec["focus"]: NEW},
        spec["camera"],
    )


def snapshot(folder, name, setup, stamp, labels=False, *, section=None):
    from PIL import Image

    model, cmds, colors, view = setup
    path = folder / (name + ".png")
    info = path.with_suffix(".json")
    fingerprint = key(stamp, model.name, cmds, colors, view, labels)
    if section:
        fingerprint = key(fingerprint, section)
    if (labels or path.is_file()) and info.is_file():
        cached = json.loads(info.read_bytes())
        if cached["id"] == fingerprint and (labels or cached["sha"] == digest(path)):
            return cached
    with tempfile.TemporaryDirectory(dir=folder) as td:
        shot = Path(td) / "image.png"
        script = Path(td) / "scene.json"
        script.write_text(json.dumps({"commands": cmds}))
        w, h = (300, 220) if name.startswith("item-") else (2100, 1540)
        args = [
            "snapshot",
            script,
            "--in",
            model,
            "--out",
            shot,
            "--width",
            str(w),
            "--height",
            str(h),
            "--no-grid",
            "--no-axes",
            "--transparent",
        ]
        args.extend(
            ["--view", view]
            if isinstance(view, str)
            else ["--camera", json.dumps(view)]
        )
        for body, color in sorted(colors.items()):
            args.extend(["--body", f"{body}:color={color}"])
        if labels:
            args.extend(["--labels", "bodies"])
        if section:
            args.extend(["--section", section])
        result = json.loads(invoke(args))
        if result.get("failed_features") or result.get("errors"):
            raise ValueError(
                f"{name}: incomplete geometry {result.get('failed_features')}"
            )
        with Image.open(shot) as im:
            box = im.getchannel("A").getbbox()
            if not box:
                raise ValueError(f"{name}: empty illustration")
            if (
                not labels
                and isinstance(view, str)
                and (min(box[:2]) == 0 or box[2] == im.width or box[3] == im.height)
            ):
                raise ValueError(f"{name}: clipped illustration {box}")
        record = {
            "id": fingerprint,
            "sha": digest(shot),
            "box": box,
            "file": path.name,
            "labels": result.get("labelled", []) + result.get("unlabelled", []),
        }
        if not labels:
            shot.replace(path)
        info.write_text(json.dumps(record))
        return record


def thumbnail(source, cache, version):
    file, body = source if isinstance(source, tuple) else (source, None)
    file = Path(file)
    cmds = []
    stamp = key(version, digest(file))
    if body:
        cmds.append(command("browser.visibility", visible=True, isolate=True, items=[body]))
        stamp = key(stamp, body)
    return snapshot(cache, "item-" + stamp[:18], (file, cmds, {}, "iso"), stamp)


def render(page, model, cache, stamp):
    name = page["id"]
    print("View", name, flush=True)
    try:
        setup = scene(page, model, True)
        hero = snapshot(cache, name, setup, stamp)
        anchors = snapshot(cache, name + "-points", setup, stamp, True)["labels"]
        if "cutaway" in page:
            spec = page["cutaway"]
            _, commands, colors, _ = scene(page, model, False)
            inset = snapshot(cache, name + "-cut", (model, commands, colors, spec["camera"]),
                             stamp, section=spec["plane"])
        elif "detail" in page:
            inset = snapshot(cache, name + "-detail", detail(page), stamp)
        elif any(i["shift"] for i in page["items"]):
            inset = snapshot(cache, name + "-seat", scene(page, model, False), stamp)
        else:
            inset = None
        return hero, anchors, inset
    except Exception as exc:
        raise RuntimeError(f"Cannot render {name}: {exc}") from exc


def drawing(cache, shot, width, height, items=(), anchors=()):
    """Preserve native pixels. Attach one letter to a visible placement per row."""
    x0, y0, x1, y1 = shot["box"]
    margin = 46 if items else 1
    scale = min((width - 2 * margin) / (x1 - x0), (height - 8) / (y1 - y0))
    dx, dy = (width - (x0 + x1) * scale) / 2, (height - (y0 + y1) * scale) / 2
    raw = base64.b64encode((cache / shot["file"]).read_bytes()).decode()
    w, h = (300, 220) if shot["file"].startswith("item-") else (2100, 1540)
    content = [
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        f'<image x="{dx}" y="{dy}" width="{w * scale}" height="{h * scale}" xlink:href="data:image/png;base64,{raw}"/>',
    ]
    points = []
    for item in items:
        options = []
        for record in anchors:
            if not record.get("pixel"):
                continue
            if not any(
                record["occurrence"][: len(path)] == path
                and ("body" not in p or p["body"] == record["body"])
                for p in item["parts"] for path in paths(p)
            ):
                continue
            x, y = record["pixel"]
            u, v = dx + x * scale, dy + y * scale
            if not 0 <= u < width or not 0 <= v < height:
                raise ValueError("Label outside of CAD image")
            options.append((u, v))
        if options:
            u, v = max(
                options,
                key=lambda t: (
                    abs(t[0] - width / 2)
                    + min((min(60, math.dist(t, p[:2])) for p in points), default=0)
                ),
            )
            points.append((u, v, item["key"]))
        else:
            raise ValueError(
                f"No visible label for {item['label']}. Change the view or displacement."
            )
    chips = []
    for left in [True, False]:
        line = sorted(
            [p for p in points if (p[0] < width / 2) == left], key=lambda p: p[1]
        )
        side = 14 if left else width - 14
        prev = -22
        for i, (u, v, letter) in enumerate(line):
            y = min(height - 16 - 36 * (len(line) - i - 1), max(prev + 36, v))
            prev = y
            bend = side + (22 if left else -22)
            pts = f"{side},{y} {bend},{y} {u},{v}"
            angle = math.degrees(math.atan2(v - y, u - bend))
            for color, stroke in [("#ffffff", 3.8), ("#102f43", 1.2)]:
                content.append(
                    f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{stroke}"/>'
                )
            content.append(
                f'<path transform="translate({u} {v}) rotate({angle})" d="M0 0 L-10 -3.6 L-8 0 L-10 3.6 Z" fill="#102f43" stroke="#fff" stroke-width="0.7"/>'
            )
            chips.append({"x": side, "y": y, "letter": letter})
    content.append("</svg>")
    return "".join(content), chips


def publish(
    recipe, pages, views, cover, cache, target, version, model_hash, template, thumbs, cards=()
):
    import typst

    stock = hardware(pages, cards)
    appendix = [
        stock[i : i + HARDWARE_ROWS] for i in range(0, len(stock), HARDWARE_ROWS)
    ]
    titles = []
    if "reducer" in recipe:
        split = len(recipe["reducer"]["steps"])
        arm_stock = hardware(pages[split:], cards, start=split + 1)
        drive_stock = hardware(pages[:split])
        appendix, titles = [], []
        for label, group in [("Arm only", arm_stock), ("Two reducers", drive_stock)]:
            for i in range(0, len(group), HARDWARE_ROWS):
                titles.append(label)
                appendix.append(group[i : i + HARDWARE_ROWS])
    bundle = {
        "title": recipe["title"],
        "subtitle": recipe["subtitle"],
        "scope": recipe["scope"],
        "edition": recipe["edition"],
        "hash": model_hash[:10],
        "pages": [],
        "hardware": appendix,
        "hardware_titles": titles,
        "notes": recipe.get("hardware_notes", ""),
    }
    with tempfile.TemporaryDirectory(dir=target) as td:
        work = Path(td)

        def art(name, shot, w, h, *extra):
            svg, chips = drawing(cache, shot, w, h, *extra)
            (work / name).write_text(svg, encoding="utf-8")
            return chips

        art("cover.svg", cover, 476, 424)
        for img in thumbs.values():
            art(img["file"] + ".svg", img, 32, 30)
        trace = []
        with (work / "hardware.csv").open(
            "w", newline="", encoding="utf-8-sig"
        ) as dest:
            writer = csv.writer(dest)
            header = ["Off-the-shelf specification (mm)", "Quantity", "Steps"]
            if titles:
                header.extend(["Arm only", "Two reducers"])
                counts = {row["spec"]: row["qty"] for row in arm_stock}
            writer.writerow(header)
            for r in stock:
                row = [r["spec"], r["qty"], r["steps"]]
                if titles:
                    arm_qty = counts.get(r["spec"], 0)
                    row.extend([arm_qty, r["qty"] - arm_qty])
                writer.writerow(row)
        with (work / "inventory.csv").open(
            "w", newline="", encoding="utf-8-sig"
        ) as dest:
            writer = csv.writer(dest)
            writer.writerow(
                [
                    "Step",
                    "Ref",
                    "Component",
                    "Quantity",
                    "Source",
                    "Specification (mm)",
                    "Hardware note",
                    "CAD selection",
                    "Part number",
                    "CAD material",
                    "Occurrence paths",
                    "Units illustrated",
                    "Repeat",
                ]
            )
            for num, (step, (hero, anchors, inset)) in enumerate(
                zip(pages, views, strict=True), 1
            ):
                name = step["id"]
                chips = art(name + ".svg", hero, 532, 315, step["items"], anchors)
                if inset:
                    art(
                        name + "-inset.svg", inset, 196, 105 if "detail" in step else 90
                    )
                rows = []
                for item in step["items"]:
                    parts = item["parts"]
                    ref = item["key"]
                    moved = item["route"] == "Built"
                    quantity = item.get("units", len(parts))
                    source = None if moved else parts[0]["source"]
                    rows.append(
                        {
                            "letter": ref,
                            "label": item["label"],
                            "route": item["route"],
                            "spec": item["spec"],
                            "qty": 1 if moved else quantity,
                            "image": thumbs[source]["file"] + ".svg" if source else "",
                        }
                    )
                    if moved:
                        continue  # Existing subassembly. Its pieces were already counted.
                    writer.writerow(
                        [
                            num,
                            ref,
                            item["label"],
                            quantity * step.get("repeat", 1),
                            item["route"],
                            item["spec"],
                            item["note"],
                            step["add"][len(rows) - 1][0],
                            ", ".join(sorted({p["number"] for p in parts})),
                            ", ".join(sorted({p["material"] for p in parts})),
                            "; ".join("/".join(map(str, path)) for p in parts for path in paths(p)),
                            quantity,
                            step.get("repeat", 1),
                        ]
                    )
                bundle["pages"].append(
                    {
                        "id": name,
                        "title": step["title"],
                        "section": step["section"],
                        "repeat": step.get("repeat", 1),
                        "body": step["do"],
                        "check": step["check"],
                        "parts": rows,
                        "chips": chips,
                        "detail": step.get("detail", {}).get("caption", ""),
                        "inset": step["cutaway"]["caption"]
                        if "cutaway" in step
                        else "Sleeve detail"
                        if "detail" in step
                        else "Seated view"
                        if inset
                        else "",
                    }
                )
                trace.append({"step": name, "render": hero["id"], "labels": anchors})
            for num, card in enumerate(cards, len(pages) + 1):
                filename = f"card-{num}.pdf"
                shutil.copyfile(card["path"], work / filename)
                sha = digest(work / filename)
                bundle["pages"].append(dict(
                    id=card["id"], title=card["title"], section=card["section"],
                    repeat=1, card=filename, sha256=sha, parts=card["items"],
                ))
                trace.append(dict(step=card["id"], pdf=card["path"].name, sha256=sha))
                for item in card["items"]:
                    writer.writerow([num, "", item["label"], item["qty"], item["route"],
                                     item["spec"], item["note"], "", "", "", "", item["qty"], 1])
        (work / "book.json").write_text(
            json.dumps(bundle, ensure_ascii=False), encoding="utf-8"
        )
        shutil.copyfile(template / "book.typ", work / "book.typ")

        def compile_book(fmt):
            return typst.compile(
                str(work / "book.typ"),
                root=str(work),
                format=fmt,
                ignore_system_fonts=True,
                timestamp=0,
            )

        pdf = compile_book("pdf")
        sheets = compile_book("svg")
        if len(sheets) != len(bundle["pages"]) + 1 + len(appendix):
            raise ValueError("Unexpected page breaks. Check copy length.")
        (work / "guide.pdf").write_bytes(pdf)
        markup = (template / "reader.html").read_text(encoding="utf-8")
        data = {
            "fingerprint": key(bundle),
            "title": bundle["title"],
            "edition": bundle["edition"],
            "steps": len(bundle["pages"]),
            "pages": ["Overview"]
            + [p["title"] for p in bundle["pages"]]
            + [
                "Hardware · " + titles[i] if titles else
                "Hardware" if len(appendix) == 1 else f"Hardware {i + 1}"
                for i in range(len(appendix))
            ],
            "images": [base64.b64encode(s).decode() for s in sheets],
        }
        (work / "guide.html").write_text(
            markup.replace("__BOOK__", json.dumps(data).replace("<", r"\u003c")),
            encoding="utf-8",
        )
        log = {
            "model_sha256": model_hash,
            "solidcraft": version,
            "typst": typst.__version__,
            "book": bundle,
            "sources": trace,
        }
        (work / "guide.json").write_text(
            json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        files = [
            "guide.pdf",
            "inventory.csv",
            "hardware.csv",
            "guide.html",
            "guide.json",
        ]
        # Explicit allowlist excludes the CAD cache and machine-local link paths.
        with zipfile.ZipFile(work / "guide.zip", "w") as archive:
            for filename in files:
                archive.writestr(
                    zipfile.ZipInfo(filename),
                    (work / filename).read_bytes(),
                    compress_type=zipfile.ZIP_DEFLATED,
                    compresslevel=3,
                )
        for filename in [*files, "guide.zip"]:
            (work / filename).replace(target / filename)
    print(
        f"{len(bundle['pages'])} steps. Open {target / 'guide.html'} or {target / 'guide.pdf'}",
        flush=True,
    )


def plan_drive(recipe, drive, units, pages):
    """The installed frame screws are drive stock, illustrated on the arm."""
    mount = recipe["drive"]["mount"]
    fasteners = [r for r in units if r["name"] == mount]
    for module in recipe["modules"]:
        installed = [p for page in pages for item in page["items"] for p in item["parts"]
                     if p["name"] == module + "/" + mount]
        if not fasteners or len(installed) != len(fasteners):
            raise ValueError(f"Check frame fastener count for {module}")
        for screw in installed:
            screw["source"] = fasteners[0]["source"]
    return plan_rows(drive, [r for r in units if r["name"] != mount])


def insert_drive(pages, recipe, metadata, drive_pages):
    """Pause the repeated drive sequence while the two different hubs are accessible."""
    config = recipe["drive"]
    index, = [i for i, p in enumerate(pages) if p["id"] == config["handoff"]]
    split, = [i for i, p in enumerate(drive_pages) if p["id"] == config["resume"]]
    hubs = pages[index]
    full = inventory(metadata, [])
    for name in recipe["modules"]:
        carrier, = [p for p in full if fnmatchcase(p["name"], name + "/" + config["carrier"])]
        hubs["context"].append(carrier)
        for pattern in config["output_races"]:
            pair = [p for p in full if p["name"] == name + "/" + pattern]
            if len(pair) != 2:
                raise ValueError(f"Expected two output races for {name}/{pattern}")
            hubs["context"].extend(pair)
    # Separate the mating faces without highlighting the identical rear screws.
    frames, = [p for p in pages if p["id"] == "frames"]
    faces = []
    for module in frames["context"]:
        for pattern in config["frame_faces"]:
            face, = [p for p in full if fnmatchcase(p["name"], module["name"] + "/" + pattern)]
            faces.append(dict(face, shift=[0, math.copysign(46, module["origin"][1]), 0]))
    frames["context"] = faces
    for page in drive_pages:
        page["repeat"] = len(recipe["modules"])
    combined = pages[:index] + drive_pages[:split] + [hubs] + drive_pages[split:] + pages[index + 1:]
    if len({p["id"] for p in combined}) != len(combined):
        raise ValueError("Conflicting arm and drive step IDs")
    validate_sections(combined)
    return combined


def build(
    model,
    recipe_path,
    target,
    workers,
    edition=None,
    template=ASSETS,
    *,
    watch_links=None,
):
    import yaml

    recipe = yaml.safe_load(recipe_path.read_text(encoding="utf-8"))
    if edition and recipe["edition"] != edition:
        raise ValueError(
            f"Review the assembly sequence for {edition} before publishing"
        )
    cache = target / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    version = invoke(["--version"]).strip()
    model_hash = digest(model)
    metadata = inspect(model, cache, watch_links)
    stamp = key(model_hash, version, 2)
    if "reducer" in recipe:
        from tools.planetary_guide import combine, reducer_pages

        common = ASSETS / "arm.yaml"
        if watch_links:
            watch_links([common])
        recipe = combine(recipe, yaml.safe_load(common.read_bytes()))
        rows = inventory(metadata, recipe["modules"])
        drive = Path(next(p["source"] for p in rows if p["name"] in recipe["modules"]))
        drive_hash = digest(drive)
        folder = cache / "reducer"
        folder.mkdir(exist_ok=True)
        units = inventory(inspect(drive, folder, watch_links), [])
        first = reducer_pages(recipe, metadata, drive, units, rows)
        for page in first:
            page["stamp"] = key(drive_hash, version, 2)
        pages = plan_rows(recipe, rows)
        for page in pages:
            for item in page["items"]:
                if item["route"] == "Kit":
                    item["route"] = "Built"
        pages = first + pages
        validate_sections(pages)
    else:
        pages = plan(recipe, metadata)
    if "drive" in recipe:
        models = {Path(p["source"]) for p in inventory(metadata, recipe["modules"])
                  if p["name"] in recipe["modules"]}
        drive, = models
        drive_hash = digest(drive)
        if drive_hash != digest(ROOT / "cad/J65.sc"):
            raise ValueError("Restage the arm with the current J65 drive")
        guide = recipe_path.with_name(recipe["drive"]["recipe"])
        if watch_links:
            from tools.parts import LIBRARY, MODULES, INDEX
            watch_links([guide, ROOT / "cad/J65.sc", INDEX, *(LIBRARY / m for m in MODULES)])
        folder = cache / "drive"
        folder.mkdir(exist_ok=True)
        rows = drive_inventory(inventory(inspect(drive, folder, watch_links), []))
        drive_pages = plan_drive(recipe, yaml.safe_load(guide.read_bytes()), rows, pages)
        for page in drive_pages:
            page.update(model=drive, stamp=key(drive_hash, version, 2))
        pages = insert_drive(pages, recipe, metadata, drive_pages)
    cards = setup_cards(recipe, recipe_path, pages, watch_links)
    cover = snapshot(cache, "cover", (model, [], {}, recipe.get("view", "iso")), stamp)
    with ThreadPoolExecutor(workers) as pool:
        views = list(pool.map(lambda page: render(
            page, page.get("model", model), cache, page.get("stamp", stamp)), pages))
        sources = {
            item["parts"][0]["source"] for page in pages for item in page["items"]
        } - {None}
        thumbs = dict(
            zip(
                sources,
                pool.map(lambda f: thumbnail(f, cache, version), sources),
                strict=True,
            )
        )
    if digest(model) != model_hash or (("drive" in recipe or "reducer" in recipe) and digest(drive) != drive_hash):
        raise ValueError("Model changed during build. Retry.")
    publish(
        recipe,
        pages,
        views,
        cover,
        cache,
        target,
        version,
        model_hash,
        template,
        thumbs,
        cards,
    )


def file_stamp(path):
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    return stat.st_mtime_ns, stat.st_size


def watch_build(run_build, files):
    """Capture input stamps before use. An edit during a build triggers a second pass."""
    links = ()
    before = {}

    def watch_links(paths):
        nonlocal links
        links = tuple(dict.fromkeys((*links, *paths)))
        for path in links:
            if path not in before:
                before[path] = file_stamp(path)

    try:
        while True:
            before.clear()
            before.update((path, file_stamp(path)) for path in (*files, *links))
            try:
                run_build(watch_links=watch_links)
            except Exception as exc:  # noqa: BLE001 - keep watching after a failed build
                print(f"Build failed. Previous outputs are stale. {exc}", flush=True)
            while all(file_stamp(path) == stamp for path, stamp in before.items()):
                time.sleep(1)
            time.sleep(1)
    except KeyboardInterrupt:
        return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--planetary", action="store_true", help="Use the latest verified ARC planetary stage")
    parser.add_argument("--model", type=Path)
    parser.add_argument("--recipe", type=Path, default=ASSETS / "arm.yaml")
    parser.add_argument("--edition", help="Require an exact recipe revision")
    parser.add_argument("--out", type=Path)
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Regenerate on saved model, link, recipe or template changes",
    )
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=2)
    args = parser.parse_args()
    if args.planetary:
        args.recipe = ASSETS / "planetary.yaml"
        if not args.model:
            from tools import planetary_arm
            planetary_arm.select_stage(False)
            args.model = planetary_arm.M
        args.out = args.out or ROOT / "build/guide-planetary"
    args.out = args.out or ROOT / "build/guide"
    if not args.model:
        from Library.Arm.Prototypes.plates import REV

        args.model = ROOT / "build" / REV.lower() / "review/cad" / f"{REV}.sc"
        args.edition = args.edition or REV
    model = args.model.resolve()
    if not model.is_file():
        parser.error(
            f"Missing {model}. Stage the arm with python tools/printed_arm.py --cad-only or pass --model."
        )
    files = [model, args.recipe, ASSETS / "book.typ", ASSETS / "reader.html"]

    def run_build(**options):
        build(
            model, args.recipe, args.out.resolve(), args.jobs, args.edition, **options
        )

    if args.watch:
        watch_build(run_build, files)
    else:
        run_build()


if __name__ == "__main__":
    main()
