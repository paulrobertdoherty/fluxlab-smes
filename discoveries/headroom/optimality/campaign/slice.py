"""Cover all positive paired current grades and prove attainment in O2a.

The constructive subinterval is tested with outward rounding. This file relies on
the analytical balance, dual work and field-energy proofs in CERTIFICATE.md.
"""
import json
from certificate import (Problem,HERE,LOW,HIGH,V,I,S,CT,CC,SIGC,SIGT,PI,TAU,SF,
                         imax,imin,hull,sin_small,BC,LIMIT,pos,save)

LO=V('.456')
HI=V('.461')
DELTA=V('.000001')


def state(p,q,E):
    scale=(E/p.energy(q,1-q)).sqrt()
    x,y=q*scale,(1-q)*scale
    v=p.state(x,y)
    v.update(A=x,B=y,scale=scale)
    return v


def ideal(p,q,E):
    """Check the exact construction, not the pre-rounded member schedule."""
    v=state(p,q,E)
    fr,fz=v['fr'],v['fz']
    m=p.m
    for x in [v['A'],v['B']]:
        pos(x-1)
        pos(10**10-x)
    pos(BC-v['peak'])
    pos(LIMIT-v['strain'])
    pos(V(100000000)-v['bearing'])
    pos(V('.95')-v['fill'])
    pos(v['fill']-V('.05'))
    pos(V('.12')-abs(v['trace']/E-1))
    j=[a/4 for a in [v['A'],v['B'],v['B'],v['A']] for _ in range(4)]
    field_lo=sum(a*b for a,b in zip(j,p.fields(p.smooth,j)))/2
    pos(field_lo/E-V('.9'))
    for d in v['depths']:
        pos(d)
        pos(p.h-d)
    H=[]
    D=[]
    N=[]
    gaps=[]
    capacity=[]
    m=p.m
    s=sin_small(PI/m)
    axial=[V(0),V(0)]
    outer=p.z[-1]+p.diag/2
    radius=p.R+p.diag/2
    rods=[]
    for k in range(8):
        a,z=p.x[2*k]
        b,_=p.x[2*k+1]
        h=fr[2*k]+fr[2*k+1]
        pos(h)
        area=h/(2*m*s*SIGT)
        tr=(area/PI).sqrt()
        H.append(area)
        pos(outer-abs(z)-tr)
        pos(radius-a-tr)
        if k:
            gaps.append(z-p.x[2*k-2][1]-tr-last)
            pos(gaps[-1])
        last=tr
        rad=-fr[2*k+1]/(m*SIGC)
        D.append(rad)
        rods.append((rad,b-a))
        for i in range(2):axial[i]+=fz[2*k+i]/(m*SIGC)
        if k<7:
            N.append(axial.copy())
            rods.extend((ar,p.x[2*k+2][1]-z) for ar in axial)
    gauge=imin(p.w,p.h)/2
    for ar,length in rods:
        pos(ar)
        pos(length-V('1e-8'))
        outer_s=(ar/PI).sqrt()
        pos(radius-p.x[1][0]-outer_s)
        pos(outer-p.x[-1][1]-outer_s)
        pos(p.x[0][0]*s-outer_s)
        capacity.extend([4*SIGC*SF*length.sq()/(PI*107000000000*ar),
                         4*SIGC*SF*length.sq()/(PI.sq()*107000000000*gauge.sq())])
    pos(1-imax(*capacity))
    # q is fixed in this derivative. Both paired drives scale by t.
    # Test the strict sign with an upper logarithmic slope for every fill branch.
    b=v['peak']
    eps=v['strain']
    slope=1+b/(5+b)+b/(BC-b)+4*eps.sq()/(LIMIT.sq()-eps.sq())
    monotone=2*(1500+7000*v['fill'])-7000*v['fill']*slope
    pos(monotone)
    mass=p.pack(v['fill'])+v['beams']+v['work']
    return dict(q=q,inner_A=v['B']/1000,end_A=v['A']/1000,fill=v['fill'],
                energy_Wh=E/3600,peak_T=v['peak'],bearing_MPa=v['bearing']/1000000,
                strain=eps,field_error_upper=1-field_lo/E,virial_error=abs(v['trace']/E-1),
                arch_clearance_m=imin(*gaps),max_rod_buckling=imax(*capacity),
                slope_slack=monotone,truss_kg=v['work'],beam_kg=v['beams'],
                assembly_kg=mass,wh_kg=E/(3600*mass),depth_m=v['depths'],hoop_m2=H,
                radial_m2=D,axial_m2=N)


def tiles(p,left,right,limit,inside):
    """Yield the closed cover. A zero upper bound marks a proved exclusion."""
    stack=[(left,right,0)]
    while stack:
        l,r,n=stack.pop()
        assert n<=52
        q=hull(l,r)
        bound=p.upper(q,HIGH if inside else hull(LOW,HIGH))
        if bound is not None and bound.hi<=limit.lo:
            if inside:ideal(p,q,hull(LOW,HIGH))
            yield [q.lo,q.hi,bound.hi,n,inside]
        else:
            mid=(l+r)/2
            stack.extend([(mid.lower(),r,n+1),(l,mid.upper(),n+1)])


def show(x):
    if isinstance(x,I):return x.display(13)
    if isinstance(x,list):return [show(v) for v in x]
    return x


def optimize(p):
    if not __debug__:raise RuntimeError('Assertions required')
    nominal=p.verify()
    p.smooth=p.kernels(2)[0]
    # Find a witness by ternary sampling, then certify it with a covering
    # computation independent of unimodality or the sampling results.
    l,r=LO,HI
    for _ in range(55):
        a=(2*l+r)/3
        b=(l+2*r)/3
        if p.upper(a,HIGH).lo>p.upper(b,HIGH).lo:r=b.upper()
        else:l=a.lower()
    q=((l+r)/2).lower()
    witness=ideal(p,q,HIGH)
    witness.update(diameter_m=nominal['diameter_m'],height_m=nominal['height_m'],
                   stray_35m_mT=p.stray(1000*witness['end_A'],1000*witness['inner_A']))
    score=witness['wh_kg']
    pos(score-nominal['wh_kg'])
    leaves=list(tiles(p,V(0),LO,nominal['wh_kg'],False))
    leaves.extend(tiles(p,LO,HI,score+DELTA,True))
    leaves.extend(tiles(p,HI,V(1),nominal['wh_kg'],False))
    assert leaves[0][0]==0 and leaves[-1][1]==S
    assert all(i[1]>=j[0] for i,j in zip(leaves,leaves[1:]))
    high=max(x[2] for x in leaves)
    assert 0<=high-score.lo<=DELTA.lo
    result=dict(witness_q_scaled=q.lo,scale=S,
                witness={k:show(v) for k,v in witness.items()},cells=len(leaves),
                central_cells=sum(x[-1] for x in leaves),
                depth=max(x[3] for x in leaves),lower=score.display(10)[0],
                upper=I(high,high).display(10)[1],gap=I(high-score.lo,high-score.lo).display(10)[1])
    return result,leaves


if __name__=='__main__':
    p=Problem(HERE/'four_rings.json')
    result,leaves=optimize(p)
    save(HERE/'slice_result.json',result)
    save(HERE/'slice_cover.json',dict(scale=S,columns=['q_lo','q_hi','upper','depth','central'],cells=leaves))
    print(json.dumps({k:v for k,v in result.items() if k!='witness'},indent=2))
