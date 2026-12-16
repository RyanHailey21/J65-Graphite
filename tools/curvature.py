import cadquery as cq, numpy as np
from OCP.gp import gp_Pnt,gp_Vec
from math import pi
from motion import D
R=D.pitch_radius;k=D.lands*D.eccentricity/R
c=(3*(1+D.lands*k*k)-(D.lands+1)*(1+k*k))/((D.lands+1)*k)
rho=R*(1+k*k-2*k*c)**1.5/(1+D.lands*k*k-(D.lands+1)*k*c)
print(f'Analytical tightest shoulder, {D.ratio}:1 mm',rho-D.tool_radius,flush=True)
s=next(x for x in cq.importers.importStep('cad/J65.step').val().Solids() if abs(x.BoundingBox().zlen-D.disc_width)<.01 and x.BoundingBox().xlen>105)
edges=[e for e in s.Edges() if e.BoundingBox().zmin>35.49 and e.geomType()=='BSPLINE']
print(len(edges),flush=True)
samples=[];ends=[]
for e in edges:
 a=e._geomAdaptor()
 p=gp_Pnt();v=gp_Vec();w=gp_Vec()
 for j,u in enumerate(np.linspace(a.FirstParameter(),a.LastParameter(),16001)):
  a.D2(u,p,v,w)
  rad=v.Magnitude()**3/max(v.Crossed(w).Magnitude(),1e-25)
  samples.append([p.X()-D.eccentricity,p.Y(),rad])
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
z=((R*np.exp(1j*np.arange(D.lands)*pi/(D.lands/2))-D.eccentricity*np.exp(1j*t))*np.exp(1j*t/D.ratio)).ravel()
dist=cKDTree(np.array(samples)[:,:2]).query(np.c_[z.real,z.imag])[0]-D.track_radius
print('STEP sampled gap to nominal lands mm',min(dist))
assert min(dist)>.175 and min(i[2] for i in samples)>1.5 and max(i[1] for i in d)<.15
