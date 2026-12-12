"""Body appearances shared by the full generator and the quick repaint command."""
import json
from pathlib import Path

# Printed parts use their P number. Hardware uses a shared finish per family.
PALETTE = {
    "P01": ("Track | midnight blue", "#294769"),
    "P02": ("Motor cradle | slate", "#6582A0"),
    "P03": ("Rear sensor | sea green", "#38BA98"),
    "P04": ("Front race | ocean blue", "#397FB2"),
    "P05": ("Sensor arm | turquoise", "#19B5BC"),
    "P06": ("Magnet boss | violet", "#9374CB"),
    "P07": ("Eccentric | vermilion", "#EB5739"),
    "P08": ("Cycloid | amber", "#FFB123"),
    "P09": ("Output | cobalt", "#385BD2"),
    "P10": ("Robot link | orange", "#F27A22"),
    "P11": ("Axle bridge | turquoise", "#12AC97"),
    "screw": ("Socket screws", "#253042"),
    "dowel": ("Stainless track pins", "#CCD7E3"),
    "axle": ("Steel axles", "#75889D"),
    "625ZZ": ("Roller bearing envelopes", "#ADBDCD"),
    "6005": ("Bearing steel", "#C4D2DD"),
    "shaft": ("Shaft steel", "#91A7BA"),
    "5010": ("Motor", "#41495C"),
    "PCB": ("Encoder PCB", "#178754"),
    "AS5600": ("Sensor package", "#20242A"),
    "magnet": ("Magnets", "#C95E92"),
}


def assignments(commands):
    groups = {key: [] for key in PALETTE}
    for command in commands:
        body = command["params"].get("body_name")
        if not body:
            continue
        key = body.split()[0] if body.startswith("P") else next(
            (k for k in PALETTE if k in body.split()), None)
        if key not in groups:
            raise ValueError(f"Choose a finish for {body}")
        groups[key].append(body)
    for key, bodies in groups.items():
        if bodies:
            name, color = PALETTE[key]
            yield dict(command="appearance.assign", params=dict(bodies=bodies, name=name, color=color))


if __name__ == "__main__":
    commands = json.loads(Path("cad/J65.json").read_text())["commands"]
    print(json.dumps(dict(commands=list(assignments(commands))), indent=2))
