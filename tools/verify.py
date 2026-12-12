import vtk,glob,os,csv,json
m=json.load(open('reports/measure.json'))['bodies']
with open('reports/Print-check.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['Part','Qty','Width mm','Depth mm','Height mm','Open or nonmanifold edges','STL mm3','CAD mm3','Difference percent'])
 for name in sorted(glob.glob('Print/*.stl')):
  key=name[6:9];parts=[b for b in m if b['name'].startswith(key)]
  r=vtk.vtkSTLReader();r.SetFileName(name);r.Update();poly=r.GetOutput();b=poly.GetBounds()
  feat=vtk.vtkFeatureEdges();feat.SetInputData(poly);feat.FeatureEdgesOff();feat.ManifoldEdgesOff();feat.Update()
  v=vtk.vtkMassProperties();v.SetInputData(poly);v.Update();vol=v.GetVolume();ideal=parts[0]['volume_mm3']
  w.writerow([key,len(parts),*[round(b[i+1]-b[i],2) for i in (0,2,4)],feat.GetOutput().GetNumberOfCells(),round(vol,2),round(ideal,2),round((vol/ideal-1)*100,3)])
