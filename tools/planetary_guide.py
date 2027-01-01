"""Adapt the shared ARC linkage steps to the planetary assembly's linked names."""
from fnmatch import fnmatchcase
from pathlib import Path

from tools import arm_hardware as hw


def combine(recipe, common):
    standard = {v[0] for v in hw.STANDARD.values()}
    names = {k: v[0] for k, v in hw.STANDARD.items()} | hw.FIT | hw.CUSTOM
    names.update({k: names[v[0]] for k, v in hw.ALIASES.items()})
    catalog = {k: v for k, *v in common["catalog"]}
    records = {k: v for k, *v in recipe["catalog"]}
    shared = {names.get(k, k): v for k, v in catalog.items()}
    steps = {step["id"]: step for step in common["steps"]}
    for i, step in enumerate(recipe["steps"]):
        if isinstance(step, str):
            step = recipe["steps"][i] = steps[step]
            for row in step["add"]:
                prefix, key = row[0].rsplit("/", 1)
                name = names.get(key, key)
                row[0] = prefix + "/" + name
        for row in step.get("add", []):
            name = row[0].split("@")[0].rsplit("/", 1)[-1]
            if name in shared:
                records.setdefault(name, shared[name])
            if name in names.values() and "@" not in row[0] and name != hw.J2_WASHER:
                row[2] = name.split(" - ")[0].replace(" self-tapping pan head", " pan head")
                if name == "10 mm split shaft collar 1LM010":
                    row[2] = "Ø10 split collar · 1LM010"
            if name in standard and name.startswith("M"):
                size, kind = name.split(" ", 1)
                spec = f"{size.replace('x', ' × ')} {kind} · {hw.FAMILIES[kind][1]}"
                records[name] = ["Off-the-shelf", spec]
            elif "countersunk" in name:
                records[name] = ["Off-the-shelf", "M3 × 6 countersunk · Ø6 head"]
    recipe["catalog"] = [[k, *v] for k, v in records.items()]
    return recipe


def reducer_pages(recipe, metadata, drive, units, builder):
    """The reducer groups many physical items in three rigid CAD components."""
    from tools.build_guide import inventory, plan_rows

    modules = recipe["modules"]
    groups = inventory(metadata, [])
    bodies = {b: p for p in units for b in p["bodies"]}
    if len(bodies) != 35 or len(modules) != 2:
        raise ValueError("Review the reducer assembly")
    for i, module in enumerate(modules):
        placed = [b for p in groups if p["name"].startswith(module + "/") for b in p["bodies"]]
        if sorted(placed) != sorted(b + (" (2)" if i else "") for b in bodies):
            raise ValueError(f"Review changed reducer bodies in {module}")
        kit = next(p for p in builder if p["name"] == module)
        kit["bodies"] = placed
        if Path(kit["source"]) != drive:
            raise ValueError("Both reducers must use the same source")
    rows = []
    for b, p in bodies.items():
        match, = [key for key, *_ in recipe["reducer"]["catalog"] if fnmatchcase(b, key)]
        rows.append(dict(p, name=match, bodies=[b], definition=match, body=b, source=(str(drive), b)))
    pages = plan_rows(recipe["reducer"], rows)
    for page in pages:
        page.update(model=drive, repeat=2, by_body=True)
        for item in page["items"]:
            if item["parts"][0]["body"] == "Steel balls":
                item["units"] = 52  # One compound in the supplied integration model.
    return pages
