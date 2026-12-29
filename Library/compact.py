"""Standalone drive. Native linked parts, mm, motor mounting face at Z -5."""
from math import pi
from cad.arm import command as c
from cad.drive import COMPACT as D, COMPACT_PRINTED, circle
from Library.Arm.Prototypes.links import PETG, cylinder

INNER, OUTER = "Bearing-6805-inner", "Bearing-6805-outer"
TRACK = list(circle(2*D.pitch_radius, D.lands))
PINS = list(circle(D.follower_pitch, 6, 30))
POSTS = list(circle(D.follower_pitch, 6))
# Three pairs on pin-gap bisectors, allowing for the odd pin count.
BOLTS = [p for i, p in enumerate(circle(76.2, D.lands, 180/D.lands)) if i % 11 in (0, 5)]
INPUT, PIN_END, AXLE_END, TIE_SEAT = 1.2, 38.8, 34.6, 32.4
LID, OUTPUT = 36, 40.6
INPUT_END = INPUT + D.bearing_width
BRIDGE_TOP = D.disc_base - .5
CARRIER_BASE = D.disc_base + D.disc_width + .5
CARRIER_TOP = LID - .4
RACE_END = OUTPUT + D.bearing_width
OUTPUT_FACE = RACE_END + 1.0  # Keep the mounting face proud of the stationary cover.
SEAT = D.midplane - D.bearing_width/2
POST_DIA = 7.2
JOURNAL, POCKET = 24.94, 37.08
FRAME, BLUE, GOLD, GRAPHITE = "#246777", "#3197A3", "#EE8439", "#344556"


def blank(n, d, z, top):
    return [c("solid.cylinder", name="Blank", body_name=n, diameter=d,
              height=top-z, base=[0,0,z], operation="new")]


def finish(n, color, steel=False):
    # Bearing solids represent the swept envelopes, not the rolling elements.
    material = "Bearing steel envelope" if steel else PETG
    return [c("material.create", name=material, density_g_cm3=7.85 if steel else 1.27),
            c("material.assign", bodies=[n], material=material),
            c("appearance.assign", bodies=[n], color=color)]


def pattern(n, name, points, dia, start, end, op="cut"):
    return [cylinder(n, f"{name} {i}", x, y, dia, start, end-start, op)
            for i,(x,y) in enumerate(points,1)]


def axial(n, name, dia, start, end, op="cut", x=0):
    return cylinder(n, name, x, 0, dia, start, end-start, op)


def housing():
    n = "P01 Track"
    ops = blank(n,D.case_diameter,0,LID)
    ops += [axial(n,"Bridge pocket",64,INPUT_END,37),
            axial(n,"Orbit clearance",70.7,BRIDGE_TOP,37),
            axial(n,"Outer race shoulder",34,-1,9),
            axial(n,"Input bearing",POCKET,INPUT,9)]
    ops += pattern(n,"Dowel socket",TRACK,3.15,PIN_END-D.track_length-.15,37)
    ops += pattern(n,"Motor tie",circle(69,3,90),2.6,-1,10.5)
    ops += pattern(n,"Cover pilot",BOLTS,2.6,23.8,37)
    ops += pattern(n,"Vent",circle(51,12,15),9.6,-1,9)
    return ops+finish(n,FRAME)


def cover():
    n = "P04 Front race"
    ops = blank(n,D.case_diameter,LID,OUTPUT)
    ops += [axial(n,"Bearing tower",44,OUTPUT,RACE_END,"join"),
            axial(n,"Shoulder",34,LID-1,RACE_END+1),
            axial(n,"Output bearing",POCKET,OUTPUT,RACE_END+1)]
    ops += pattern(n,"Capture",TRACK,3.2,35,PIN_END+.2)
    ops += pattern(n,"Tie clearance",BOLTS,3.4,35,42)
    ops += pattern(n,"Vent",circle(55,12,15),8.2,35,42)
    return ops+finish(n,GRAPHITE)


