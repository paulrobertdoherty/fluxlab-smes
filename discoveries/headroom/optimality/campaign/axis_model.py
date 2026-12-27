"""Axisymmetric design study O2. A direct truss is a different mechanical model.
All forces below are integrated around a circular line, in N.
"""
import numpy as np
from scipy.special import ellipk, ellipe
from math import pi, tau, sqrt, sin, hypot
from common import TARGET

MU=4e-7*pi
CT=1570/1312e6
CC=4420/552e6
BC=27.6*(1-(4.2/18)**2)
E0=TARGET*3.6e6


def critical(b,epsilon):
    return 2e9*np.maximum(0.,1-b/BC)/(1+b/5)*np.maximum(0.,1-(epsilon/.0025)**2)


def coefficients(p,core):
    """Evaluate FluxLab's softened exact circular kernels on equal cells."""
    r,z=p.T[:,:,None]
    a=r.T
    d=z-z.T
    s=d*d+core**2
    q=(r+a)**2+s
    t=(r-a)**2+s
    m=4*r*a/q
    K,E=ellipk(m),ellipe(m)
    M=MU*np.sqrt(a*r/m)*((2-m)*K-2*E)
    G=MU/(tau*np.sqrt(q))
    Br=G*d/r*(-K+(a*a+r*r+s)*E/t)
    Bz=G*(K+(a*a-r*r-s)*E/t)
    return M,Br,Bz


def grid(r,z,w,h,nr=2,nz=2):
    # ordering within each coil is bottom to top, then inner to outer
    centers=np.array([(r,v) for v in z])
    offsets=np.array([(w*((b+.5)/nr-.5),h*((a+.5)/nz-.5))
                      for a in range(nz) for b in range(nr)])
    return (centers[:,None,:]+offsets).reshape(-1,2)


def case(n=5,w=.88,h=.7,gap=.15,r=None,grade=1.,middle=1.,st=None):
    if r is None:r=19.9-hypot(w,h)/2
    if st is None:st=512//n
    drives=np.ones(n)
    drives[0]=drives[-1]=grade
    if n>=5:drives[1]=drives[-2]=middle
    return dict(r=r,z=((np.arange(n)-(n-1)/2)*(hypot(w,h)+gap)).tolist(),
                w=w,h=h,drives=drives.tolist(),st=st)


def magnet(c,nr=2,nz=2):
    if 'radii' in c:
        # Graded O1 screen. The driver averages squared source and receiver
        # smoothing radii. This formula is specific to that model.
        p=np.concatenate([grid(r,[z],w,h,nr,nz) for r,z,w,h in zip(
            c['radii'],c['z'],c['widths'],c['heights'],strict=True)])
        core=.2235*np.repeat(np.array(c['widths'])/nr+np.array(c['heights'])/nz,nr*nz)
        core=np.sqrt((core[:,None]**2+core[None,:]**2)/2)
    else:
        r,z,w,h=c['r'],c['z'],c['w'],c['h']
        p=grid(r,z,w,h,nr,nz)
        core=.2235*(w/nr+h/nz)
    M,Br,Bz=coefficients(p,core)
    j=np.repeat(np.array(c['drives']),nr*nz)/(nr*nz)
    j*=sqrt(2*E0/(j@M@j))
    br,bz=Br@j,Bz@j
    f=(tau*p[:,0]*j)[:,None]*np.column_stack((bz,-br))
    return p,j,np.hypot(br,bz),f,M


def bar_area(force,length,replicas,gauge):
    """Aggregate areas for solid rods, including Euler and reference-gauge pricing."""
    tension=np.maximum(0.,force)/1312e6
    comp=np.maximum(-force,0.)
    price=np.maximum(1/552e6,4*length**2*1.5/(pi*pi*107e9*gauge**2))
    compression=np.maximum(comp*price,np.sqrt(4*comp*replicas*1.5*length**2/(pi*107e9)))
    return tension,compression


