from math import *
import json,csv,argparse
parser=argparse.ArgumentParser()
parser.add_argument("--variant",choices=["stock","rollers","hybrid","supported","centered","graphite"],default="graphite")
variant=parser.parse_args().variant
from motion import BODY_COUNTS, check_pose
expected=BODY_COUNTS[variant]
if variant!="stock":
 from pathlib import Path
 if Path("check.py").exists(): raise SystemExit("Validate variants in the staging folder")
 bodies=json.load(open("reports/measure.json"))["bodies"]
 assert len(bodies)==expected and all(b["closed"] for b in bodies)
 for family,count in [("Track dowel",66 if variant in ("hybrid","supported","centered","graphite") else 0),("625ZZ",30),("Follower axle",6)]:
  assert sum(b["name"].startswith(family) for b in bodies)==count
 if variant in ("supported","centered","graphite"):
  byname={b["name"]:b for b in bodies}
  assert len([n for n in byname if n.startswith("Bridge screw ")])==6
  def check_z(name,lo,hi):
   bounds=byname[name]["bbox"]
   assert abs(bounds["min"][2]-lo)<1e-5 and abs(bounds["max"][2]-hi)<1e-5,name
  check_z("P11 Axle bridge",13.5,46)
  check_z("P09 Output",45.2,85)
  check_z("P08 Cycloid",19.5,45.5)
  check_z("P10 Robot link",85,95)
  if variant in ("centered","graphite"):
   check_z("P07 Eccentric",-5,38.5)
   def midplane(name):
    box=byname[name]["bbox"]
    return (box["min"][2]+box["max"][2])/2
   plane=midplane("P08 Cycloid")
   for name in ("6005 inner","6005 outer"):
    check_z(name,26.5,38.5)
    assert abs(midplane(name)-plane)<1e-6
   assert abs((midplane("625ZZ roller 1-1")+midplane("625ZZ roller 1-5"))/2-plane)<1e-6
   print("Disc, followers and eccentric bearing midplane mm",plane)
   print("Crank bearing to eccentric bearing center span mm",plane-midplane("6005 crank inner"))
  for i in range(1,7):
   check_z(f"Follower axle {i}",15,50)
   for j in range(5):check_z(f"625ZZ roller {i}-{j+1}",20+j*5,25+j*5)
 print(variant,expected,"closed bodies")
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
 u=unit(t);v=u**66
 return 58.5*u-.6*v-1.68*(58.5*u-39.6*v)/abs(58.5*u-39.6*v)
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
 for k in range(66):
  z=(58.5*unit(k*pi/33)-.6*unit(t))*unit(t/65)
  i=round(atan2(z.imag,z.real)*N/(2*pi))
  for b in range((i-610)//block,(i+610)//block+1):
   center,radius=bounds[b%len(bounds)]
   if abs(z-center)>best+radius+1e-10:continue
   window=range(max(i-610,b*block),min(i+611,(b+1)*block))
   best=min(best,min(abs(z-curve[m%N]) for m in window))
g=best-1.5
print('720 crank positions, 66 lands, sampled minimum profile gap mm',g)
assert .179<g<.181
print('Pin radial margin, bore web, outside web mm',8.8-8-.6,38-8.8-23.5,58.5-.6-1.68-38-8.8)
kt=60/(2*pi*360)
with open('reports/Torque.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['Assumed efficiency','Output Nm','Output rpm while moving','Motor RPM','Motor torque Nm','Current proxy A','Motor shaft W','Cycloid losses W','Copper W if peak current equals proxy and Rll=0.2 ohm'])
 for n in range(40,86,5):
  eta=n/100;T=5/(65*eta);P=5*pi/6
  w.writerow([round(v,4) for v in [eta,5,5,325,T,T/kt,P/eta,P/eta-P,.75*.2*(T/kt)**2]])
F=5000/38
if variant in ("supported","centered","graphite"):
 # Ideal point supports at mid-depth of the two 4 mm plate seats.
 # Ignore the 0.8 mm raised bearing lands as structural supports.
 E=193000
 L=31
 I=pi*5**4/64
 print("One stack N / support spacing mm / centered peak MPa / center deflection mm",F,L,F*L/4*2.5/I,F*L**3/(48*E*I))
 print("Ideal projected pressure MPa at each 4 mm seat, centered load",F/2/(5*4))
 with open("reports/Axles.csv","w",newline="") as f:
  w=csv.writer(f)
  w.writerow(["Roller z mm","Old cantilever arm mm","Cantilever MPa","Supported MPa","Supported deflection at load mm","Rear reaction N","Front reaction N"])
  for z in (22.5,27.5,32.5,37.5,42.5):
   a=z-17;b=L-a
   old_arm=40-(z-5.5)
   w.writerow([round(x,5) for x in (z,old_arm,F*old_arm*2.5/I,F*a*b/L*2.5/I,F*a*a*b*b/(3*E*I*L),F*b/L,F*a/L)])
elif variant!="stock":
 print("One axle at 5 Nm, load N / bending MPa at 13 mm and 23 mm", F,32*F*13/(pi*5**3),32*F*23/(pi*5**3))
 print("Axle end deflection mm under far bearing load at 23 mm, E=193 GPa",F*23**3/(3*193000*pi*5**4/64))
 print("Nominal axle seat average MPa ignoring moment",F/(5*9))
else: print('One tangential pin N / bending MPa at 13 mm / tip load bending MPa',F,32*F*13/(pi*16**3),32*F*26/(pi*16**3))
t=acos(39.6/58.5)/65;h=1.e-6
v=(profile(t+h)-profile(t-h))/(2*h);a=(profile(t+h)+profile(t-h)-2*profile(t))/h**2
k=(v.conjugate()*a).imag/abs(v)**3
load=(5000+5000/(65*.65))/39.6
print('Land force N at favorable arm, inverse local disc radius 1/mm',load,k)
# Hypothetical contact materials only. No fatigue, edge load or creep model.
modulus=1/((1-.38**2)/1600+(1-.30**2)/193000) if variant in ("hybrid","supported","centered","graphite") else 1600/(2*(1-.38**2))
for b in [25,12.5,6.25]:
 print('Width mm, Hertz stress proxy MPa',b,sqrt(load*modulus*(1/1.5+k)/(pi*b)))
print('Eccentric force proxy N at 65% efficiency',5000/65/.65/.6)
print('Rotor inertia force solid PETG only N',0.203*.0006*(325*2*pi/60)**2)
if variant=='stock': print('Assumed mu=0.10 friction power proxies W: track and one pin',.1*load*(.0006+.0585/65)*325*2*pi/60,.1*F*.0006*330*2*pi/60)
print('Four output M3 equal tangential force N',5000/8.5/4)
# at reversal the sign of duty is independent of ratio magnitude
print('CAD PETG mass kg at 1.27 g/cc',sum(float(i['CAD mm3']) for i in csv.DictReader(open('reports/Print-check.csv')))*1.27e-6)
