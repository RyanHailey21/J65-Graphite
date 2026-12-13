"""Generate one J65 assembly in a staging directory."""
import json, math
from pathlib import Path
from drive import ACTIVE as D
import finish as style
import materials

if Path("check.py").exists():
 raise SystemExit("Use python tools/rebuild.py to stage the assembly")
disc_base=D.disc_base
disc_width=D.disc_width
race_width=D.bearing_width
race_base=disc_base+(disc_width-race_width)/2
race_end=race_base+race_width
from palette import assignments, PALETTE
PALETTE.update(style.FINISHES)
from math import pi,sin,cos
c=[]
def add(command,**params):c.append(dict(command=command,params=params))
csv=f"""name,expression,unit,comment
ringCount,{D.lands},,Integral lobes - pattern topology fixed
lobes,ringCount - 1,,Disc lobes
pitchRad,{D.pitch_radius:g} mm,mm,Track center radius
ecc,{D.eccentricity:g} mm,mm,Fixed mate offset and crank step must match
trackRad,{D.track_radius:g} mm,mm,Integral circular land
relief,{D.relief:g} mm,mm,Normal running allowance
toolRad,trackRad + relief,mm,Envelope
factorK,ringCount * ecc / pitchRad,,Curtate coefficient
outPitch,{D.follower_pitch} mm,mm,Follower pitch
pinDia,{D.follower_diameter} mm,mm,Integral PETG posts
pinGap,{D.follower_clearance:.2f} mm,mm,Radial clearance
windowDia,pinDia + 2 * (ecc + pinGap),mm,Follower bore
discThick,{disc_width} mm,mm,Fixed stack
caseDia,{D.case_diameter:g} mm,mm,Track wall OD
ratio,lobes,,Load turns once per this many motor turns
"""
open('cad/J65.csv','w').write(csv)
add('parameters.import',text=csv)
def group(n):
 add('component.activate',component='root')
 add('component.create',name=n,grounded=n=='Housing')
def cyl(n,d,z,h,p=(0,0),op='new'):
 add('solid.cylinder',diameter=d,base=[*p,z],height=h,operation=op,**({'body_name':n} if op=='new' else {'targets':[n]}))
def cut(n,d,z,h,p=(0,0)):cyl(n,d,z,h,p,'cut')
def join(n,d,z,h,p=(0,0)):cyl(n,d,z,h,p,'join')
def start(z):add('sketch.create',plane='XY',offset=z)
def circle(d,p=(0,0)):add('sketch.circle.center',center=list(p),diameter=d)
def end(n,h,op='new'):
 add('sketch.finish')
 add('solid.extrude',distance=h,operation=op,**({'body_name':n} if op=='new' else {'targets':[n]}))
def ring(n,d,b,z,h,p=(0,0),holes=[]):
 start(z);circle(d,p)
 if b:circle(b,p)
 for dia,pts in holes:
  for q in pts:circle(dia,q)
 end(n,h)
def pts(d,k,a=0):
 return [(f'{d} / 2 * cos({a+i*360/k} deg)',f'{d} / 2 * sin({a+i*360/k} deg)') if type(d)==str else (round(d/2*cos((a+i*360/k)*pi/180),8),round(d/2*sin((a+i*360/k)*pi/180),8)) for i in range(k)]
def holes(n,d,z,h,points):
 start(z)
 for p in points:circle(d,p)
 end(n,h,'cut')
def hexagon(af,p=(0,0)):
 if type(af)==str:return add('sketch.line',points=[[f'({af}) / sqrt(3) * {f}({i*60} deg)' for f in ['cos','sin']] for i in range(6)],closed=True)
 add('sketch.polygon.inscribed',center=list(p),sides=6,radius=f'({af}) / sqrt(3)' if type(af)==str else af/3**.5)
def cap(n,p,d,z,l,hd,hh,af):
 cyl(n,d,z-l,l,p);join(n,hd,z,hh,p)
 start(z+hh*.48);hexagon(af,p);end(n,hh*.62,'cut')