def network(p,f,replicas,gauge,nr=2):
    """A hoop at each radial cell, axial bars on each column and radial links.
    Positive hoop load in N is total inward radial reaction over the whole ring.
    Positive axial and radial member forces denote tension.
    """
    m=len(p)//nr
    pos=p.reshape(m,nr,2)
    F=f.reshape(m,nr,2)
    # F_z on bottom equals -N_z for the first interval.
    N=-np.cumsum(F[:,:,1],axis=0)[:-1]
    # At a layer with outward total, allocate positive radial thrust to
    # hoops, working inward from the outside. Clip hoop weights to tension.
    H=np.zeros((m,nr))
    D=np.zeros((m,nr-1))
    carry=np.zeros(m)
    for a in reversed(range(1,nr)):
        w=F[:,a,0]+carry
        D[:,a-1]=np.minimum(w,0.)
        carry=D[:,a-1]
        H[:,a]=np.maximum(w,0.)
    H[:,0]=F[:,0,0]+carry
    # If the inner cell needs net compression, allow transfer in tension
    # from the outer cell. Only used for a 2-column finite design.
    if nr==2:
        shift=np.maximum(-H[:,0],0)
        D[:,0]+=shift
        H[:,0]+=shift
        H[:,1]-=shift
    if H.min() < -1.e-5:
        return None
    H=np.maximum(0.,H)
    actual=np.zeros_like(F)
    actual[:,:,0]=H
    actual[:,:-1,0]-=D
    actual[:,1:,0]+=D
    actual[:-1,:,1]-=N
    actual[1:,:,1]+=N
    err=np.max(np.abs(actual-F))/np.abs(F).max()
    assert err<1e-6, err
    lz=np.diff(pos[:,:,1],axis=0)
    lr=np.diff(pos[:,:,0],axis=1)
    Tz,Cz=bar_area(N,lz,replicas,gauge)
    Tr,Cr=bar_area(D,lr,replicas,gauge)
    hoop=CT*np.sum(pos[:,:,0]*H)
    ties=hoop+1570*((Tz*lz).sum()+(Tr*lr).sum())
    struts=4420*((Cz*lz).sum()+(Cr*lr).sum())
    trace=np.sum(pos[:,:,0]*H)+(N*lz).sum()+(D*lr).sum()
    assert abs(trace-np.sum(p*f)) < E0*1e-6
    return dict(ties=ties,struts=struts,hoop=hoop,axial_kg=4420*(Cz*lz).sum(),
                transverse_kg=4420*(Cr*lr).sum(),err=err,trace=trace,H=H,N=N,D=D,
                Cz=Cz,Cr=Cr,Tz=Tz,Tr=Tr)


def screens(c,rep_mult=4,payload=False):
    r,z,w,h,s=c['r'],c['z'],c['w'],c['h'],c['st']
    n=len(z)
    p,j,b,f,M=magnet(c)
    amps=j.reshape(n,4).sum(1)
    peak=b.reshape(n,4).max(1)+2e-7*np.abs(amps)/sqrt(w*h/pi)
    span=2*r*sin(pi/s)
    gross=np.linalg.norm(f,axis=1).reshape(n,4).sum(1)
    load=1.25*gross/s
    bearing=load/(w*span)
    strain=bearing/65e9+.0001/(2*r-hypot(w,h))
    fill=max(.05,np.max(np.abs(amps)/(w*h*.84*np.maximum(critical(peak,strain),1.))))
    pack=tau*r*w*h*n*(1500+7000*fill)
    # Use the resultant moment in a meridional plane with a conservative
    # sagitta allowance, not a cancellation of opposing load magnitudes.
    moment=(f[:,0]*(p[:,1]-np.repeat(z,4))-f[:,1]*(p[:,0]-r)).reshape(n,4).sum(1)
    lever=r*(1-np.cos(pi/s))
    extra=(np.abs(moment)+gross*lever)/s
    depth=np.sqrt(6*(load*span/4+extra)/(1312e6*w))
    beam=1570*w*span*s*depth.sum()
    frame=network(p,f,s*rep_mult,min(w,h)/2)
    if frame is None:return dict(failure='negative hoop')
    kg=pack+beam+frame['struts']+frame['ties']
    result=dict(wh_kg=TARGET*1000/kg,kg=kg,pack=pack,beam=beam,struts=frame['struts'],
                ties=frame['ties'],axial_kg=frame['axial_kg'],peak=peak.max(),fill=fill,
                bearing=bearing.max()/1e6,strain=strain.max(),virial=abs(np.sum(p*f)/E0-1),
                current=amps.max()/1000,err=frame['err'])
    issues=[k for k,v in [('bearing',result['bearing']>99.5),('strain',result['strain']>=.0025),
        ('fill',fill>.949),('virial',result['virial']>.12),('count',s*n>512),
        ('spacing',min(np.diff(z))<hypot(w,h)+.002),('diameter',r+hypot(w,h)/2>20)] if v]
    result['failure']='|'.join(issues)
    if payload:result.update(frame=frame,p=p,j=j,f=f,depth=depth,M=M,amps=amps,peaks=peak)
    return result
