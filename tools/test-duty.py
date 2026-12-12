"""Screen one fixed-arm hold per file. Force is signed tangential component."""
import csv,math,sys
def screen(path):
 with open(path) as f:r=[{k:float(v) for k,v in row.items()} for row in csv.DictReader(f)]
 def check(ok,s):
  if not ok:raise ValueError(s)
 check(len(r)>1,'missing samples')
 t=r[0]['t_s']
 for j,a in enumerate(r):
  check(all(map(math.isfinite,a.values())),'invalid number')
  if j:check(0<a['t_s']-t<=10,'time gap')
  t=a['t_s']
  check(a['arm_m']>0 and a['uncertainty_Nm']>=0 and a['force_N']*r[0]['force_N']>0 and abs(a['force_N'])*a['arm_m']-a['uncertainty_Nm']>=5,'torque')
  check(not a['faults'] and abs(a['angle_deg']-r[0]['angle_deg'])<=1,'fault or drift')
  for k,lim in [('motor_C',65),('seat_C',45),('driver_C',70)]:
   check(a[k]<lim,k)
 check(t-r[0]['t_s']>=3600,'short test')
 for k in ['motor_C','seat_C','driver_C','ambient_C']:
  b=[a[k] for a in r if a['t_s']>=t-900]
  check(max(b)-min(b)<2,'unstable '+k)
 print(path,'passes sampled hold screen only')
if __name__=='__main__':screen(sys.argv[1])