def box(n,x,y,z,w,d,h,op='new'):
 add('solid.box',corner=[x,y,z],length=w,width=d,height=h,operation=op,**({'body_name':n} if op=='new' else {'targets':[n]}))
def holebox(n,*a):box(n,*a,'cut')
def move(ps,x):return [(u+x,v) for u,v in ps]
def eq(f):
 a=f+'(t rad)';b=f+'(ringCount * t rad)'
 return f'pitchRad * {a} - ecc * {b} - toolRad * ({a} - factorK * {b}) / sqrt(1 + factorK * factorK - 2 * factorK * cos(lobes * t rad))'
def screw(n,d,z,h,p,reverse=False):
 cyl(n,d,z,h,p)
 join(n,5.5,z+h if reverse else z-3,3,p)
 if reverse and n.startswith(('Shell','Arm','Link')):
  start(z+h+1.55);hexagon(2.5,p);end(n,1.6,'cut')
def bearing(n,d,b,z,h,p=(0,0)):
 ring(n,d,b,z,h,p)
def vents(n, z, depth, inner, outer, pattern):
 # Tapered windows leave radial ribs. Use chords shorter than the rim width.
 start(z)
 for center, half in pattern:
  points=[]
  for r,direction in ((outer,1),(inner,-1)):
   for i in range(-3,4):
    a=(center+direction*i*half/3)*pi/180
    points.append([r*cos(a),r*sin(a)])
  add('sketch.line',points=points,closed=True)
 end(n,depth,'cut')

base=[(8,0),(-8,0),(0,9.5),(0,-9.5)]
bell=pts(12,4,45)
stud=pts(69,3,90)
front=pts(117,6,30)
anchor=pts(106,6)
rp=pts('pitchRad * 2',D.lands)
op=pts('outPitch',6,30)
ears=pts(17,4,45)

back=[(-19,0),(19,0)]
ties=pts('outPitch',6,0)
output_seats=(49,62)


def pin_housing(D):
 group('Frame')
 n='P01 Track'
 cyl(n,'caseDia',0,42)
 style.bevel(add,n,'Case foot',1.35,[[0,D.case_diameter/2,0]])
 style.bevel(add,n,'Lower split line',.55,[[0,D.case_diameter/2,42]])

 for p in front:join(n,7,0,42,p)
 cut(n,40,-1,56)
 cut(n,47,-1,13)
 # Open grooves with closed sockets below the disc and a retaining lip on P04.
 cut(n,107.50,13,31)
 holes(n,3.12,9.9,34,rp)
 cut(n,109,40,3)
 holes(n,2.55,30,13,front)
 holes(n,2.55,-1,12,stud)
 holes(n,2.55,-1,9.5,anchor)
 # Leave three wide stud spokes and three intermediate ribs.
 vents(n,-1,15,27,49,[(60*i,D.vent_angle) for i in range(6)])
 for i,p in enumerate(rp,1):cyl('Track dowel %02d'%i,'2 * trackRad',10,D.track_length,p)


def motor_cradle():
 n='P02 Motor cradle'
 cyl(n,80,-30.3,4)
 style.bevel(add,n,'Cradle rim',1,[[0,40,-30.3]])
 cut(n,10,-31,6)
 holes(n,3.35,-31,6,base)
 holes(n,13,-31,6,pts(56,6))
 for p in stud:join(n,8,-26.3,26.3,p)
 holes(n,3.4,-31,32,stud)
 holes(n,2.55,-31,6,back)
 for i,p in enumerate(stud):screw('Cradle screw %d'%i,2.55,-30.3,40,p)
 cyl('5010 stator',24,-26.3,4)
 holes('5010 stator',3,-27,4,base)
 for i,p in enumerate(base):screw('Motor base screw %d'%i,3,-30.3,6,p)


