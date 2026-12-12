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


flutes=flat_groups('P01',5)
assert len(flutes)==48
root=min(np.linalg.norm(group,axis=1).min() for group in flutes)
assert 65.14<=root<=65.16
print('P01 flute count and root radius mm',len(flutes),round(root,3))
print('Nominal radial web to track socket mm',round(root-58.5-1.56,3))
ticks=flat_groups('P04',12.25)
angles=sorted(np.degrees(np.arctan2(-g[:,1].mean(),-g[:,0].mean())) for g in ticks)
assert len(angles)==21 and np.allclose(angles,np.arange(-100,101,10),atol=.02)
print('P04 engraved arc, positions and spacing deg',len(angles),round(np.diff(angles).mean(),2))
letters=flat_groups('P05',.64)
assert len(letters)==3
print('P05 letter count and heights mm',len(letters),[round(float(np.ptp(g[:,1])),2) for g in letters])
