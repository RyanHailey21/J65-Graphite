"""Export the existing printed ARC reference via its own FreeCAD entry point."""
import json
import os
from collections import defaultdict
from pathlib import Path
import sys

root = Path(os.environ["ARC_ROOT"])
sys.path.insert(0, str(root/"cad"))
from arm import base, kinematics as K
from arm.bodies import build_bodies
from arm.cycloid import frame_foot_fasteners, cyc_output_parts
import Part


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
q, jaw = K.pose_q("STOW")
parts = K.placed(build_bodies(), *q, jaw=jaw, which="vis")
colors = defaultdict(list)
for group, part, shape in parts:
    colors[part.color].append(shape)
for color, shapes in colors.items():
    Part.makeCompound(shapes).exportStep(str(out/(color+".step")))
(out/"pose.json").write_text(json.dumps(dict(angles=q, shoulder=K.joints(*q[:2])["S"],
    names=[p.name for _,p,_ in parts], solids=sum(len(s.Solids) for _,_,s in parts))))
