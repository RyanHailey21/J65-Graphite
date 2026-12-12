from pathlib import Path
import numpy as np,re,csv,glob
from scipy.signal import find_peaks
w=csv.writer(open('reports/Slice-estimates.csv','w',newline=''));w.writerow(['part','g','time','features L8 (full P01 L125)','median rise mm'])
for fn in sorted(glob.glob('slice/*.gcode')):
 layer=0;loops=[];active=False;x=y=0;tm='';n=h=''
 for l in open(fn):
  if l.startswith('; filament used [g] ='):g=float(l.split('=')[1])
  if l.startswith('; estimated printing time'):tm=l.split('=')[1].strip()
  if l.startswith(';LAYER_CHANGE'):layer+=1
  if layer!=(125 if Path(fn).name=='P01.gcode' else 8):continue
  if l.startswith(';TYPE:'):active=l.startswith(';TYPE:External perimeter');new=True
  if l.startswith('G1 X'):
   a,b=map(float,re.findall(r'[XY]([-0-9.]+)',l))
   if active and ' E' in l:
    if new:loops.append([(x,y)]);new=False
    loops[-1].append((a,b))
   else:new=True
   x,y=a,b
 for v in loops:
  x,y=np.array(v).T
  if 'P01' not in fn and 'P08' not in fn:continue
  if not 109<np.ptp(x)<122:continue
  r=np.hypot(x-100,y-100)
  i=find_peaks(np.tile(r,3),prominence=.5)[0];j=find_peaks(-np.tile(r,3),prominence=.5)[0]
  k=j[(j>=len(r))&(j<2*len(r))]-len(r);n=len(k); print('spacing',np.percentile(abs(np.diff(np.unwrap(np.arctan2(y[k]-100,x[k]-100))))*57.296,[0,50,100]));h=round(np.median(r[i%len(r)])-np.median(r[j%len(r)]),3)
  print(fn,len(x),x.min(),x.max(),r.min(),r.max(),n,h)
 w.writerow([Path(fn).stem,g,tm,n,h])
