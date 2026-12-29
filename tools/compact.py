"""Build the standalone compact preview and compare it with the Rev Q drive."""
from collections import Counter
import csv
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from cad.arm import command
from cad.drive import (
    COMPACT as D, COMPACT_CHANGE, COMPACT_PRINTED, COMPACT_REVISION,
    ENCODER_EXTRA_BODIES, ENCODER_REVISION, mesh_name,
)
from cad.make import assembly
from Library.compact import recipes
from tools.arc import run
from tools.forearm import require_clear
from tools.motion import check_pose, linked_placements
from tools.parts import placements, verify as verify_links


def inventory(report):
    """Count the split motor and bearing envelopes once per purchased assembly."""
    def counts(compact):
        items = Counter(p["name"] for p in placements(slotted=True,compact=compact))
        for module, a, b in (("Motor-5010-360KV","Motor-5010-stator","Motor-5010-button-rotor"),
                             ("Bearing-6805ZZ" if compact else "Bearing-6005ZZ",
                              "Bearing-6805-inner" if compact else "Bearing-6005-inner",
                              "Bearing-6805-outer" if compact else "Bearing-6005-outer")):
            qty = items.pop(a)
            if items.pop(b) != qty:
                raise ValueError(f"Mismatched halves of {module}")
            items[module] = qty
        return items
    before, after = counts(False), counts(True)
    with (report/"Parts.csv").open("w", newline="",encoding="utf8") as stream:
        rows = csv.writer(stream)
        rows.writerow(["Part","Source",ENCODER_REVISION,COMPACT_REVISION])
        for item in sorted(before.keys() | after.keys()):
            kind = "Print" if item.startswith("J65-") else "COTS"
            rows.writerow([item,kind,before[item],after[item]])


def comparison(root, stage, slicer):
    """Identical single-part estimates. Only the changed stack and deleted spacers."""
    flags = ["--load", str(root/"Print/profile.ini"), "--layer-height", "0.24",
             "--perimeters", "2", "--fill-density", "10%", "--top-solid-layers", "3",
             "--bottom-solid-layers", "3", "--support-material", "--dont-support-bridges",
             "--support-material-style", "organic", "--export-gcode"]
    rows = {}
    with tempfile.TemporaryDirectory(dir=stage) as tmp:
        target = Path(tmp)/"estimate.gcode"
        for label, folder in (("previous", root), ("compact", stage)):
            rows[label] = {}
            for key in [*COMPACT_PRINTED, *(["P12"] if label == "previous" else [])]:
                mesh = folder/"Print"/mesh_name(key)
                subprocess.run([slicer,*flags,"-o",target,mesh],check=True,stdout=subprocess.DEVNULL)
                gcode = target.read_text(encoding="utf8")
                grams = float(re.search(r"; filament used \[g\] = ([\d.]+)",gcode)[1])
                supports = gcode.count(";TYPE:Support material")
                rows[label][key] = dict(grams=grams, qty=12 if key == "P12" else 1,
                                       support_sections=supports)
                print(label,key,grams,supports,flush=True)
    evidence = dict(settings=flags[2:], slicer=subprocess.check_output(
        [slicer,"--help"],text=True,encoding="utf8").splitlines()[0],parts=rows)
    (stage/"reports/comparison.json").write_text(json.dumps(evidence,indent=2))
    totals = [sum(item["grams"]*item["qty"] for item in group.values()) for group in rows.values()]
    print(f"Changed stack {totals[0]:.2f} g -> {totals[1]:.2f} g PETG")
    if any(item["support_sections"] for item in rows["compact"].values()):
        raise ValueError("Review new support toolpaths")
    return rows


