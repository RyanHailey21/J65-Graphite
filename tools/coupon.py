import vtk
for part,z in [('P01',19),('P08',10)]:
 r=vtk.vtkSTLReader();r.SetFileName('Print/'+part+'.stl');r.Update()
 planes=vtk.vtkPlaneCollection()
 for s,h in [(1,z),(-1,z+2.4)]:
  p=vtk.vtkPlane();p.SetNormal(0,0,s);p.SetOrigin(0,0,h);planes.AddItem(p)
 c=vtk.vtkClipClosedSurface();c.SetClippingPlanes(planes);c.SetInputData(r.GetOutput());c.GenerateFacesOn();c.Update()
 tr=vtk.vtkTransform();tr.Translate(0,0,-z)
 tf=vtk.vtkTransformPolyDataFilter();tf.SetInputData(c.GetOutput());tf.SetTransform(tr);tf.Update()
 w=vtk.vtkSTLWriter();w.SetInputData(tf.GetOutput());w.SetFileTypeToBinary();w.SetFileName('Print/trials/Trial-'+part+'.stl');w.Write()
 r.SetFileName('Print/trials/Trial-'+part+'.stl');r.Update()
 e=vtk.vtkFeatureEdges();e.SetInputData(r.GetOutput());e.FeatureEdgesOff();e.ManifoldEdgesOff();e.Update()
 print(part,r.GetOutput().GetBounds(),e.GetOutput().GetNumberOfCells())
 assert e.GetOutput().GetNumberOfCells()==0
