"""Check the STEP disc volume using adaptive surface integration for its splines."""
from motion import D
import cadquery as cq
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
import json
from math import dist
solids=cq.importers.importStep("cad/J65.step").val().Solids()
s=next(s for s in solids if abs(s.BoundingBox().zlen-16)<.01 and s.BoundingBox().xlen>105)
ref=next(b for b in json.load(open("reports/measure.json"))["bodies"] if b["name"]=="P08 Cycloid")
p=GProp_GProps()
BRepGProp.VolumeProperties_s(s.wrapped,p,1e-8)
print('Adaptive STEP volume / SolidCraft volume mm3',p.Mass(),ref["volume_mm3"])
print('Center deviation mm',dist(p.CentreOfMass().Coord(),ref["center_of_mass"]))
assert abs(p.Mass()/ref["volume_mm3"]-1)<.0001
assert dist(p.CentreOfMass().Coord(),ref["center_of_mass"])<.001

# Check actual STEP surfaces independently from native body bounding boxes.
from math import pi, cos, sin
def cylinders(part):
    for face in part.Faces():
        if face.geomType()=='CYLINDER':
            cyl=face._geomAdaptor().Cylinder()
            pt=cyl.Location()
            if abs(cyl.Axis().Direction().Z())>.999999:
                bounds=face.BoundingBox()
                yield (pt.X(),pt.Y(),cyl.Radius(),bounds.zmin,bounds.zmax)
def seat(part,x,y,r,z0,z1):
    target=(x,y,r,z0,z1)
    matches=[v for v in cylinders(part) if dist(v,target)<1e-4]
    assert matches,(target,list(cylinders(part))[:6])
    print('STEP x,y,r,z0,z1 mm',tuple(round(v,5) for v in matches[0]))
p07=next(part for part in solids if abs(part.BoundingBox().zmin+5)<1e-4 and abs(part.BoundingBox().zmax-33.5)<1e-4)
seat(p07,D.eccentricity,0,12.5,13,33.5)
seat(s,D.eccentricity,0,23.5,19.5,33.5)
seat(s,D.eccentricity,0,20,33.5,35.5)
for i in range(4):
    t=pi/4+i*pi/2
    seat(p07,6*cos(t),6*sin(t),2.95,1,33.5)
for diameter in (35,47):
    race=next(part for part in solids if abs(part.BoundingBox().zmin-21.5)<1e-4 and abs(part.BoundingBox().xlen-diameter)<1e-4)
    seat(race,D.eccentricity,0,diameter/2,21.5,33.5)
