"""One-time ARC source conversion. SolidCraft parts are edited directly after cutover."""

from pathlib import Path
import json, subprocess, sys, re
import cadquery as cq
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.solidcraft_cli import solidcraft_cli

W = ROOT / "build/arm-import"
SRC = W / "source"
DEST = W / "Arm"
CLI = solidcraft_cli()
COLORS = dict(
    pla="#556D80",
    cf="#384E61",
    steel="#A0ADBB",
    alu="#B8CADA",
    brass="#C69643",
    pom="#DD6629",
    motor="#222D37",
    pad="#212633",
)
lock = Lock()


def cmd(op, **params):
    return dict(command=op, params=params)


def point(v):
    return [round(a, 9) for a in v]


def unit(i):
    return [int(k == i) for k in range(3)]


def profile(face, axis, lo, hi, name, kind):
    u, v = (axis + 1) % 3, (axis + 2) % 3

    def xy(p):
        t = p.toTuple()
        return point((t[u], t[v]))

    plane = dict(origin=[lo * a for a in unit(axis)], x_dir=unit(u), y_dir=unit(v))
    c = [cmd("sketch.create", plane=plane)]
    for wire in face.Wires():
        for e in wire.Edges():
            p, q = xy(e.startPoint()), xy(e.endPoint())
            if e.geomType() == "LINE":
                c.append(cmd("sketch.line", points=[p, q]))
            elif e.geomType() == "CIRCLE":
                if e.IsClosed():
                    c.append(
                        cmd(
                            "sketch.circle.center",
                            center=xy(e.arcCenter()),
                            diameter=round(e.radius() * 2, 9),
                        )
                    )
                else:
                    c.append(
                        cmd(
                            "sketch.arc.three_point",
                            start=p,
                            through=xy(e.positionAt(0.5)),
                            end=q,
                        )
                    )
            else:
                raise ValueError(e.geomType())
    c.append(cmd("sketch.finish"))
    target = dict(body_name=name) if kind == "new" else dict(targets=[name])
    c.append(cmd("solid.extrude", distance=round(hi - lo, 9), operation=kind, **target))
    return c


def sections(shape, name):
    # Choose a constant-section extrusion direction. Recover each exact profile
    # from a section between adjacent face stations, including pockets and bores.
    faces = shape.Faces()
    b = shape.BoundingBox()
    for axis in sorted(
        range(3),
        key=lambda i: (
            -sum(
                f.Area()
                for f in faces
                if f.geomType() == "CYLINDER"
                and abs(f._geomAdaptor().Axis().Direction().Coord()[i]) > 0.99999
            )
        ),
    ):
        stations = {
            round(f.Center().toTuple()[axis], 8)
            for f in faces
            if f.geomType() == "PLANE" and abs(f.normalAt().toTuple()[axis]) > 0.999999
        }
        if not 2 <= len(stations) <= 24:
            continue
        ends = sorted(stations)
        if abs(ends[-1] - ends[0] - [b.xlen, b.ylen, b.zlen][axis]) > 0.001:
            continue
        plane = cq.Plane(
            (0, 0, 0), xDir=tuple(unit((axis + 1) % 3)), normal=tuple(unit(axis))
        )
        layers = []
        for lo, hi in zip(ends, ends[1:]):
            sk = cq.Workplane(plane, obj=shape).section((lo + hi) / 2).val()
            layers.extend((f, lo, hi) for f in sk.Faces())
        if (
            abs(sum(f.Area() * (hi - lo) for f, lo, hi in layers) - shape.Volume())
            > 0.0005
        ):
            continue
        c = []
        for f, lo, hi in layers:
            c.extend(profile(f, axis, lo, hi, name, "join" if c else "new"))
        if c:
            return c
    return []


