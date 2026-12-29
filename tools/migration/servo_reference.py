"""Extract only the Rev B printed drive parts via ARC's FreeCAD launcher."""

import json
import sys
from pathlib import Path

root, out = map(Path, sys.argv[1:])
sys.path.insert(0, str(root / "cad"))
import FreeCAD as App
from arm import base

if (base.BASE_DRIVE, base.BUILD) != ("GEARED", "PRINTED"):
    raise ValueError("Expected printed servo drive")
# Scoped to the extraction process. Give the stock involutes backlash and
# clear the rear connector corners without moving the foot or bearing axes.
base.GEAR_CD += 0.30
pocket = base.IF_STS["pocket"]
pocket["boss_d"] = 6.4
pocket["window"] = [11.7, 29.3, -7.3, 7.3]
shoulder, pinion, _ = base.drive_layout()
gear = base.GEAR
items = []
for j, (side, sign, driven) in enumerate([("L", -1, "UPPER"), ("R", 1, "CRANK")], 1):
    tower = base._geared_tower_side(side, sign)
    output = base.motor_hub(sign, journal=j == 2) + base.drive_gear_parts(sign, j)
    for p in tower + output:
        if p.name.startswith(("BHCS_M3x12_foot_", "Insert_M3_base_")):
            continue  # Existing deck hardware
        group = driven if p in output else "GROUND"
        if p.name.startswith(("Servo_Horn_", "Pinion_", "BHCS_M3x8_pinion_")):
            group = f"PINION{j}"
        shape = p.vis.copy()
        pose = shape.Placement
        shape.Placement = App.Placement()
        c = shape.BoundBox.Center
        shape.translate(-c)
        pose = pose.multiply(App.Placement(c, App.Rotation()))
        shape.exportStep(str(out / (p.name + ".step")))
        items.append(
            {
                "name": p.name,
                "group": group,
                "source": p.src,
                "kind": p.kind,
                "color": p.color,
                "local": list(pose.toMatrix().A[:12]),
                "solids": len(shape.Solids),
                "volume": shape.Volume,
            }
        )
(out / "servo.json").write_text(
    json.dumps(
        {"shoulder": shoulder, "pinion": pinion, "gear": gear, "parts": items}, indent=2
    )
)
