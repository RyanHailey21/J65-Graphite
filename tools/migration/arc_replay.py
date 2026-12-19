"""Replay variable-section operations as native features with a geometry gate."""

from copy import deepcopy
from arc_translate import COLORS, SRC, W, cli, cmd, point, read, sections, xor
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json, sys


def cone(shape, name, mode):
    if sorted(f.geomType() for f in shape.Faces()) != ["CONE", "PLANE", "PLANE"]:
        return
    circles = [e for e in shape.Edges() if e.geomType() == "CIRCLE"]
    a, b = sorted(circles, key=lambda e: -e.radius())
    axis = b.arcCenter() - a.arcCenter()
    return [
        cmd(
            "solid.cone",
            base=point(a.arcCenter()),
            axis=point(axis.normalized()),
            height=axis.Length,
            diameter=2 * a.radius(),
            top_diameter=2 * b.radius(),
            operation=mode,
            targets=[name],
        )
    ]


def replay(key):
    root = SRC / "history" / key
    dest = W / "conversion"
    dest.mkdir(exist_ok=True)
    tree = json.loads((root / "tree.json").read_bytes())
    frame = key in ("L", "R")
    if frame:
        name = key
    else:
        item = json.loads((W / "mapped.json").read_bytes())["parts"][int(key)]
        name = Path(item["path"]).stem
    path = dest / (name + ".sc")

    def build(i, mode="new", target=name):
        n = tree[i]
        op = n.get("op")
        if op == "mirror":
            return build(n["parent"], mode, target)
        shape = read(root / f"{i}.step")
        if mode != "new":
            c = cone(shape, target, mode)
            if c:
                return c
        if op not in ("makeFillet", "makeChamfer") or mode != "new":
            try:
                c = sections(shape, target)
                if c:
                    if mode != "new":
                        for x in c:
                            p = x["params"]
                            if "operation" in p:
                                p.pop("body_name", None)
                                p.update(operation=mode, targets=[target])
                    return c
            except Exception:
                pass
        if not op:
            raise ValueError(f"unhandled operand {key}/{i}")
        if mode != "new":
            tool = "Operand " + str(i)
            return build(i, "new", tool) + [
                cmd("solid.combine", target=target, tools=[tool], operation=mode)
            ]
        c = build(n["parent"], mode, target)
        if op.startswith("make"):
            typ = op[4:].lower()
            args = {"radius" if typ == "fillet" else "distance": n["size"]}
            c.append(
                cmd(
                    "solid." + typ,
                    body=target,
                    edges=n["edges"],
                    tangent_chain=key in ("0", "42", "43", "L", "R"),
                    **args,
                )
            )
        else:
            c += build(n["tool"], "cut" if op == "cut" else "join", target)
        return c

    commands = build(0)
    if frame:
        commands += json.loads((W / f"Shoulder-{key}.json").read_bytes())["commands"]
        original = W / f"Shoulder-{key}.step"
    else:
        commands.extend(
            [
                cmd(
                    "appearance.assign",
                    name=item["kind"],
                    color=COLORS.get(item["color"], "#646F80"),
                    bodies=[name],
                ),
                cmd(
                    "material.create",
                    name="ARC " + item["kind"],
                    density_g_cm3=item["density"],
                ),
                cmd("material.assign", bodies=[name], material="ARC " + item["kind"]),
            ]
        )
        original = SRC / item["file"]
    if key == "L":
        # The tangent boss blocks the rolling fillet on the left gusset.
        # Round that edge before the wall, then restore the unrounded tip
        # inside the boss. The final symmetric-difference gate still applies.
        edge = commands[76]
        assert edge["command"] == "solid.fillet" and len(edge["params"]["edges"]) == 2
        early = deepcopy(edge)
        early["params"]["edges"] = early["params"]["edges"][1:]
        edge["params"]["edges"] = edge["params"]["edges"][:1]
        tip = deepcopy(commands[23:29])
        for op in tip:
            for pt in op["params"].get("points", []):
                if pt[0] == 82.5:
                    pt[0] = 14.55
                    if pt[1] == 53:
                        pt[1] = 76 - 9.55 * 23 / 77.5
        commands[51:51] = tip
        commands.insert(29, early)
    (dest / (key + ".ok")).unlink(missing_ok=True)
    b = cli(commands, path)
    if len(b) != 1 or not b[0]["closed"]:
        raise ValueError("solid count")
    err = xor(read(original), read(path.with_suffix(".step")))
    print("PASS", key, len(commands), err, flush=True)
    (dest / (key + ".ok")).write_text(str(err))


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        list(
            pool.map(
                replay,
                sys.argv[1:]
                or [p.name for p in (SRC / "history").iterdir() if p.is_dir()],
            )
        )
