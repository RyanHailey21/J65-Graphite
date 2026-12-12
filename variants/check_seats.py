"""Check the two exported STL seat patterns and ideal follower clearances."""
from math import cos, sin, pi, hypot
from pathlib import Path
from struct import iter_unpack


def points(part):
    data = Path("Print", part + ".stl").read_bytes()
    return {(t[i], t[i+1], t[i+2]) for t in iter_unpack("<12fH",data[84:]) for i in (3,6,9)}


def circle(vertices, angle, radius, z):
    x,y = 38*cos(angle),38*sin(angle)
    edge = [(u,v) for u,v,h in vertices if abs(h-z)<.001 and abs(hypot(u-x,v-y)-radius)<.001]
    assert len(edge)>40, (angle,radius,z,len(edge))
    assert max(abs(sum(coord)/len(edge)-target) for coord,target in zip(zip(*edge),(x,y)))<.01


for part,bottom,top,face in [('P09',0,4.95,0),('P11',1.35,6.30,6.30)]:
    vs = points(part)
    for i in range(6):
        axis = (i+.5)*pi/3
        for z in (bottom,top):
            circle(vs,axis,2.55,z)
        circle(vs,axis,3.6,face)
        if part=='P11':
            circle(vs,i*pi/3,5.4,32.5)
            circle(vs,i*pi/3,1.275,32.5)
        else:
            circle(vs,i*pi/3,1.7,.8)
            circle(vs,i*pi/3,3.15,12.8)
    print(part,'six aligned axle holes and lands, six tie positions verified')
print('Nominal model clearances in mm, before manufacturing error')
print('Axle endplay / roller stack endplay',round(50.15-14.85-35,3),round(45.2-19.8-25,3))
print('Minimum embedment past plate face at either axial stop',round(19-(50.15-35),3))
print('Minimum column radial gap at nominal orbit',round(7-5.4-.6,3))
print('Disc axial gaps, rear and front',19.5-19,46-45.5)
print('Output shift relative to Rev E',85-79)
