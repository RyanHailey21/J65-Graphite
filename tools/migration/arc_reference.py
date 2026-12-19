"""Export the existing printed ARC reference via its own FreeCAD entry point."""

import json
import os
from pathlib import Path
import sys

root = Path(os.environ["ARC_ROOT"])
sys.path.insert(0, str(root / "cad"))
from arm import base, kinematics as K
from arm.bodies import build_bodies
from arm.cycloid import frame_foot_fasteners, cyc_output_parts
import FreeCAD as App
from arm.grippers.fourbar import fb_theta, fb_pivots


def retained_output(sign, joint):
    return [p for p in cyc_output_parts(sign, joint) if "_hub_J" in p.name]


# Change only this export process. Keep both hub screws and ground fasteners.
assert K.BASE_DRIVE == "CYCLOIDAL" and K.BUILD == "PRINTED"
base.cyc_tower_side = frame_foot_fasteners
base.cyc_output_parts = retained_output
for key in list(K.BODY_FUNCS):
    if key.startswith(("J1_", "J2_")):
        del K.BODY_FUNCS[key]

out = Path(os.environ["ARC_OUT"])


def matrix(p):
    return [round(x, 12) for x in p.toMatrix().A[:12]]


def vector(v):
    return [round(x, 9) for x in v]


bodies = build_bodies()
poses = {}
for name in K.POSES:
    q, jaw = K.pose_q(name)
    plc = K.placements(*q, jaw=jaw)
    poses[name] = dict(
        q=list(q),
        gap=jaw,
        grip=fb_theta(jaw),
        frames={g: matrix(plc[g]) for g in bodies},
    )

items = []
for group, parts in bodies.items():
    for part in parts:
        shape = part.vis.copy()
        # Keep the local origin on the part, with repeated geometry in the same frame.
        pose = shape.Placement
        shape.Placement = App.Placement()
        c = shape.BoundBox.Center
        shape.translate(-c)
        pose = pose.multiply(App.Placement(c, App.Rotation()))
        file = f"{len(items):03}.step"
        shape.exportStep(str(out / file))
        items.append(
            dict(
                group=group,
                name=part.name,
                kind=part.kind,
                source=part.src,
                color=part.color,
                location=part.where,
                file=file,
                local=matrix(pose),
                density=K.MAT.get(part.kind),
                mass=K.part_mass_g(part),
                solids=len(shape.Solids),
                volume=shape.Volume,
                area=shape.Area,
                centers=[vector(s.CenterOfMass) for s in shape.Solids],
                volumes=[s.Volume for s in shape.Solids],
            )
        )
data = dict(
    parts=items,
    poses=poses,
    sequences=K.SEQUENCES,
    axes=K.K,
    roll=K.ROLL_Z,
    gripper=fb_pivots(),
    source="da6bff2faafd46b6251fc08847e6e8d6f7c43961",
)
(out / "reference.json").write_text(json.dumps(data, indent=2))
print(len(items), sum(p["solids"] for p in items), len(poses))
