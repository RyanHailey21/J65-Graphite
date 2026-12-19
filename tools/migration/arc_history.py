"""Capture booleans in the pinned procedural arm generator, in memory only (FreeCAD)."""

import ast
import importlib.abc
import importlib.util
import json
import os
from pathlib import Path
import sys
import FreeCAD as App
import Part

root = Path(os.environ["ARC_ROOT"]) / "cad"
out = Path(os.environ["ARC_OUT"]) / "history"
out.mkdir(exist_ok=True)
sys.path.insert(0, str(root))
history = {}
V = App.Vector


def trace(obj, method, *args, **kw):
    result = getattr(obj, method)(*args, **kw)
    if isinstance(obj, Part.Shape) and isinstance(result, Part.Shape):
        if method in ("removeSplitter", "copy"):
            if id(obj) in history:
                history[id(result)] = (result, *history[id(obj)][1:])
        else:
            history[id(result)] = (result, obj, method, args)
    return result


class Operations(ast.NodeTransformer):
    def visit_Call(self, node):
        self.generic_visit(node)
        if isinstance(node.func, ast.Attribute) and node.func.attr in (
            "cut",
            "fuse",
            "removeSplitter",
            "makeFillet",
            "makeChamfer",
            "mirror",
            "copy",
        ):
            return ast.copy_location(
                ast.Call(
                    ast.Name("_capture", ast.Load()),
                    [node.func.value, ast.Constant(node.func.attr), *node.args],
                    node.keywords,
                ),
                node,
            )
        return node


class Capture(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, fullname, path, target=None):
        f = root / (fullname.replace(".", "/") + ".py")
        if fullname.startswith("arm.") and f.is_file():
            return importlib.util.spec_from_loader(fullname, self, origin=str(f))

    def exec_module(self, module):
        f = Path(module.__spec__.origin)
        module.__file__ = str(f)
        module._capture = trace
        tree = ast.fix_missing_locations(
            Operations().visit(ast.parse(f.read_text(encoding="utf-8-sig")))
        )
        exec(compile(tree, str(f), "exec"), vars(module))


sys.meta_path.insert(0, Capture())
from arm import base, kinematics as K, cycloid as C

base.cyc_tower_side = C.frame_foot_fasteners
old = base.cyc_output_parts
base.cyc_output_parts = lambda s, j: [p for p in old(s, j) if "_hub_J" in p.name]
for key in list(K.BODY_FUNCS):
    if key.startswith(("J1_", "J2_")):
        del K.BODY_FUNCS[key]


def export(label, shape, transform):
    directory = out / label
    directory.mkdir(exist_ok=True)
    records = []

    def visit(s, mirrored=False, depth=0):
        i = len(records)

        def tr(s):
            if mirrored:
                s = s.mirror(V(), V(0, 1, 0))
            s = s.copy()
            s.Placement = transform.multiply(s.Placement)
            return s

        item = dict(index=i)
        records.append(item)
        if id(s) in history:
            _, base, method, args = history[id(s)]
            item["op"] = method
            item["parent"] = visit(
                base, not mirrored if method == "mirror" else mirrored, depth + 1
            )
            if method in ("cut", "fuse"):
                item["tool"] = visit(args[0], mirrored, depth + 1)
            elif method in ("makeFillet", "makeChamfer"):
                item["size"] = args[0]
                item["edges"] = [
                    list(tr(e).valueAt((e.FirstParameter + e.LastParameter) / 2))
                    for e in args[1]
                ]
        tr(s).exportStep(str(directory / (str(i) + ".step")))
        return i

    visit(shape)
    (directory / "tree.json").write_text(json.dumps(records))
    print(label, len(records), flush=True)


ref = json.loads((out.parent / "reference.json").read_bytes())
parts = [p for g, b in K.build_bodies().items() for p in b]
# Only profile conversions that failed the geometry gate need their operation tree.
for receipt in sorted(out.parents[1].glob("*.step.result")):
    if json.loads(receipt.read_bytes())[0] != "stock":
        continue
    i = int(receipt.name.split(".")[0])
    p = parts[i]
    assert p.name == ref["parts"][i]["name"]
    export(
        str(i),
        p.vis,
        App.Placement(
            App.Matrix(*ref["parts"][i]["local"], 0.0, 0.0, 0.0, 1.0)
        ).inverse(),
    )
C.IF_CYC_FRAME["pattern"]["angles_deg"] = []
C.FR["wall_r"] = 64
for side, sign in [("L", -1), ("R", 1)]:
    frame = C.cyc_frame(side, sign).vis
    t = App.Placement(V(-160, sign * 131, 215), App.Rotation(V(1, 0, 0), sign * 90))
    export(side, frame, t.inverse())
