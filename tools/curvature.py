import cadquery as cq, numpy as np
from OCP.gp import gp_Pnt,gp_Vec
from math import pi
R=58.5;k=39.6/R
c=(3*(1+66*k*k)-67*(1+k*k))/(67*k)
rho=R*(1+k*k-2*k*c)**1.5/(1+66*k*k-67*k*c)
print('Analytical tightest shoulder, 65:1 mm',rho-1.68,flush=True)
s=next(x for x in cq.importers.importStep('cad/J65.step').val().Solids() if abs(x.BoundingBox().zlen-26)<.01 and x.BoundingBox().xlen>105)
edges=[e for e in s.Edges() if e.BoundingBox().zmin>39.49 and e.geomType()=='BSPLINE']
print(len(edges),flush=True)
samples=[];ends=[]
for e in edges:
 a=e._geomAdaptor()
 p=gp_Pnt();v=gp_Vec();w=gp_Vec()
 for j,u in enumerate(np.linspace(a.FirstParameter(),a.LastParameter(),16001)):
  a.D2(u,p,v,w)
  rad=v.Magnitude()**3/max(v.Crossed(w).Magnitude(),1e-25)
  samples.append([p.X()-.6,p.Y(),rad])
  if j in (0,16000):ends.append((np.array(p.Coord()),np.array(v.Normalized().Coord())))
print('STEP min radius',min(i[2] for i in samples),flush=True)
d=[]
for i,(p,v) in enumerate(ends):
 gap,j=min((np.linalg.norm(p-q),j) for j,(q,_) in enumerate(ends) if j!=i)
 d.append([gap,np.degrees(np.arccos(min(1,abs(v@ends[j][1]))))])
print('Max seam gap mm and tangent mismatch deg',np.max(d,axis=0))
np.save('steppts.npy',samples)
from scipy.spatial import cKDTree
t=np.arange(720)[:,None]*pi/360
z=((58.5*np.exp(1j*np.arange(66)*pi/33)-.6*np.exp(1j*t))*np.exp(1j*t/65)).ravel()
dist=cKDTree(np.array(samples)[:,:2]).query(np.c_[z.real,z.imag])[0]-1.5
print('STEP sampled gap to nominal lands mm',min(dist))
assert min(dist)>.175 and min(i[2] for i in samples)>1.5 and max(i[1] for i in d)<.15
