"""O3 design aid, axisymmetric volume fractions in a bounded annulus.

No inclusion of O1/O2 or global bound is asserted. The regularized current
kernel is tied to the mesh. The reconstruction uses the original full tests.
"""
import numpy as np
import argparse
from math import sqrt,pi,tau,ceil
from common import table,save,read,Runner,show,replay,HERE
from axis_model import coefficients,network,grid,critical,E0,magnet
from ring_check import make

R=19.31
W=.97
DZ=.675
Z=(np.arange(8)-3.5)*DZ
P=grid(R,Z,W,DZ,nz=1)
M,BR,BZ=coefficients(P,.2235*(W/2+DZ))
assert np.linalg.eigvalsh(M).min()>0


def trial(X):
    # Two azimuthal currents per plane. No radial/axial component or normal
    # current on the boundary. Reflect current density across the midplane.
    x=X.reshape(4,2)
    j=np.vstack([x,x[::-1]]).flatten()
    if np.max(np.abs(j))==0:return dict(issue='zero current')
    j=j*sqrt(2*E0/(j@M@j))
    br,bz=BR@j,BZ@j
    B=np.hypot(br,bz)
    length=tau*P[:,0]
    f=(length*j)[:,None]*np.column_stack([bz,-br])
    # Every material cell pays force transfer across its own radial width.
    bearing=1.25*np.linalg.norm(f,axis=1)/(length*W/2)
    strain=bearing/65e9+.0001/(2*P[:,0])
    Jc=critical(B,strain)
    if np.any(Jc<=0) or bearing.max()>100e6:return dict(issue='field/strain/bearing')
    # The occupied subvolume is conductor plus matrix at 75% local fill.
    wire=np.abs(j)/(.84*Jc)*length
    matrix=wire/3
    frame=network(P,f,256,W/4)
    if frame is None:return dict(issue='negative hoop')
    steel_v=np.zeros((8,2))
    tie_v=(frame['H']*P[:,0].reshape(8,2))/1312e6
    for vol,t,a in [(steel_v,frame['Cz'],frame['Cr']),(tie_v,frame['Tz'],frame['Tr'])]:
        vol[:-1]+=DZ*t/2
        vol[1:]+=DZ*t/2
        vol[:,:-1]+=a*W/4
        vol[:,1:]+=a*W/4
    assert np.isclose(steel_v.sum()*4420,frame['struts'])
    assert np.isclose(tie_v.sum()*1570,frame['ties'])
    void=1-(steel_v.flatten()+tie_v.flatten()+wire+matrix)/(W*DZ/2*length)
    if void.min()<0:return dict(issue='volume')
    kg=wire.sum()*8500+matrix.sum()*1500+frame['ties']+frame['struts']
    return dict(issue='',sum_kg=kg,wire_kg=wire.sum()*8500,matrix_kg=matrix.sum()*1500,
        ties=frame['ties'],rods=frame['struts'],peak=B.max(),bearing=bearing.max()/1e6,
        min_void=void.min(),residual=frame['err'],virial=abs(frame['trace']/E0-1),
        current_At=j.tolist(),wire_m3=wire.tolist(),matrix_m3=matrix.tolist(),
        carbon_m3=tie_v.flatten().tolist(),titanium_m3=steel_v.flatten().tolist())


def search():
    rng=np.random.default_rng(35023)
    rows=[]
    best=None
    for i in range(1200):
        if i==0:x=np.ones(8)
        elif i<420 or best is None:x=rng.uniform(.12,1.5,8)
        else:x=np.clip(best[0]+rng.normal(0,.25*(1200-i)/780+.003,8),.12,1.5)
        y=trial(x)
        rows.append(dict(id=i,**{f'x{k}':v for k,v in enumerate(x)},
                         **{k:v for k,v in y.items() if not isinstance(v,list)}))
        if not y['issue'] and (best is None or y['sum_kg']<best[1]['sum_kg']):
            best=x,y,i
    table(HERE/'relaxed.csv',rows)
    assert best is not None
    x,y,i=best
    save(HERE/'relaxed.json',dict(id=i,r=R,width=W,step=DZ,points=P.tolist(),**y))
    # Projection: sum the four currents of each successive 2-by-2 block,
    # then restore common pack fill, radial and axial build and beam paths.
    totals=np.array(y['current_At']).reshape(4,4).sum(1)
    ratio=totals[0]/totals[1]
    print(i,y['sum_kg'],ratio,flush=True)
    choices=[]
    for n,g in enumerate([ratio,.95*ratio+.05,.75*ratio+.25,.5*ratio+.5,1.]):
        for w,h in [(W,.91),(1.04,.82),(1.11,.70)]:
            c=dict(r=R,w=w,h=h,z=[-2.025,-.675,.675,2.025],drives=[g,1.,1.,g],st=128)
            # O1 truss is resized. No ring vertex prescription is carried over.
            from round_screen import local
            from common import base,loop
            record=local(c,2)
            amps=magnet(c)[1].reshape(4,4).sum(1)
            fill=min(.95,ceil(record['fill']*1000)/1000)
            cfg=base(family='curve_3d',count=4,curves=[loop(z,R) for z in c['z']],
                     build=w,height=h,fill=fill,current=round(amps.max()/1000,5),
                     connection='independent',poses=[dict(current=round(a*1.00004/1000,5)) for a in amps])
            q=dict(mode='full',level=10,config=cfg,integrate=True,factor=8,segments=256,stations=128)
            choices.append((dict(index=len(choices),grade=g,w=w,h=h,drive_blend=n,**record),q))
    table(HERE/'reconstruction.csv',[r for r,q in choices])
    # Keep both the unadjusted mapping and the nearest usable current blend.
    first,q=choices[0]
    save(HERE/'projected.json',q)
    valid=[(r,q) for r,q in choices if not r['error']]
    r,q=min(valid,key=lambda t:(t[0]['drive_blend'],t[0]['kg']))
    print(first,r,flush=True)
    save(HERE/'rebuilt.json',q)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    a=parser.parse_args()
    if a.check:
        with Runner() as run:
            used=[]
            for name in ('projected','rebuilt'):
                q=read(HERE/f'{name}.json')
                if q not in used:show(name,q,replay(run,name,q))
                used.append(q)
    else:search()
