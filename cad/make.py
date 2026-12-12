import json,math
from palette import assignments
from math import pi,sin,cos
c=[]
def add(command,**params):c.append(dict(command=command,params=params))
csv="""name,expression,unit,comment
ringCount,66,,Integral lobes - pattern topology fixed
lobes,ringCount - 1,,Disc lobes
pitchRad,58.5 mm,mm,Track center radius
ecc,0.6 mm,mm,Fixed mate offset and crank step must match
trackRad,1.5 mm,mm,Integral circular land
relief,0.18 mm,mm,Normal running allowance
toolRad,trackRad + relief,mm,Envelope
factorK,ringCount * ecc / pitchRad,,Curtate coefficient
outPitch,76 mm,mm,Follower pitch
pinDia,16 mm,mm,Integral PETG posts
pinGap,0.20 mm,mm,Radial clearance
windowDia,pinDia + 2 * (ecc + pinGap),mm,Follower bore
discThick,26 mm,mm,Fixed stack
caseDia,132 mm,mm,Track wall OD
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
def bearing(n,d,b,z,h,p=(0,0)):
 ring(n,d,b,z,h,p)
base=[(8,0),(-8,0),(0,9.5),(0,-9.5)]
bell=pts(12,4,45)
stud=pts(69,3,90)
front=pts(125,6,30)
anchor=pts(106,6)
rp=pts('pitchRad * 2',66)
op=pts('outPitch',6,30)
ears=pts(17,4,45)
tip=[(50,-6),(50,6)]
back=[(-19,0),(19,0)]
group('Frame')
n='P01 Track'
cyl(n,'caseDia',0,52)
cut(n,40,-1,56)
cut(n,47,-1,13)
cut(n,117,13,41)
for p in rp:join(n,'2 * trackRad',13,39,p)
cut(n,118,50,3)
holes(n,2.55,40,13,front)
holes(n,2.55,-1,12,stud)
holes(n,2.55,-1,11,anchor)
holes(n,18,-1,15,pts(81,6,0))
n='P02 Motor cradle'
cyl(n,80,-30.3,4)
cut(n,10,-31,6)
holes(n,3.35,-31,6,base)
holes(n,11,-31,6,pts(56,6))
for p in stud:join(n,10,-26.3,26.3,p)
holes(n,3.4,-31,32,stud)
holes(n,2.55,-31,6,back)
for i,p in enumerate(stud):screw('Cradle screw %d'%i,2.55,-30.3,40,p)
cyl('5010 stator',24,-26.3,4)
holes('5010 stator',3,-27,4,base)
for i,p in enumerate(base):screw('Motor base screw %d'%i,3,-30.3,6,p)
n='P03 Rear sensor'
box(n,-24,-13,-42.6,48,26,4)
for p in back:join(n,9,-38.6,8.3,p)
holes(n,3.4,-43,14,back)
for i,p in enumerate(back):screw('Rear sensor screw %d'%i,2.55,-42.6,16,p)
box('Motor PCB',-11.5,-11.5,-38.6,23,23,1.6)
box('Motor AS5600',-2.5,-3,-37,5,6,1.5)
n='P04 Front race'
cyl(n,'caseDia',52,5)
join(n,117.6,50.2,1.8)
cut(n,98,49,4)
join(n,60,57,21)
cut(n,47,52,28)
holes(n,24,51,8,pts(86,6,30))
box(n,44,-11,57,12,22,21,'join')
holes(n,3.4,51,9,front)
holes(n,2.55,69,11,tip)
for i,p in enumerate(front):screw('Shell screw %d'%i,2.55,41,16,p,True)
n='P05 Sensor arm'
box(n,-12,-12,93.6,24,24,4)
box(n,12,-5,93.6,35,10,4,'join')
box(n,44,-11,78,12,22,19.6,'join')
holes(n,3.4,77,22,tip)
for i,p in enumerate(tip):screw('Arm screw %d'%i,2.55,72.6,25,p,True)
box('Load PCB',-11.5,-11.5,92,23,23,1.6)
box('Load AS5600',-2.5,-3,90.5,5,6,1.5)
bearing('6005 crank outer',47,35.1,0,12)
for i,z in enumerate([53,66]):bearing('6005 out outer %d'%i,47,35.1,z,12)
group('Crank')
cyl('5010 bell',50,-22.3,17.3)
holes('5010 bell',3,-9,5,bell)
cyl('Rotor shaft',4,-5,4.7)
cyl('Rear shaft end',5,-27.8,1.5)
n='P06 Magnet boss'
cyl(n,8.6,-31.5,4.8)
cut(n,5.1,-27.9,2)
cyl('Motor magnet',6,-34,2.5)
n='P07 Eccentric'
cyl(n,25,-5,18)
join(n,25,13,20,('ecc',0))
cut(n,4.15,-6,6.3)
holes(n,3.3,-6,41,bell)
holes(n,5.9,1,34,bell)
for i,p in enumerate(bell):screw('Bell screw %d'%i,3,-7,8,p,True)
bearing('6005 crank inner',35,25,0,12)
bearing('6005 inner',35,25,21,12,('ecc',0))
group('Disc')
start(13.5)
k=39.6/58.5
shift=math.acos((1+66*k*k)/(67*k))/(2*pi)
seams=[shift+i for i in list(range(0,65,3))+[65]]
for l,h in zip(seams,seams[1:]):add("sketch.equation_curve",x="ecc + "+eq("cos"),y=eq("sin"),start=2*pi*l/65,end=2*pi*h/65,tolerance=.00032)
circle(40,('ecc',0))
for u,v in op:circle('windowDia',('ecc + '+u,v))
for u,v in pts(76,6,0):circle(14,(f'ecc + {u}',v))
end('P08 Cycloid','discThick')
cut('P08 Cycloid',47,12,21,('ecc',0))
bearing('6005 outer',47,35.1,21,12,('ecc',0))
group('Load')
n='P09 Output'
cyl(n,94,40,12)
join(n,31,52,1)
join(n,25,53,26)
for p in op:join(n,'pinDia',14,26,p)
holes(n,2.55,67,13,ears)
holes(n,16,39,14,pts(62,6,0))

for i,z in enumerate([53,66]):bearing('6005 out inner %d'%i,35,25,z,12)
n='P10 Robot link'
box(n,-100,-11,79,100,22,10)
join(n,34,79,10)
join(n,22,79,10,(-100,0))
holes(n,3.35,78,12,ears)
holes(n,6.1,85.6,5,ears)
cut(n,6.15,86.4,4)
cut(n,8.2,78,12,(-100,0))
holes(n,10,78,12,[(-34,0),(-50,0),(-66,0),(-82,0)])
for i,p in enumerate(ears):screw('Link screw %d'%i,2.55,69.6,16,p,True)
cyl('Load magnet',6,86.5,2.5)
add('component.activate',component='root')
for n,a,b,x in [('Input','Frame','Crank',0),('Orbit','Crank','Disc',.60),('Output','Frame','Load',0)]:
 add('joint.as_built',type='revolute',name=n,a=a,b=b,at=dict(occurrence=a,point=[x,0,0],z=[0,0,1]))
for n,k in [('Orbit',-66/65),('Output',-1/65)]:add('joint.motion_link',a='Input',b=n,ratio=k)
add('joint.solve')
add('motion.study',name='Joint',steps=200,keys=[dict(joint='Input',points=[[0,-6500],[100,0],[200,6500]])])
c.extend(list(assignments(c)))
json.dump(dict(commands=c),open('cad/J65.json','w'),indent=1)
