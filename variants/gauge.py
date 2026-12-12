"""Two rows of clearance samples. Center column matches the hybrid CAD."""
import cadquery as cq
import vtk
g = cq.Workplane("XY").box(33,20,9.1, centered=(True,True,False))
for x,delta in [(-10,-.10),(0,0),(10,.10)]:
    for y,nom in [(4.5,3.12),(-4.5,5.10)]:
        tool = cq.Workplane("XY").workplane(offset=-1).center(x,y).circle((nom+delta)/2).extrude(12)
        g=g.cut(tool)
# A clipped corner marks the smallest hole beside the 3 mm row.
g=g.cut(cq.Workplane("XY").workplane(offset=-1).polyline([(-17,6),(-17,11),(-12,11)]).close().extrude(12))
assert g.val().isValid()
out="Print/trials/Pin-fit.stl"
g.val().exportStl(out,tolerance=.005,angularTolerance=.05,relative=False)
r=vtk.vtkSTLReader();r.SetFileName(out);r.Update()
e=vtk.vtkFeatureEdges();e.SetInputData(r.GetOutput());e.FeatureEdgesOff();e.ManifoldEdgesOff();e.Update()
print('Gauge boundary/nonmanifold edges',e.GetOutput().GetNumberOfCells())
assert e.GetOutput().GetNumberOfCells()==0
