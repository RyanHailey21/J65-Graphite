from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cad.drive import ACTIVE as D
import mmap
import numpy as np,re,csv,glob
from scipy.signal import find_peaks
w=csv.writer(open('reports/Slice-estimates.csv','w',newline=''));w.writerow(['part','g','time','features L8 (full P01 Z27.5)','median rise mm','radial peaks','radial troughs','largest groove pitch error deg'])
def selected(path,layer=8,*,height=None):
 # Only read the inspected perimeter layer and the slicer summary.
 with open(path,'rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as m:
  start=-1
  index=0
  while height is not None or index<layer:
   index+=1
   start=m.find(b';LAYER_CHANGE',start+1)
   if start<0:raise ValueError(path)
   if height is not None:
    # Support-only layers change the layer count. Sample a model perimeter at disc midplane.
    z=re.search(rb';Z:([0-9.]+)',m[start:start+100])
    if not z or float(z[1])<height:continue
    if float(z[1])>height+1:raise ValueError(f"No model perimeter at {height} mm in {path}")
    if m.find(b';TYPE:External perimeter',start,m.find(b';LAYER_CHANGE',start+1))>=0:break
  end=m.find(b';LAYER_CHANGE',start+1)
  return (m[start:end]+b'\n'+m[m.rfind(b'; filament used [mm]'):]).decode('utf8',errors='replace').splitlines()
for fn in sorted(glob.glob('slice/*.gcode')):
 loops=[];active=False;x=y=0;tm='';n=h=g=mx=mn=err=''
 for l in selected(fn,height=D.disc_base+D.disc_width/2 if Path(fn).name=="P01.gcode" else None):
  if l.startswith('; filament used [g] ='):g=float(l.split('=')[1])
  if l.startswith('; estimated printing time'):tm=l.split('=')[1].strip()
  if l.startswith(';LAYER_CHANGE'):active=False
  if l.startswith(';TYPE:'):active=l.startswith(';TYPE:External perimeter');new=True
  if l.startswith('G1 X') and ' Y' in l:
   a,b=map(float,re.findall(r'[XY]([-0-9.]+)',l))
   if active and ' E' in l:
    if new:loops.append([(x,y)]);new=False
    loops[-1].append((a,b))
   else:new=True
   x,y=a,b
 for v in loops:
  x,y=np.array(v).T
  if 'P01' not in fn and 'P08' not in fn:continue
  if not 103<np.ptp(x)<115:continue
  r=np.hypot(x-100,y-100)
  i=find_peaks(np.tile(r,3),prominence=.5)[0];j=find_peaks(-np.tile(r,3),prominence=.5)[0]
  k=j[(j>=len(r))&(j<2*len(r))]-len(r);n=len(k); print('spacing',np.percentile(abs(np.diff(np.unwrap(np.arctan2(y[k]-100,x[k]-100))))*57.296,[0,50,100]));h=round(np.median(r[i%len(r)])-np.median(r[j%len(r)]),3)
  peaks=i[(i>=len(r))&(i<2*len(r))]-len(r)
  mx,mn=len(peaks),len(k)
  if 'P01' in fn:
   # Grooves are radial maxima. Low points on the intervening arc can split.
   n=mx
   angles=np.sort(np.degrees(np.arctan2(y[peaks]-100,x[peaks]-100)))
   err=round(float(max(abs(np.diff(np.r_[angles,angles[0]+360])-360/D.lands))),3)
   assert n==D.lands and err<.5
  if 'P08' in fn:assert mx==mn==D.ratio and abs(h-2*D.eccentricity)<.02
  print(fn,len(x),x.min(),x.max(),r.min(),r.max(),n,h)
 assert g and tm,fn
 w.writerow([Path(fn).stem,g,tm,n,h,mx,mn,err])
