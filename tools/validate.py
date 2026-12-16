from math import *
import json,csv
from motion import check_pose, D
from cad.materials import DENSITY, PLA, PETG, material
R = D.pitch_radius
ecc = D.eccentricity
arm = D.lands * ecc
expected=D.body_count
from pathlib import Path
if Path("check.py").exists(): raise SystemExit("Validate the assembly in the staging folder")
bodies=json.load(open("reports/measure.json"))["bodies"]
assert len(bodies)==expected and all(b["closed"] for b in bodies)
for family,count in [("Track dowel",D.lands),("625ZZ",6),("P12 ",12),("Follower axle",6)]:
 assert sum(b["name"].startswith(family) for b in bodies)==count
byname={b["name"]:b for b in bodies}
assert len([n for n in byname if n.startswith("M3x20 screw")])==6
def check_z(name,lo,hi):
 bounds=byname[name]["bbox"]
 assert abs(bounds["min"][2]-lo)<1e-5 and abs(bounds["max"][2]-hi)<1e-5,name
for name in byname:
 if name.startswith("Track dowel"):
  check_z(name,40-D.track_length,40)
  assert abs(hypot(*byname[name]["center_of_mass"][:2])-R)<1e-5
check_z("P11 Axle bridge",13.5,36)
check_z("P09 Output",35.2,75)
check_z("P08 Cycloid",19.5,35.5)
check_z("P10 Robot link",75,85)
check_z("P07 Eccentric",-5,33.5)
def midplane(name):
 box=byname[name]["bbox"]
 return (box["min"][2]+box["max"][2])/2
plane=midplane("P08 Cycloid")
def family(prefix):
 return [n for n in byname if n.startswith(prefix)]

# Occurrences share the library body's name. Identify seats by position.
for race in ("6005 crank inner","6005 crank outer"):
 seats=sorted(family(race),key=midplane)
 assert len(seats)==4
 for name,z in zip(seats,(0,21.5,49,62)):
  check_z(name,z,z+D.bearing_width)
 assert abs(midplane(seats[1])-plane)<1e-6
print("Disc, followers and eccentric bearing midplane mm",plane)
print("Crank bearing to eccentric bearing center span mm",plane-midplane("6005 crank inner"))
for name in family("Follower axle"):
 check_z(name,15,40)
rollers=family("625ZZ roller")
for i in range(6):
 t=radians(30+60*i)
 x,y=D.follower_pitch/2*cos(t),D.follower_pitch/2*sin(t)
 def here(n):
  return dist(byname[n]["center_of_mass"][:2],(x,y))<1.e-5
 assert sum(map(here,family("Follower axle")))==1
 roller,=filter(here,rollers)
 rear,front=sorted(filter(here,family("P12 Roller spacer")),key=midplane)
 check_z(rear,20,25)
 check_z(roller,25,30)
 check_z(front,30,35)
 assert abs(midplane(roller)-plane)<1e-6
