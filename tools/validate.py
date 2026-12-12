from math import *
import json,csv
r=json.load(open('reports/Motion.json'))
assert len(r)==82
def unit(t):return complex(cos(t),sin(t))
with open('reports/Sweep.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['Bell and eccentric deg','Output deg','Orbit radius mm','Bodies','Overlaps','Skipped','Unchecked'])
 for j,(fr,s) in enumerate(zip(r[::2],r[1::2])):
  p={i['occurrence'].split(':')[0]:i['pose'] for i in fr['positions']}
  def rot(k):return complex(*p[k]['x'][:2])
  a=radians((j-20)*325)
  assert not fr['conflicts'] and not s['truncated'] and s['checked']==53 and not any(s[k] for k in ['count','pairs_not_checked','skipped_pairs','budget_exceeded'])
  assert abs(rot('Crank')-unit(a))<1e-6 and abs(rot('Load')-unit(-a/65))<1e-6 and abs(rot('Disc')-rot('Load'))<1e-6
  z=complex(*p['Disc']['origin'][:2])+.6*rot('Disc')
  assert abs(z-.6*rot('Crank'))<1e-7
  w.writerow([fr['values'][0]['values'][0]['value'],round(degrees(atan2(rot('Load').imag,rot('Load').real)),6),round(abs(z),6),s['checked'],s['count'],s['skipped_pairs'],s['pairs_not_checked']])
print('41 CAD poses verified')
def profile(t):
 u=unit(t);v=u**66
 return 58.5*u-.6*v-1.68*(58.5*u-39.6*v)/abs(58.5*u-39.6*v)
# nearest-point search on ideal profile in disc coordinates
N=65000
curve=[profile(2*pi*j/N) for j in range(N)]
g=1e5
for j in range(720):
 t=pi*j/360
 for k in range(66):
  z=(58.5*unit(k*pi/33)-.6*unit(t))*unit(t/65)
  i=round(atan2(z.imag,z.real)*N/(2*pi))
  g=min(g,min(abs(z-curve[m%N]) for m in range(i-610,i+611))-1.5)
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
print('One tangential pin N / bending MPa at 13 mm / tip load bending MPa',F,32*F*13/(pi*16**3),32*F*26/(pi*16**3))
t=acos(39.6/58.5)/65;h=1.e-6
v=(profile(t+h)-profile(t-h))/(2*h);a=(profile(t+h)+profile(t-h)-2*profile(t))/h**2
k=(v.conjugate()*a).imag/abs(v)**3
load=(5000+5000/(65*.65))/39.6
print('Land force N at favorable arm, inverse local disc radius 1/mm',load,k)
for b in [25,12.5,6.25]:
 print('Width mm, Hertz stress proxy MPa',b,sqrt(load*1600/(2*(1-.38**2))*(1/1.5+k)/(pi*b)))
print('Eccentric force proxy N at 65% efficiency',5000/65/.65/.6)
print('Rotor inertia force solid PETG only N',0.203*.0006*(325*2*pi/60)**2)
print('Assumed mu=0.10 friction power proxies W: track and one pin',.1*load*(.0006+.0585/65)*325*2*pi/60,.1*F*.0006*330*2*pi/60)
print('Four output M3 equal tangential force N',5000/8.5/4)
# at reversal the sign of duty is independent of ratio magnitude
print('CAD PETG mass kg at 1.27 g/cc',sum(float(i['CAD mm3']) for i in csv.DictReader(open('reports/Print-check.csv')))*1.27e-6)
