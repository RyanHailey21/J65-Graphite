# /// script
# dependencies = ["trimesh>=4"]
# ///
"""Check SolidCraft single-body exports against their same-stem CAD measurements."""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh


def check(path):
    body, = json.loads(path.with_suffix(".json").read_bytes())["bodies"]
    mesh = trimesh.load_mesh(path)
    bounds = [body["bbox"][k] for k in ("min", "max")]
    error = mesh.volume / body["volume_mm3"] - 1
    if (not body["closed"] or not mesh.is_volume or body["kernel"]["shells"] != 1
            or not np.allclose(mesh.bounds, bounds, rtol=0, atol=.03)
            or abs(mesh.bounds[0, 2]) > 1e-5 or not abs(error) < .001):
        raise ValueError(f"{path.name}: check shell, bounds and volume ({error:+.3%})")
    print(f"{path.name}: watertight mesh, volume error {error:+.3%}")


if __name__ == "__main__":
    print(f"trimesh {trimesh.__version__}")
    for file in sys.argv[1:]:
        check(Path(file))