def encoder_mount():
 n='P03 Rear sensor'
 box(n,-24,-13,-42.6,48,26,4)
 style.radius(add,n,'Rear cap corners',4,style.corners(-24,24,13,-41))
 for p in back:join(n,9,-38.6,8.3,p)
 holes(n,3.4,-43,14,back)
 for i,p in enumerate(back):screw('Rear sensor screw %d'%i,2.55,-42.6,16,p)
 box('Motor PCB',-11.5,-11.5,-38.6,23,23,1.6)
 box('Motor AS5600',-2.5,-3,-37,5,6,1.5)


def front_cover(D):
 n='P04 Front race'
 cyl(n,'caseDia',42,11)
 style.bevel(add,n,'Front rim and split line',.55,[[0,D.case_diameter/2,42],[0,D.case_diameter/2,53]])
 for p in front:join(n,7,42,11,p)
 join(n,108.6,40.2,1.8)
 cut(n,98,39,10)
 join(n,56,53,21)
 cut(n,47,48,28)
 vents(n,47,8,30,51,[(30+60*i,D.cover_vent_angle) for i in range(6)])
 style.bevel(add,n,'Bearing tower rim',1.1,[[0,28,74]])
 style.index_marks(add,n)
 style.engrave(add,n,73.36,[[[24.1,0],[26.8,-2],[26.8,2]]],'Stationary home index')
 holes(n,3.4,41,15,front)
 for i,p in enumerate(front):screw('Shell screw %d'%i,2.55,31,22,p,True)
 bearing('6005 crank outer',47,35.1,0,12)
 for i,z in enumerate(output_seats):bearing('6005 out outer %d'%i,47,35.1,z,race_width)


def magnet_boss():
 group('Crank')
 cyl('5010 bell',50,-22.3,17.3)
 holes('5010 bell',3,-9,5,bell)
 cyl('Rotor shaft',4,-5,4.7)
 cyl('Rear shaft end',5,-27.8,1.5)
 n='P06 Magnet boss'
 cyl(n,8.6,-31.5,4.8)
 cut(n,5.1,-27.9,2)
 cyl('Motor magnet',6,-34,2.5)


def eccentric():
 n='P07 Eccentric'
 cyl(n,25,-5,18)
 join(n,25,13,race_end-13,('ecc',0))
 cut(n,4.15,-6,6.3)
 holes(n,3.3,-6,race_end+8,bell)
 holes(n,5.9,1,race_end+1,bell)
 for i,p in enumerate(bell):screw('Bell screw %d'%i,3,-7,8,p,True)
 bearing('6005 crank inner',35,25,0,12)
 bearing('6005 inner',35,25,race_base,race_width,('ecc',0))


def cycloidal_disc(D):
 group('Disc')
 start(disc_base)
 k=D.lands*D.eccentricity/D.pitch_radius
 shift=math.acos((1+D.lands*k*k)/((D.lands+1)*k))/(2*pi)
 seams=[shift+i for i in list(range(0,D.ratio,3))+[D.ratio]]
 for l,h in zip(seams,seams[1:]):add("sketch.equation_curve",x="ecc + "+eq("cos"),y=eq("sin"),start=2*pi*l/D.ratio,end=2*pi*h/D.ratio,tolerance=.00032)
 circle(40,('ecc',0))
 for u,v in op:circle('windowDia',('ecc + '+u,v))
 for u,v in pts(D.follower_pitch,6,0):circle(14,(f'ecc + {u}',v))
 end('P08 Cycloid','discThick')
 cut('P08 Cycloid',47,12,race_end-12,('ecc',0))
 bearing('6005 outer',47,35.1,race_base,race_width,('ecc',0))