def check_track(mesh):
    """Sample all pin paths against the actual polygonal flanks over a motor turn."""
    import numpy as np
    from scipy.spatial import cKDTree
    # Read the edges of the vertical side walls from the binary STL.
    dtype = [("normal","<f4",3), ("vertices","<f4",(3,3)), ("attr","<u2")]
    faces = np.fromfile(mesh, dtype=dtype, offset=84)["vertices"].astype(float)
    base = np.abs(faces[:,:,2]) < 1e-5
    mask = ((base.sum(axis=1)==2)
            & (np.linalg.norm(faces[:,:,:2],axis=2).min(axis=1) > D.pitch_radius-3))
    if not mask.any():
        raise ValueError("Cannot locate the disc flanks")
    edges = faces[mask][base[mask]].reshape(-1,2,3)
    a,b = (edges[:,:,0]+1j*edges[:,:,1]).T
    z = np.unique(a[:,None] + (b-a)[:,None]*np.linspace(0,1,33))
    angle = np.deg2rad(np.arange(0,360,.25))[:,None]
    pins = D.pitch_radius*np.exp(2j*np.pi*np.arange(D.lands)/D.lands)
    path = ((pins-D.eccentricity*np.exp(1j*angle))*np.exp(1j*angle/D.ratio)).ravel()
    gap = cKDTree(np.c_[z.real,z.imag]).query(np.c_[path.real,path.imag])[0]-D.track_radius
    if np.max(np.abs(gap-D.relief)) > .025:
        raise ValueError(f"Check sampled pin clearances {gap.min()} to {gap.max()}")
    return dict(samples=len(gap), minimum_mm=float(gap.min()), maximum_mm=float(gap.max()))


def verify(root, model, report):
    link_count, _ = verify_links(model, compact=True)
    replay = json.loads((root/"tests/J65-test.json").read_bytes())["commands"]
    ops = [command("component.links"),
           command("document.inspect",timeline="summary",bodies="names",measure=False),
           command("inspect.interference")]
    ops += [op for op in replay if op["command"]=="motion.play"]
    links, doc, static, *frames = run(model.parent, ops, report/"motion.json", model)
    expected = list(linked_placements(compact=True))
    if (len(links["links"]) != link_count
            or any(not x["found"] or x["changed"] for x in links["links"])
            or any(f.get("error") or f.get("warning") for f in doc["timeline"])):
        raise ValueError("Check links and feature timeline")
    require_clear(static)
    if (len(doc["bodies"]) != D.body_count + ENCODER_EXTRA_BODIES
            or static["checked"] != len(doc["bodies"]) or len(frames) != 41):
        raise ValueError("Incomplete inspection or replay")
    for i, frame in enumerate(frames):
        check_pose(frame, i, D, placements=expected)
    print(f"{len(frames)} poses, {len(doc['bodies'])} bodies clear at rest",flush=True)


def build(root, stage, cli, slicer):
    print(COMPACT_CHANGE, flush=True)
    library, cad, report, meshes = (stage/n for n in ("Library","cad","reports","Print"))
    library.mkdir()
    meshes.mkdir()
    version = subprocess.check_output([cli,"--version"],text=True).strip()
    (report/"version.txt").write_text(version+"\n")
    inventory(report)
    printed = {name:key for key,name in COMPACT_PRINTED.items()}
    for name, ops in recipes().items():
        part = library/(name+".sc")
        body, = run(library,ops,report/(name+".json"),save=part,measure=True)["bodies"]
        if not body["closed"]:
            raise ValueError(name)
        if name in printed:
            target = meshes/mesh_name(printed[name])
            z = body["bbox"]["min"][2]
            export = [command("solid.move",bodies=[body["name"]],translate=[0,0,-z])] if abs(z)>1e-6 else []
            export.append(command("file.export",path=str(target),**({"chord":.002} if printed[name]=="P08" else {})))
            run(meshes,export,target.with_suffix(".json"),source=part,measure=True)
    subprocess.run(["uv","run","--script",root/"tools/check_stl.py",*sorted(meshes.glob("*.stl"))],check=True)
    track = check_track(meshes/mesh_name("P08"))
    (report/"track.json").write_text(json.dumps(track,indent=2))
    for p in placements(compact=True):
        dest = (cad/p["path"]).resolve()
        if not dest.exists():
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(root/"Library"/dest.relative_to(library),dest)
    model = cad/f"J65-Rev{COMPACT_REVISION}.sc"
    ops = assembly(compact=True)
    (cad/"J65.json").write_text(json.dumps(dict(commands=ops),indent=1))
    run(cad,ops,report/"measure.json",save=model,measure=True)
    verify(root,model,report)
    for label, section in (("Assembly",[]),("Section",["--section","x=0"])):
        subprocess.run([cli,"snapshot",model,"--view","iso","--no-grid","--no-axes",
                        *section,"--out",stage/(label+".png")],check=True)
    comparison(root,stage,slicer)
