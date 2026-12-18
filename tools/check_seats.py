"""Check the two exported STL seat patterns and ideal follower clearances."""
from motion import D
from math import cos, sin, pi, hypot, atan2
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
            circle(vs,i*pi/3,5.4,22.5)
            circle(vs,i*pi/3,1.275,22.5)
        else:
            circle(vs,i*pi/3,1.7,.8)
            circle(vs,i*pi/3,3.15,12.8)
    print(part,'six aligned axle holes and lands, six tie positions verified')
# Both cylindrical lips must retain a pin and clear a centered disc on insertion.
spacer=points('P12')
for z in (0,5):
 radii={round(hypot(x,y),3) for x,y,h in spacer if abs(h-z)<.001}
 assert radii=={2.625,3.5},radii
# Shield starts at radius 3.89 on the stock 625ZZ envelope. Allow for a loose axle fit.
clearance=3.89-3.5-(2.625-2.5)
assert clearance>0
print('Spacer radial shield margin at full nominal bore offset mm',round(clearance,3))
def section(part,z):
 data=Path('Print',part+'.stl').read_bytes()
 for t in iter_unpack('<12fH',data[84:]):
  for i,j in ((3,6),(6,9),(9,3)):
   if (t[i+2]<z)!=(t[j+2]<z):
    f=(z-t[i+2])/(t[j+2]-t[i+2])
    yield (t[i]+f*(t[j]-t[i]),t[i+1]+f*(t[j+1]-t[i+1]),z)


housing=points('P01')
cover=points('P04')
# Section just below the groove transition, where only part of the
# cylindrical wall ends. Test the blind ends and both cover diameters.
def sockets(vertices, radius, levels):
 for z in levels:
  plane=[(x,y) for x,y,h in vertices if abs(h-z)<.001]
  for i in range(D.lands):
   a=2*pi*i/D.lands
   cx,cy=D.pitch_radius*cos(a),D.pitch_radius*sin(a)
   angles=sorted(atan2(y-cy,x-cx) for x,y in plane if abs(hypot(x-cx,y-cy)-radius)<.001)
   assert angles and max(b-a for a,b in zip(angles,angles[1:]+[angles[0]+2*pi]))<.1,(i,z,radius)
 print(D.lands,'closed socket circles at local Z',levels,'diameter',2*radius)

sockets(housing,1.58,(14.9,))
sockets(set(section("P01",18.45)),1.58,(18.45,))
sockets(cover,1.62,(.6,3.6))
sockets(cover,1.9,(0,.6))
outer=max(hypot(x,y) for x,y,h in points('P08'))
entry=min(hypot(x,y) for x,y,h in housing if h>18.501)
assert outer<entry
print('Centered disc entry radial margin mm',round(entry-outer,3))
play=40.2-14.9-D.track_length
assert 0<play<.5
print('Pin endplay / minimum straight engagement each end mm',round(play,3),round(18.5-14.9-play,3),round(3.6-.6-play,3))
print('Nominal model clearances in mm, before manufacturing error')
print('Axle endplay / roller stack endplay',round(40.15-14.85-25,3),round(35.2-19.8-D.stack_width,3))
print('Minimum embedment past plate face at either axial stop',round(19-(40.15-25),3))
print('Minimum column radial gap at nominal orbit',round(7.75-5.4-D.eccentricity,3))
print('Disc axial gaps, rear and front',19.5-19,36-35.5)
print('Output shift relative to Rev E',75-79)
