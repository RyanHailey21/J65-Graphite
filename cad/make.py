"""J65 assembly layout. Every solid comes from an editable SolidCraft library file."""
from math import cos, radians, sin
from pathlib import Path
import json

if __package__:
    from .drive import ACTIVE as D, PRINTED, SLOTTED_P03, P06_CARRIER, P06_KEEPER, V371, parameters
else:
    from drive import ACTIVE as D, PRINTED, SLOTTED_P03, P06_CARRIER, P06_KEEPER, V371, parameters

LAYERS = dict(Sensor=-335, Motor=-265, Cam=-196, Case=-90, Bridge=22,
              Cycloid=122, Carrier=216, Cover=307)


def circle(diameter, count, offset=0):
    for i in range(count):
        t = radians(offset + i*360/count)
        yield diameter/2*cos(t), diameter/2*sin(t)


def assembly(*, slotted=False):
    commands = []
    groups = {}
    def add(command, **params):
        commands.append(dict(command=command, params=params))

    for name in ("Frame", "Crank", "Disc", "Load"):
        add("component.create", name=name, grounded=name == "Frame", activate=False)

    def place(layer, parent, item, xyz=(0, 0, 0), **options):
        group = f"{layer} - {parent}"
        if group not in groups:
            add("component.create", name=group, parent=parent, activate=False)
            groups[group] = LAYERS[layer]
        part = PRINTED.get(item, item)
        add("component.insert_design", path=f"../Library/{part}.sc", parent=group,
            name=part.split("/")[-1], translate=list(xyz), reuse=True, **options)

    def screws(layer, parent, positions, length, seat, *, down=False, tapped=False):
        options = {}
        if down:
            options.update(axis=[1, 0, 0], angle="180 deg")
        if tapped:
            options.update(parameters={"shankDia": "2.55 mm"})
        for x,y in positions:
            place(layer, parent, f"M3x{length}-socket-head", (x,y,seat), **options)

    # The printed parts, motor and encoder retain their interface datums.
    mount = SLOTTED_P03 if slotted else "P03"
    place("Sensor", "Frame", mount)
    place("Sensor", "Frame", V371 if slotted else "Encoder-AS5600")
    half = float(next(p["expr"] for p in parameters(mount) if p["name"] == "mountPitch").removesuffix(" mm")) / 2
    screws("Sensor", "Frame", [(x,y) for x in (-half,half) for y in (-half,half)], 6, -37, tapped=True)
    place("Sensor", "Crank", P06_CARRIER if slotted else "P06")
    place("Sensor", "Crank", "Magnet-4x2" if slotted else "Magnet-6x2.5")
    if slotted:
        place("Sensor", "Frame", P06_KEEPER)
    screws("Sensor", "Frame", [(-19,0),(19,0)], 16, -42.6, down=True, tapped=True)
    place("Motor", "Frame", "P02")
    place("Motor", "Frame", "Components/Motor-5010-stator")
    rotor = "Motor-5010-button-rotor" if slotted else "Motor-5010-rotor"
    place("Motor", "Crank", "Components/" + rotor)
    screws("Motor", "Frame", circle(69,3,90), 40, -30.3, down=True, tapped=True)
    screws("Motor", "Frame", [(8,0),(-8,0),(0,9.5),(0,-9.5)], 6, -30.3, down=True)
    place("Cam", "Crank", "P07")
    screws("Cam", "Crank", circle(12,4,45), 8, 1)
    inner = "Components/Bearing-6005-inner"
    outer = "Components/Bearing-6005-outer"
    place("Cam", "Crank", inner)
    place("Case", "Frame", outer)
    place("Case", "Frame", "P01")
    for x,y in circle(2*D.pitch_radius,D.lands):
        place("Case", "Frame", f"Dowel-{2*D.track_radius:g}x{D.track_length}", (x,y,40))

    place("Bridge", "Load", "P11")
    for x,y in circle(D.follower_pitch,6,30):
        place("Bridge", "Load", f"Dowel-5x{D.axle_length}", (x,y,15+D.axle_length))
        place("Bridge", "Load", "P12", (x,y,D.roller_base-D.spacer_length))
        place("Bridge", "Load", "Bearing-625ZZ", (x,y,D.roller_base))
        place("Bridge", "Load", "P12", (x,y,D.roller_base+D.roller_width))
    seat = (D.eccentricity, 0, D.disc_base + (D.disc_width-D.bearing_width)/2)
    place("Cycloid", "Crank", inner, seat)
    place("Cycloid", "Disc", outer, seat)
    place("Cycloid", "Disc", "P08")
    place("Carrier", "Load", "P09")
    screws("Carrier", "Load", circle(D.follower_pitch,6), 20, 44.6, tapped=True)
    place("Cover", "Frame", "P04")
    screws("Cover", "Frame", circle(117,6,30), 40, 71, tapped=True)
    for z in (49,62):
        place("Carrier", "Load", inner, (0,0,z))
        place("Cover", "Frame", outer, (0,0,z))

    for name,a,b,x in [("Input","Frame","Crank",0),("Orbit","Crank","Disc",D.eccentricity),
                       ("Output","Frame","Load",0)]:
        add("joint.as_built", type="revolute", name=name, a=a, b=b,
            at=dict(occurrence=a,point=[x,0,0],z=[0,0,1]))
    for name,ratio in [("Orbit",-D.lands/D.ratio),("Output",-1/D.ratio)]:
        add("joint.motion_link",a="Input",b=name,ratio=ratio)
    add("joint.solve")
    add("motion.study",name="Joint",steps=200,keys=[dict(joint="Input",
        points=[[0,-100*D.ratio],[100,0],[200,100*D.ratio]])])
    add("explode.create",name="Axial stack",moves=[
        dict(occurrence=name+":1",translate=[0,0,z]) for name,z in groups.items()])
    add("view.save",name="Assembly overview",
        camera=dict(target=[0,0,96],yaw=-.64,pitch=.45,roll=1.570796,distance=1920,fov=.19))
    return commands


if __name__ == "__main__":
    if Path("check.py").exists():
        raise SystemExit("Use python tools/rebuild.py to stage an assembly")
    import csv
    with Path("cad/J65.csv").open("w", encoding="utf8", newline="") as f:
        rows = csv.writer(f)
        rows.writerow(["name","expression","unit","comment"])
        for p in parameters("P08"):
            rows.writerow([p["name"], p["expr"] if p["name"] != "caseDia" else f"{D.case_diameter:g} mm",
                           p["unit"], p.get("comment","")])
    Path("cad/J65.json").write_text(json.dumps(dict(commands=assembly()),indent=1),encoding="utf8")
