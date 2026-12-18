"""Inspect exterior details in the exported triangles, in print orientation."""
from pathlib import Path
import numpy as np

def mesh(part):
    triangles = np.fromfile(Path('Print',part+'.stl'),dtype='3f4,(3,3)f4,u2',offset=84)['f1']
    return triangles.astype(float)


def flat_groups(part,height):
    tris=mesh(part)
    tris=tris[np.all(abs(tris[:,:,2]-height)<.002,axis=1)]
    edges={}
    for a,b,c in tris[:,:,:2]:
        for x,y in ((a,b),(b,c),(c,a)):
            edges.setdefault(tuple(x),set()).add(tuple(y))
            edges.setdefault(tuple(y),set()).add(tuple(x))
    groups=[]
    while edges:
        todo=[next(iter(edges))]
        points=set()
        while todo:
            x=todo.pop()
            if x in points:continue
            points.add(x)
            todo.extend(edges.pop(x)-points)
        groups.append(np.array(list(points)))
    return groups


assert not flat_groups('P01',5)
assert abs(np.linalg.norm(mesh('P01').reshape(-1,3)[:,:2],axis=1).max()-62)<.025
ticks=flat_groups('P04',15.85)
angles=sorted(np.degrees(np.arctan2(-g[:,1].mean(),-g[:,0].mean())) for g in ticks)
assert len(angles)==21 and np.allclose(angles,np.arange(-100,101,10),atol=.02)
print('P04 engraved arc, positions and spacing deg',len(angles),round(np.diff(angles).mean(),2))
fixed,=flat_groups('P04',36.76)
assert len(fixed)==3 and min(np.linalg.norm(fixed-[24.1,0],axis=1))<.01
assert abs(fixed[:,1].mean())<.01
print('P04 stationary home mark on +X. Depth 0.64 mm.')
