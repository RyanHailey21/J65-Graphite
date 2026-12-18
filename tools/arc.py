"""Build an ARC STOW inspection assembly with live links to J65 parts."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cad.drive import ACTIVE, ARC_PARTS, ARC_SLEEVE_LENGTH, ARC_COVER_FACE, LIBRARY, REVISION
from tools.motion import PLACEMENTS, check_pose
from tools.revision import verify_revision

CLI = shutil.which("solidcraft-cli")
COLORS = dict(pla="#556D80", cf="#384E61", steel="#A0ADBB", alu="#B8CADA",
              brass="#C69643", pom="#DD6629", motor="#222D37", pad="#212633")


def command(op, **kwargs):
    return dict(command=op, params=kwargs)


def native(out, name, commands, source=None):
    args = [CLI, "run", "-", "--quiet", "--save", name+".sc",
            "--json-out", name+".json"]
    if source:
        args.extend(["--in", str(source)])
    subprocess.run(args, cwd=out, input=json.dumps(dict(commands=commands)),
                   text=True, check=True)
    result = json.loads((out/(name+".json")).read_bytes())["bodies"]
    if not result or not all(b["closed"] for b in result):
        raise ValueError(f"Open geometry in {name}")
    return result


def export_reference(arm, out):
    env = dict(os.environ, ARC_ROOT=str(arm), ARC_OUT=str(out), BUILD="PRINTED",
               BASE_DRIVE="CYCLOIDAL", GRIP="FOURBAR")
    subprocess.run([sys.executable, "-I", arm/"cad/tools/run.py", "--timeout", "300",
                    Path(__file__).with_name("arc_reference.py")], env=env, check=True)
    for step in sorted(out.glob("*.step")):
        n = step.stem
        bodies = native(out, n, [], step)
        native(out, "Arm-"+n, [command("appearance.assign", name=n,
               color=COLORS.get(n, "#8B99A1"), bodies=[b["name"] for b in bodies])], n+".sc")


def stow(out, pose):
    # Local +Z points inboard. The hub's six flats repeat every 60 degrees.
    x, z = pose["shoulder"]
    q1, q2 = pose["angles"][:2]
    if (x, z, q1, q2) != (-160, 215, 160, 10):
        raise ValueError("Review the changed ARC shoulder or STOW pose")
    motion = json.loads((ROOT/"reports/Motion.json").read_bytes())[::2]
    commands = []
    for sign, side, angle in [(-1, "L", -q1), (1, "R", q2+180)]:
        joint = "J1" if sign < 0 else "J2"
        commands.append(command("component.create", name=joint, grounded=True, activate=False))
        index = 20 - (angle % 60)//5
        frame = motion[int(index)]
        rotation, _ = check_pose(frame, int(index))
        assert abs(rotation - angle % 60) < 1e-6
        poses = {p["occurrence"]: p["pose"] for p in frame["positions"]}
        for name, item in PLACEMENTS:
            p = poses[name]
            u, v, w = p["origin"]
            axes = [p[k] for k in "xyz"]
            matrix = ([a[0] for a in axes] + [x+u] +
                      [-sign*a[2] for a in axes] + [sign*(131-w)] +
                      [sign*a[1] for a in axes] + [z+sign*v])
            source = (ROOT/"cad"/item["path"]).resolve()
            options = {k:item[k] for k in ("name","parameters","reuse") if k in item}
            commands.append(command("component.insert_design", parent=joint,
                path=Path(os.path.relpath(source, out)).as_posix(), matrix=matrix, **options))
        mount = LIBRARY/"ARC"/(ARC_PARTS["A01" if sign < 0 else "A02"]+".sc")
        commands.append(command("component.insert_design", name="Shoulder "+side,
            path=Path(os.path.relpath(mount, out)).as_posix(), translate=[x,sign*131,z],
            axis=[1,0,0], angle=f"{sign*90} deg"))
        # Use the actual cover screw centers, including their clocking.
        sleeve = LIBRARY/"ARC"/(ARC_PARTS["A03"]+".sc")
        for _, item in PLACEMENTS:
            if item.get("name") != "M3x40-socket-head" or item["parent"] != "Cover - Frame":
                continue
            u, v, seat = item["translate"]
            assert seat - ARC_COVER_FACE - ARC_SLEEVE_LENGTH == 3
            commands.append(command("component.insert_design", name="ARC sleeve", reuse=True,
                path=Path(os.path.relpath(sleeve, out)).as_posix(),
                translate=[x+u,sign*(131-ARC_COVER_FACE),z+sign*v],axis=[1,0,0],angle=f"{sign*90} deg"))
    for f in sorted(out.glob("Arm-*.sc")):
        commands.append(command("component.insert_design", name=f.stem, path=f.name))
    for name, target, yaw, pitch, distance in [
        ("ARC - STOW", [-232,0,274], -.45,.32,980),
        ("Twin shoulder drives", [x,0,z], -1.06,.5,810),
        ("Hub interfaces", [x,0,z], 1.92,.34,700)]:
        camera = dict(target=target, yaw=yaw, pitch=pitch, distance=distance, fov=.53)
        commands.append(command("view.save", name=name, camera=camera))
        if name == "ARC - STOW":
            commands.append(command("view.set_home", camera=camera))
    return commands


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", type=Path, default=ROOT.parent/"arc-engineer-arm")
    args = parser.parse_args()
    verify_revision()
    arm = args.arm.resolve()
    for run in range(1, 10000):
        out = ROOT/"build"/f"rev-{REVISION}"/f"ARC-{run:03}"
        if not out.exists():
            break
    out.mkdir(parents=True)
    print(out, flush=True)
    export_reference(arm, out)
    pose = json.loads((out/"pose.json").read_bytes())
    name = "ARC-Rev"+REVISION
    bodies = native(out, name, stow(out, pose))
    assert len(bodies) == pose["solids"] + 2*(1+6+ACTIVE.body_count)
    print(out/(name+".sc"), len(bodies), "closed solids")
