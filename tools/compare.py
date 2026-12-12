import matplotlib.pyplot as p,numpy as np
f,axes=p.subplots(1,2,figsize=(11,3.2))
for ax,(n,e,r,g,R,c) in zip(axes,[(119,.24,.94,.11,55.5,'#A4502B'),(65,.60,1.5,.18,58.5,'#007C76')]):
 t=np.linspace(-.16,.16,5000);u=np.exp(1j*t);v=u**(n+1);a=R*u-e*(n+1)*v
 z=R*u-e*v-(r+g)*a/abs(a)+e
 x=z.imag;y=z.real-R
 ax.fill_between(x,y,-5,color=c,alpha=.18);ax.plot(x,y,color=c,lw=2)
 q=np.linspace(-7,7,500)
 ax.fill_between(q,np.sqrt(R**2-q**2)-R,2,color='#344c63')
 for phi in np.arange(-3,4)*2*np.pi/(n+1):
  ax.add_patch(p.Circle((R*np.sin(phi),R*np.cos(phi)-R),r,fc='#344c63'))
 ax.set(xlim=(-7,7),ylim=(-3.5,1.3),aspect='equal');ax.axis('off')
 ax.text(-6.5,-2.94,'1 mm',fontsize=9,color='#20394b');ax.plot([-6.5,-5.5],[-3.2]*2,color='#20394b',lw=2)
 ax.text(6.5,-3.1,f'{g:.2f} mm gap',fontsize=10,ha='right',color='#20394b')
 ax.set_title(f'J{n}    /    {2*e:.2f} mm rise    /    {2*np.pi*R/(n+1):.2f} mm pitch',weight='bold',color=c)
f.tight_layout();f.savefig('docs/profiles.png',dpi=150,bbox_inches='tight',pad_inches=.1)
