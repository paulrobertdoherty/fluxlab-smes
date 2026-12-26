"""Optional dead-load tangent test for the pin frame, by cyclic harmonics.

Use one meridional plane of unknowns. This is a numerical sensitivity study,
not a replacement for coupled solid / coil / electromagnetic analysis.
"""
import argparse
from itertools import product
from math import pi,tau,sin,cos
import numpy as np

from common import HERE,read,table,save
from certificate import Problem,V,S,exact
import wide
from braces import round_loads


def num(v):
    return (v.lo+v.hi)/(2*S)


def case(name):
    if name=='round':
        p=Problem(HERE/'four_rings.json')
        r,z,h,m,axial,H,e,kg=round_loads()
        v=p.state(*p.drive[:2])
        hoop=[sum(v['fr'][j:j+2])/(2*m*wide.sin_small(wide.PI/m)) for j in range(0,16,2)]
        radial=[-v['fr'][2*j+1]/m for j in range(8)]
        axial=[x/m for row in axial for x in row]
        q=read(HERE/'four_rings.json')['ring']
        areas=q['hoop']+q['radial']+sum(q['axial'],[])
    else:
        q=exact(HERE/'wide.json')
        k=int(name)
        v=wide.loads(k,[V(c['current']*1000) for c in q['config']['poses']])
        out,fail=wide.verify(q,v)
        assert not fail
        f=wide.network(v)
        e,kg=v['energy'],out['kg']
        r,z,h,m=list(map(V,wide.RHO)),list(map(V,wide.Y)),2,wide.N
        hoop=f['hoop']
        radial=f['rods'][:24]
        axial=f['rods'][24:]
        mat=q['installed']
        areas=mat['hoop_m2']+mat['radial_m2']+mat['vertical_m2']
    n,t=len(r),len(z)
    # The tuples identify two nodes on the fundamental section and the
    # offset of the other endpoint in azimuthal sectors.
    hoop_edges=[(n*j+i,n*j+i,1) for j in range(t) for i in range(h)]
    radial_edges=[(n*j+i,n*j+i+1,0) for j in range(t) for i in range(n-1)]
    axial_edges=[(n*j+i,n*(j+1)+i,0) for j in range(t-1) for i in range(n)]
    edges=hoop_edges+radial_edges+axial_edges
    forces=list(map(num,hoop))+[-num(x) for x in radial+axial]
    assert len(edges)==len(forces)==len(areas)
    return dict(r=list(map(num,r)),z=list(map(num,z)),h=h,m=m,energy=num(e),mass=num(kg),
                installed={key:(N,float(A)) for key,N,A in zip(edges,forces,areas)})


def braces(c,mirrors):
    n,t=len(c['r']),len(c['z'])
    for dr,dz,dk in product([0,1],repeat=3):
        if dr+dz+dk==0:continue
        family=''.join(v for v,b in zip('rza',(dr,dz,dk)) if b)
        for i in range(n-dr):
            for j in range(t-dz):
                p=j*n+i
                options={(p,p+dr+n*dz,dk)}
                if mirrors:
                    for a,b in product(range(dr+1),range(dz+1)):
                        x=p+a+n*b
                        y=p+dr-a+n*(dz-b)
                        options.add((x,y,dk) if dk else (min(x,y),max(x,y),0))
                for key in sorted(options):
                    if key not in c['installed']:yield key,family


def matrix(c,mirrors=False,quotient=True):
    n,t,m=len(c['r']),len(c['z']),c['m']
    d=3*n*t
    step=tau/m
    rot=np.array([[cos(step),-sin(step),0],[sin(step),cos(step),0],[0,0,1]])
    p=np.array([(r,0.,z) for z in c['z'] for r in c['r']])
    choices=dict(braces(c,mirrors))
    families=['installed']+sorted(set(choices.values()))
    periodic=np.zeros((2,len(families),d,d))
    cost=np.zeros(len(families))
    for key in list(c['installed'])+list(choices):
        a,b,turn=key
        ia=slice(a*3,a*3+3)
        ib=slice(b*3,b*3+3)
        U=rot if turn else np.eye(3)
        dl=U@p[b]-p[a]
        ell=np.linalg.norm(dl)
        direction=dl/ell
        slot=families.index(choices.get(key,'installed'))
        # One area variable per brace family measured in square millimetres.
        N,A=c['installed'].get(key,(0.,1e-6))
        E=164e9 if N>0 else 107e9
        K=((E*A-N)*np.outer(direction,direction)+N*np.eye(3))/ell
        periodic[0,slot,ia,ia]+=K
        periodic[0,slot,ib,ib]+=U.T@K@U
        periodic[turn,slot,ia,ib]-=K@U
        if not turn:periodic[0,slot,ib,ia]-=U.T@K
        cost[slot]+=m*A*ell*(1570 if N>0 else 4420)
    # One representative of each complex conjugate pair. Quotient out
    # translations by fixing one coordinate where that null vector is nonzero.
    blocks=[]
    for k in range(m//2+1):
        angle=step*k
        B=periodic[0]+cos(angle)*(periodic[1]+periodic[1].transpose(0,2,1))
        B=B+1j*sin(angle)*(periodic[1]-periodic[1].transpose(0,2,1))
        if k<2:
            translation=np.tile([0.,0.,1.] if not k else [1.,1j,0.],n*t)
            assert np.max(np.abs(B@translation))<1.e-3
            axis=2 if not k else 0
            if quotient:
                B=np.delete(np.delete(B,axis,axis=1),axis,axis=2)
        blocks.append(B/1e6)
    return families,blocks,cost


def stable(B,a):
    K=B[0]+a*B[1]
    try:np.linalg.cholesky(K)
    except np.linalg.LinAlgError:return False
    return True


def uniform(name,c,mirrors):
    families,blocks,cost=matrix(c,mirrors)
    total=cost[1:].sum()
    rows=[]
    for k,b in enumerate(blocks):
        B=np.stack((b[0],b[1:].sum(0)))
        eig=np.linalg.eigvalsh(B[0])
        lo=hi=0.
        if eig[0]<-1.e-6:
            hi=100.
            while not stable(B,hi):
                hi*=2
                assert hi<1e7
            for _ in range(25):
                mid=.5*(lo+hi)
                if stable(B,mid):hi=mid
                else:lo=mid
        rows.append(dict(name=name,mirrors=int(mirrors),harmonic=k,
            unbraced_negative=int(np.sum(eig<-1.e-6)),least_unbraced_MN_m=eig[0],
            threshold_mm2=hi,extra_kg=hi*total,wh_kg=c['energy']/3600/(c['mass']+hi*total)))
    print('uniform',max(rows,key=lambda v:v['threshold_mm2']),flush=True)
    return rows


def main():
    p=argparse.ArgumentParser()
    p.add_argument('names',nargs='*',default=['round','32','128'])
    opt=p.parse_args()
    rows=[]
    for name in opt.names:
        c=case(name)
        for reflect in (False,True):
            rows.extend(uniform(name,c,reflect))
    table(HERE/'frame_modes.csv',rows)


if __name__=='__main__':main()
