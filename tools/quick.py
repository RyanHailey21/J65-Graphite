"""Quasi-static fixed-center contact sensitivity. No wear, creep, shaft deflection, friction or dynamics."""
import numpy as np,csv
from scipy.spatial import cKDTree
from motion import D
for folder,N,e,rl,g in [('.',D.ratio,D.eccentricity,D.track_radius,D.follower_clearance)]:
 t=np.arange(60)[:,None]*2*np.pi/60
 points=np.load(folder+'/steppts.npy')
 points=points[::12];tree=cKDTree(points[:,:2])
 center=e*np.exp(1j*t)
 lands=(D.pitch_radius*np.exp(2j*np.pi*np.arange(N+1)/(N+1))-center)*np.exp(1j*t/N)
 posts=D.follower_pitch/2*np.exp(1j*np.deg2rad(np.arange(30,390,60)))[None,:]
 offset=center*np.exp(1j*t/N)
 def calc(x,track,direction,errors,k):
  if track:
   z=lands*np.exp(-1j*x*direction)
   d,j=tree.query(np.c_[z.real.ravel(),z.imag.ravel()])
   d=d.reshape(z.shape);j=j.reshape(z.shape)
   vec=z-(points[j,0]+1j*points[j,1])
   lever=direction*(np.conj(z)*vec).imag/d
   compression=rl-d+errors
  else:
   arm=posts*np.exp(1j*x*direction)
   vec=arm-offset-posts
   d=np.abs(vec);lever=direction*(np.conj(arm)*vec).imag/d
   compression=d-e-g+errors
  f=k*np.maximum(0,compression)
  return np.sum(f*lever,axis=1)[:,None],f
 with open(folder+'/reports/Contact.csv','w',newline='') as out:
  w=csv.writer(out);w.writerow(['interface','sign','error_bound_mm','stiffness_N_per_mm','max_angle_deg_at_5Nm','min_contacts','max_single_N','max_residual_Nm'])
  for track in [True,False]:
   for a in [0,.06]:
    errors=np.random.default_rng(143).uniform(-a,a,(1,N+1 if track else 6))
    for k in [1000,4000]:
     for direction in [-1,1]:
      lo=np.zeros_like(t);hi=lo+.03
      for i in range(20):
       mid=(lo+hi)/2
       moment,f=calc(mid,track,direction,errors,k)
       lo=np.where(moment<5000,mid,lo);hi=np.where(moment>=5000,mid,hi)
      res=abs(moment-5000).max()/1000
      w.writerow(['track' if track else 'posts',direction,a,k,round(np.rad2deg(mid.max()),4),int((f>.01).sum(1).min()),round(float(f.max()),2),round(res,5)])
      out.flush()
      assert res<.1