print(expected,"closed bodies")
r=json.load(open('reports/Motion.json'))
assert len(r)==82
def unit(t):return complex(cos(t),sin(t))
with open('reports/Sweep.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['Bell and eccentric deg','Output deg','Orbit radius mm','Bodies','Overlaps','Skipped','Unchecked'])
 for j,(fr,s) in enumerate(zip(r[::2],r[1::2])):
  angle,radius=check_pose(fr,j)
  assert not s['truncated'] and s['checked']==expected and not any(s[k] for k in ['count','pairs_not_checked','skipped_pairs','budget_exceeded'])
  w.writerow([fr['values'][0]['values'][0]['value'],angle,radius,s['checked'],s['count'],s['skipped_pairs'],s['pairs_not_checked']])
print('41 CAD poses verified')
def profile(t):
 u=unit(t);v=u**D.lands
 normal=R*u-arm*v
 return R*u-ecc*v-D.tool_radius*normal/abs(normal)
# nearest-point search on ideal profile in disc coordinates
N=65000
curve=[profile(2*pi*j/N) for j in range(N)]
# Bound each block by a circle. Only skip points that cannot improve
# the global minimum, retaining the original inclusive 1221-point window.
block=50
assert N%block==0
bounds=[]
for start in range(0,N,block):
 center=curve[start+block//2]
 bounds.append((center,max(abs(center-q) for q in curve[start:start+block])))
best=inf
for j in range(720):
 t=pi*j/360
 for k in range(D.lands):
  z=(R*unit(k*pi/(D.lands/2))-ecc*unit(t))*unit(t/D.ratio)
  i=round(atan2(z.imag,z.real)*N/(2*pi))
  for b in range((i-610)//block,(i+610)//block+1):
   center,radius=bounds[b%len(bounds)]
   if abs(z-center)>best+radius+1e-10:continue
   window=range(max(i-610,b*block),min(i+611,(b+1)*block))
   best=min(best,min(abs(z-curve[m%N]) for m in window))
g=best-D.track_radius
print(f'720 crank positions, {D.lands} lands, sampled minimum profile gap mm',g)
assert abs(g-D.relief)<.001
w=D.window_radius
print('Pin radial margin, bore web, outside web mm',D.follower_clearance,D.follower_pitch/2-w-23.5,R-ecc-D.tool_radius-D.follower_pitch/2-w)
kt=60/(2*pi*360)
with open('reports/Torque.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['Assumed efficiency','Output Nm','Output rpm while moving','Motor RPM','Motor torque Nm','Current proxy A','Motor shaft W','Cycloid losses W','Copper W if peak current equals proxy and Rll=0.2 ohm'])
 for n in range(40,86,5):
  eta=n/100;T=5/(D.ratio*eta);P=5*pi/6
  w.writerow([round(v,4) for v in [eta,5,5,5*D.ratio,T,T/kt,P/eta,P/eta-P,.75*.2*(T/kt)**2]])
F=5000/(D.follower_pitch/2)
# Ideal point supports at mid-depth of the two 4 mm plate seats.
# Ignore the 0.8 mm raised bearing lands as structural supports.
E=193000
L=D.disc_width+5
I=pi*5**4/64
print("One stack N / support spacing mm / centered peak MPa / center deflection mm",F,L,F*L/4*2.5/I,F*L**3/(48*E*I))
print("Single roller nominal line load N/mm if one axle takes full torque", F/D.roller_width)
print("Ideal projected pressure MPa at each 4 mm seat, centered load",F/2/(5*4))
with open("reports/Axles.csv","w",newline="") as f:
 w=csv.writer(f)
 w.writerow(["Roller z mm","Old cantilever arm mm","Cantilever MPa","Supported MPa","Supported deflection at load mm","Rear reaction N","Front reaction N"])
 z=D.midplane
 a=z-17;b=L-a
 old_arm=40-(z-5.5)
 w.writerow([round(x,5) for x in (z,old_arm,F*old_arm*2.5/I,F*a*b/L*2.5/I,F*a*a*b*b/(3*E*I*L),F*b/L,F*a/L)])
t=acos(arm/R)/D.ratio;h=1.e-6
v=(profile(t+h)-profile(t-h))/(2*h);a=(profile(t+h)+profile(t-h)-2*profile(t))/h**2
k=(v.conjugate()*a).imag/abs(v)**3
load=(5000+5000/(D.ratio*.65))/arm
print('Land force N at favorable arm, inverse local disc radius 1/mm',load,k)
# Hypothetical contact materials only. No fatigue, edge load or creep model.
modulus=1/((1-.38**2)/1600+(1-.30**2)/193000)
for b in [(D.disc_width-1)/factor for factor in (1,2,4)]:
 print('Width mm, Hertz stress proxy MPa',b,sqrt(load*modulus*(1/D.track_radius+k)/(pi*b)))
print('Eccentric force proxy N at 65% efficiency',5000/D.ratio/.65/ecc)
print('Rotor inertia force solid disc only N',byname["P08 Cycloid"]["volume_mm3"]*DENSITY[material("P08 Cycloid")]*1e-6*(ecc/1000)*(5*D.ratio*2*pi/60)**2)
print('Four output M3 equal tangential force N',5000/8.5/4)
# at reversal the sign of duty is independent of ratio magnitude
# Bulk mass is a CAD reference. Actual walls, infill and internal voids are absent.
with open("reports/Materials.csv","w",newline="") as f:
 w=csv.writer(f)
 w.writerow(["Body","Physical material","Bulk density g/cm3","Solid CAD mass g"])
 totals={PLA:0.,PETG:0.}
 for name in sorted(byname):
  mat=material(name)
  mass=byname[name]["volume_mm3"]*DENSITY[mat]/1000
  assert byname[name]["material"]==mat, name
  assert byname[name]["density_g_cm3"]==DENSITY[mat], name
  assert abs(byname[name]["mass_g"]-mass)<1e-6, name
  w.writerow([name,mat,DENSITY[mat],round(mass,5)])
  if mat in totals:totals[mat]+=mass
for mat,mass in totals.items():
 print(mat,"solid CAD reference g",round(mass,2))
