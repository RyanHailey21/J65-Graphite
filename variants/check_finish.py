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
# P10 is centered for printing, shifting its hub by 47 mm.
letters=flat_groups('P10',9.36)
assert len(letters)==4
pointer=max(letters,key=lambda g:g[:,0].max())
letters=[g for g in letters if g is not pointer]
assert all(abs(np.ptp(g[:,1])-4.32)<.01 for g in letters)
fixed,=flat_groups('P04',33.16)
for triangle,x in [(pointer,62.5),(fixed,24.2)]:
 assert len(triangle)==3 and min(np.linalg.norm(triangle-[x,0],axis=1))<.01
 assert abs(triangle[:,1].mean())<.01
print('P10 signature 3 glyphs, height 4.32 mm')
print('P04 and P10 opposing home marks on +X. Depth 0.64 mm.')
