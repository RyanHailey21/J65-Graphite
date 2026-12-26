import cadquery as cq,os
a=cq.importers.importStep('cad/J65.step').val().Solids()
import json,numpy as np
from scipy.optimize import linear_sum_assignment
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
met=json.load(open('reports/measure.json'))['bodies']
# STEP reuses B-rep definitions. Compare placed solids, not text records.
assert len(a)==len(met), (len(a),len(met))
def values(b):return b['center_of_mass']+[b['volume_mm3']**(1/3)]
u=np.array([values(b) for b in met])
def step_values(solid):
    # Adaptive integration resolves the cycloid's curved STEP faces.
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(solid.wrapped, props, 1e-7)
    return [*props.CentreOfMass().Coord(), props.Mass()**(1/3)]


v=np.array([step_values(s) for s in a])
cost=np.linalg.norm(v[:,None,:]-u[None,:,:],axis=-1)
_,index=linear_sum_assignment(cost)
print(cost[_,index].max())
for k,m in enumerate(index):
 if cost[k,m]>.05:print(met[m]["name"],u[m],v[k],flush=True)
if cost[_,index].max() > .05:
    raise ValueError("STEP placement or volume mismatch. Review before exporting meshes.")
n=[met[i]['name'] for i in index]
os.makedirs('Print',exist_ok=True)
seen=set()
for i,(s,name) in enumerate(zip(a,n)):
 b=s.BoundingBox()
 if name.startswith('P') and name[1:3].isdigit() and name[:3] not in seen:
  seen.add(name[:3])
  print(name,round(b.xlen,2),round(b.ylen,2),round(b.zlen,2),round(b.zmin,2),s.isValid(),flush=True)
  if name[:3] in ['P08']:s1=s.rotate((0,0,0),(1,0,0),180)
  else:s1=s
  q=s1.BoundingBox();s1=s1.translate((-(q.xmin+q.xmax)/2,-(q.ymin+q.ymax)/2,-q.zmin))
  s1.exportStl('Print/'+name.split(' ')[0]+'.stl',tolerance=.025,angularTolerance=.07,relative=False)
