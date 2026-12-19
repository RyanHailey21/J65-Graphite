"""Make the ARC PETG fit plate from the linked arm library. No printer operations."""

from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cad.arm import LAYOUT, command
from tools.arc import run
from tools.parts import document

# Part occurrence, center X/Y, distance to the bed, local axis pointing up.
# The slicer centers the entire plate. Tall parts stay together on the right.
LAYOUT_MM = [
    ("Level_Rocker_CF3", 50, 37, 1.5, "+Y"),
    ("Wrist_Level_Member_CF3", 143, 36, 1.5, "+Y"),
    ("Crank_L", 51, 94, 2.75, "-Y"),
    ("Crank_R", 51, 129, 3, "-Y"),
    ("Wrist_Servo_Cradle", 143, 97, 22.725, "+Y"),
    ("Roll_Housing", 137, 145, 31, "+Z"),
    ("J1_Output_Hub", 15, 174, 17.9, "+Y"),
    ("J2_Output_Hub_Journal", 50, 174, 19.4, "-Y"),
    ("Roll_Hub", 88, 174, 8, "-X"),
    ("Level_Hub_Elbow", 124, 186, 7.25, "+Y"),
    ("Level_Hub_Wrist", 150, 186, 7.25, "+Y"),
    ("Wrist_Shaft_Coupler", 181, 186, 1, "+Y"),
    ("Spacer_G1", 191, 9, 3, "+Y"),
    ("Sleeve_E_outer", 191, 27, 2, "+Y"),
    ("FA_Standoff_D8_0", 191, 46, 16.5, "+Y"),
    ("FA_Standoff_D8_1", 191, 64, 16.5, "+Y"),
    ("Tube_B", 191, 82, 16.5, "+Y"),
    ("Tube_A", 191, 100, 27.5, "+Y"),
    ("Wrist_Shaft_D10x71", 173, 132, 35.5, "-Y"),
    ("UA_Standoff_D8_0", 191, 119, 44, "+Y"),
    ("UA_Standoff_D8_1", 191, 150, 44, "+Y"),
    ("Elbow_Shaft_D10x101", 173, 157, 50.5, "+Y"),
]
ROTATIONS = {
    "+Y": ([1, 0, 0], 90),
    "-Y": ([1, 0, 0], -90),
    "+Z": ([1, 0, 0], 0),
    "-X": ([0, 1, 0], 90),
}
STAGE = ROOT / "build/arc-petg"


def plate(data):
    parts = {p["name"]: p for p in data["parts"]}
    result = []
    for name, x, y, z, up in LAYOUT_MM:
        axis, degrees = ROTATIONS[up]
        result.append(
            command(
                "component.insert_design",
                name=name,
                path="../../Library/Arm/" + parts[name]["path"],
                reuse=True,
                translate=[x, y, z],
                axis=axis,
                angle=f"{degrees} deg",
            )
        )
    result.append(
        command(
            "view.set_home",
            camera=dict(target=[100, 100, 8], yaw=0, pitch=1.18, distance=570, fov=0.5),
        )
    )
    return result


def check(bodies):
    if len(bodies) != len(LAYOUT_MM):
        raise ValueError("Every placement must be a single solid")
    boxes = []
    for b in bodies:
        lo, hi = b["bbox"]["min"], b["bbox"]["max"]
        if (
            not b["closed"]
            or abs(lo[2]) > 0.001
            or min(lo[:2]) < -0.01
            or max(hi[:2]) > 200.01
        ):
            raise ValueError(f"Check orientation of {b['name']}: {b['bbox']}")
        for name, p, q in boxes:
            if max(max(lo[i] - q[i], p[i] - hi[i]) for i in [0, 1]) < 4.99:
                raise ValueError(
                    f"Insufficient separation between {name} and {b['name']}"
                )
        boxes.append((b["name"], lo, hi))


def main():
    STAGE.mkdir(parents=True, exist_ok=True)
    model = STAGE / "ARC-fit.sc"
    mesh = STAGE / "ARC-fit.stl"
    ops = plate(json.loads(LAYOUT.read_bytes()))
    ops.append(command("file.export", path=str(mesh), chord=0.012, overwrite=True))
    result = run(STAGE, ops, STAGE / "bodies.json", save=model, measure=True)
    check(result["bodies"])
    if len(document(model)["links"]) != len(
        {c["params"]["path"] for c in ops if c["command"] == "component.insert_design"}
    ):
        raise ValueError("Check shared definitions")
    print(len(result["bodies"]), "closed parts on bed", mesh)


if __name__ == "__main__":
    main()