def crank():
    n = "P07 Eccentric"
    ops = blank(n,JOURNAL,-5,INPUT_END)
    ops += [c("solid.cone",name="Printable transition",base=[0,0,INPUT_END],
              diameter=JOURNAL,top_diameter=28,height=2,operation="join",targets=[n]),
            axial(n,"Inner race shoulder",28,INPUT_END+2,SEAT,"join"),
            axial(n,"Eccentric journal",JOURNAL,SEAT,SEAT+D.bearing_width,"join",D.eccentricity),
            axial(n,"Motor pilot",4.2,-6,.3)]
    holes = list(circle(12,4,45))
    ops += pattern(n,"Motor screw",holes,3.3,-6,26)
    ops += pattern(n,"Head and tool",holes,5.9,1,26)
    return ops+finish(n,GOLD)


def disc():
    n = "P08 Cycloid"
    # Offset the locus of a fixed pin in the orbiting disc frame by its
    # radius + relief, along the unit normal. SolidCraft fits the periodic curve.
    r, e, count = D.pitch_radius, D.eccentricity, D.lands
    k = count*e/r
    def component(fn):
        a, b = f"{fn}(t rad)", f"{fn}({count} * t rad)"
        scale = f"sqrt({1+k*k} - {2*k} * cos({count-1} * t rad))"
        return f"{r} * {a} - {e} * {b} - {D.tool_radius} * ({a} - {k} * {b}) / {scale}"
    ops = [c("sketch.create", name="Pin envelope", plane=dict(
                origin=[0,0,D.disc_base],x_dir=[1,0,0],y_dir=[0,1,0])),
           *[c("sketch.equation_curve",x=component("cos"),y=component("sin"),
               start=i*pi/4,end=(i+1)*pi/4,tolerance=.004) for i in range(8)],
           c("sketch.finish"),
           c("solid.extrude",name="Lobes",body_name=n,distance=D.disc_width,operation="new"),
           axial(n,"Bearing shoulder",34,16,28),
           axial(n,"Centered outer race",POCKET,SEAT,28)]
    ops += pattern(n,"Follower",PINS,2*D.window_radius,16,28)
    ops += pattern(n,"Tie clearance",POSTS,POST_DIA+2*(D.eccentricity+.4),16,28)
    return ops+finish(n,GOLD)


def bridge():
    n = "P11 Axle bridge"
    ops = blank(n,61,8.65,BRIDGE_TOP)
    ops += [axial(n,"Input clearance",31,8,17)]
    ops += pattern(n,"Column",POSTS,POST_DIA,BRIDGE_TOP,CARRIER_BASE,"join")
    ops += pattern(n,"Pilot",POSTS,2.6,15.5,28)
    ops += pattern(n,"Axle seat",PINS,5.12,AXLE_END-D.axle_length-.1,17)
    ops += pattern(n,"Window",circle(43,12,15),6.8,8,17)
    return ops+finish(n,BLUE)


def output():
    n = "P09 Output"
    # All seats are recessed. No positive features below the bed plane.
    ops = blank(n,61,CARRIER_BASE,CARRIER_TOP)
    ops += [axial(n,"Inner race shoulder",28,CARRIER_TOP,OUTPUT,"join"),
            axial(n,"Output journal",JOURNAL,OUTPUT,OUTPUT_FACE,"join"),
            axial(n,"Output pilot",8.15,OUTPUT_FACE-10.6,OUTPUT_FACE+1)]
    ops += pattern(n,"Output M3",circle(16,4,45),2.6,OUTPUT_FACE-11.6,OUTPUT_FACE+1)
    ops += pattern(n,"Axle seat",PINS,5.12,27,AXLE_END+.1)
    ops += pattern(n,"Tie",POSTS,3.4,27,36)
    ops += pattern(n,"Flush screw",POSTS,6.1,TIE_SEAT,LID)
    ops += pattern(n,"Window",circle(43,12,15),6.8,27,36)
    return ops+finish(n,BLUE)


def bearing(inner):
    n = "6805 inner" if inner else "6805 outer"
    od, bore = (30.9,25) if inner else (37,31.1)
    return (blank(n,od,0,D.bearing_width)+[axial(n,"Bore",bore,-1,8)]
            + finish(n,"#A9B6BD" if inner else "#778590",True))


def recipes():
    parts = dict(P01=housing,P04=cover,P07=crank,P08=disc,P09=output,P11=bridge)
    return {**{COMPACT_PRINTED[key]: recipe() for key,recipe in parts.items()},
            INNER:bearing(True),OUTER:bearing(False)}