def output_carrier(D):
 group('Load')
 n='P09 Output'
 cyl(n,94,36,12)
 vents(n,35,14,17,30,[(60*i,D.carrier_vent_angle) for i in range(6)])
 join(n,31,48,1)
 join(n,25,49,26)
 cut(n,9,35,41)
 # Pilots support the inner races while keeping the roller faces clear.
 for p in op:join(n,7.2,35.2,.8,p)
 holes(n,5.10,35,5.15,op)
 for i,p in enumerate(op,1):
  cyl('Follower axle %d'%i,5,15,D.axle_length,p)
  for j in range(D.rollers_per_axle):
   ring('625ZZ roller %d-%d'%(i,j+1),'pinDia',5,20+5*j,5,p)
 holes(n,2.55,63,13,ears)
 holes(n,3.4,35,14,ties)
 holes(n,6.3,44.6,5,ties)


def axle_bridge():
 n='P11 Axle bridge'
 ring(n,90,60,13.5,5.5)
 for p in op:join(n,7.2,19,.8,p)
 holes(n,5.10,14.85,6,op)
 for p in ties:join(n,10.8,19,17,p)
 holes(n,2.55,23.5,14,ties)
 for i,p in enumerate(ties):screw('Bridge screw %d'%i,2.55,24.6,20,p,True)

 for i,z in enumerate(output_seats):bearing('6005 out inner %d'%i,35,25,z,race_width)


def output_link(D):
 n='P10 Robot link'
 link_holes=[-34-i*D.link_hole_spacing for i in range(4)]
 box(n,-100,-11,75,100,22,10)
 join(n,34,75,10)
 join(n,22,75,10,(-100,0))
 style.radius(add,n,'Link shoulders',7,[[-12.96,11,80],[-12.96,-11,80]])
 style.bevel(add,n,'Link perimeter',.95,[[-65,11,85]])
 holes(n,3.35,74,12,ears)
 holes(n,6.1,81.6,5,ears)
 cut(n,8.2,74,12,(-100,0))
 holes(n,13,74,12,[(-34,0),(-50,0),(-66,0),(-82,0)])
 style.bevel(add,n,'Link window rims',.65,[[x,6.5,85] for x in link_holes])
 style.bevel(add,n,'Link eye',.55,[[-100,4.1,85]])
 style.signature(add,n)
 style.engrave(add,n,84.36,[[[15.5,0],[11,-2],[11,2]]],'Moving home index')
 for i,p in enumerate(ears):screw('Link screw %d'%i,2.55,65.6,16,p,True)


pin_housing(D)
motor_cradle()
encoder_mount()
front_cover(D)
magnet_boss()
eccentric()
cycloidal_disc(D)
output_carrier(D)
axle_bridge()
output_link(D)

add('component.activate',component='root')
for n,a,b,x in [('Input','Frame','Crank',0),('Orbit','Crank','Disc',D.eccentricity),('Output','Frame','Load',0)]:
 add('joint.as_built',type='revolute',name=n,a=a,b=b,at=dict(occurrence=a,point=[x,0,0],z=[0,0,1]))
for n,k in [('Orbit',-D.lands/D.ratio),('Output',-1/D.ratio)]:add('joint.motion_link',a='Input',b=n,ratio=k)
add('joint.solve')
add('motion.study',name='Joint',steps=200,keys=[dict(joint='Input',points=[[0,-100*D.ratio],[100,0],[200,100*D.ratio]])])
c.extend(list(materials.commands({cmd["params"]["body_name"] for cmd in c if "body_name" in cmd["params"]})))
c.extend(list(assignments(c)))
add('appearance.assign',body='P10 Robot link',faces=[[-3.75,.96,84.36],[0,1.68,84.36],[6,1.68,84.36]],color='#202831',name='Graphite signature')
add('appearance.assign',body='P10 Robot link',faces=[[12,0,84.36]],color='#FFF2D8',name='Link index')
add('appearance.assign',body='P04 Front race',faces=[[26,0,73.36]],color='#F16A25',name='Home index')
style.presentation(add,c)
json.dump(dict(commands=c),open('cad/J65.json','w'),indent=1)