def cli(c, path, source=None):
    args = [
        CLI,
        "run",
        "-",
        "--quiet",
        "--save",
        path,
        "--out",
        path.with_suffix(".step"),
        "--json-out",
        path.with_suffix(".json"),
    ]
    if source:
        args.extend(["--in", source])
    r = subprocess.run(
        args,
        input=json.dumps(dict(commands=c)),
        text=True,
        capture_output=True,
        timeout=100,
    )
    if r.returncode:
        raise ValueError(r.stderr[-280:])
    return json.loads(path.with_suffix(".json").read_bytes())["bodies"]


def read(p):
    return cq.importers.importStep(str(p)).val()


def xor(a, b):
    # Boolean difference in each direction. Reject invalid inputs and empty results
    # that contradict the volume difference.
    if not a.isValid() or not b.isValid():
        raise ValueError("invalid B-rep")
    error = sum(abs(x.cut(y).Volume()) for x, y in [(a, b), (b, a)])
    if error > 0.001 or abs(a.Volume() - b.Volume()) > 0.001:
        raise ValueError(f"xor {error:.6g}")
    return error


def convert(p):
    source = SRC / p["file"]
    path = DEST / p["path"]
    path.parent.mkdir(exist_ok=True, parents=True)
    name = path.stem
    reason = ""

    def finish(names):
        ops = [
            cmd(
                "appearance.assign",
                name=p["kind"],
                color=COLORS.get(p["color"], "#646F80"),
                bodies=names,
            )
        ]
        if p["density"]:
            ops += [
                cmd(
                    "material.create",
                    name="ARC " + p["kind"],
                    density_g_cm3=p["density"],
                ),
                cmd("material.assign", bodies=names, material="ARC " + p["kind"]),
            ]
        return ops

    if p["kind"] != "CAT":
        try:
            shape = read(source)
            c = sections(shape, name)
            if not c:
                raise ValueError("variable section")
            b = cli(c + finish([name]), path)
            if len(b) != 1 or not b[0]["closed"]:
                raise ValueError("solid count")
            err = xor(shape, read(path.with_suffix(".step")))
            return "profile", err
        except Exception as e:
            reason = str(e)[:170]
            print("REVIEW", p["file"], name, reason, flush=True)
    if p["kind"] != "CAT":
        return "stock", reason
    # Purchased geometry retains a linked catalog envelope.
    b = cli([], path, source)
    b = cli(finish([v["name"] for v in b]), path, source)
    if len(b) != p["solids"] or not all(x["closed"] for x in b):
        raise ValueError(name)
    return "catalog", reason


def main():
    data = json.loads((SRC / "reference.json").read_bytes())
    unique = {}
    for p in data["parts"]:
        # Share only coincident shapes with the same material and source type.
        key = (
            p["kind"],
            p["color"],
            p["source"],
            round(p["volume"], 6),
            round(p["area"], 6),
            tuple(tuple(round(x, 6) for x in c) for c in p["centers"]),
        )
        if key in unique:
            prior = unique[key]
            if (SRC / prior["file"]).read_bytes().split(b"DATA;")[1] != (
                SRC / p["file"]
            ).read_bytes().split(b"DATA;")[1]:
                try:
                    xor(read(SRC / prior["file"]), read(SRC / p["file"]))
                except Exception:
                    key = key + (p["name"],)
        if key not in unique:
            folder = "Catalog" if p["kind"] == "CAT" else "Parts"
            p["path"] = folder + "/" + re.sub("[^A-Za-z0-9_.-]", "-", p["name"]) + ".sc"
            unique[key] = p
        else:
            p["path"] = unique[key]["path"]
    assert len({p["path"] for p in unique.values()}) == len(unique)
    print("definitions", len(unique), flush=True)
    (W / "mapped.json").write_text(json.dumps(data))

    def build(p):
        try:
            result = convert(p)
            with lock:
                (W / (p["file"] + ".result")).write_text(json.dumps(result))
        except Exception as exc:
            raise ValueError(p["name"]) from exc

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(build, unique.values()))


if __name__ == "__main__":
    main()
