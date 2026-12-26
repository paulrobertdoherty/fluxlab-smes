"""Sparse dual discovery, then an independent integer/rational certificate.
No third-party libraries are used by check(). Prices are in 10^-15 kg/N.
"""
from fractions import Fraction as Q
import math
from common import HERE, read, save
from work_bound import TIE, STRUT, UM, raw


def edges(k,n):
    """Reproduce the O1 ground structure, before any member removal."""
    pairs=set()
    m=k*n
    for i in range(m):
        for d in (1,2,n//3,n//2):
            j=i//n*n+(i+d)%n
            pairs.add((min(i,j),max(i,j)))
        for j in range((i//n+1)*n,m):
            if i%4==j%4 or (i%4==0 and j%4==1):
                pairs.add((i,j))
    for j in range(m,m+4):
        for i in range(j):
            pairs.add((i,j))
    return sorted(pairs)


def core(xyz):
    center=[sum(v)/len(xyz) for v in zip(*xyz)]
    r=.18*max(math.dist(center,p) for p in xyz)
    return [[round(v+r*s) for v,s in zip(center,signs)] for signs in
            [(1,1,1),(-1,-1,1),(-1,1,-1),(1,-1,-1)]]


def certfile(h):
    return HERE/'dual'/f"{h['name']}_{h['level']}.json"


def discover(h):
    import numpy as np
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix,hstack
    xyz=[s[:3] for s in h['stations']]
    m=len(xyz)
    pts=core(xyz)
    # Bind the four additional integer hypotheses to the calculated core,
    # not merely the endpoints of those bars selected in the current run.
    r=raw(h['name'],h['level'])['result']
    nodes=[p['link'][0] for p in r['structures'][:m]]
    calc=core([[v*UM for v in p] for p in nodes])
    if calc!=pts:
        pts=calc
    x=np.asarray(xyz+pts)/UM
    f=np.asarray([s[3:] for s in h['stations']]+[[0]*3]*4)/1e6
    a,b=np.array(edges(h['coils'],m//h['coils'])).T
    d=x[b]-x[a]
    n=len(a)
    ids=np.arange(n).repeat(6)
    rows=(3*np.column_stack((a,b)).repeat(3,axis=1)+[0,1,2]*2).flatten()
    matrix=coo_matrix((np.hstack((-d,d)).flatten(),(rows,ids)),shape=(x.size,n)).tocsc()
    included=np.ones(x.size,dtype=bool)
    included[m*3+np.array([0,1,2,4,5,8])]=False
    matrix=matrix[included,:]
    l2=(d*d).sum(1)
    costs=np.concatenate((float(TIE)*l2,float(STRUT)*l2))*1e6
    sol=linprog(costs,A_eq=hstack((matrix,-matrix),format='csc'),b_eq=f.flatten()[included],
                method='highs-ds',options={'dual_feasibility_tolerance':1e-8,'threads':1})
    if not sol.success:raise ValueError(sol.message)
    u=np.zeros(x.size)
    u[included]=sol.eqlin.marginals
    save(certfile(h),dict(core_um=pts,prices=np.rint(u.reshape(-1,3)*1e9).astype(np.int64).tolist()))
    print(h['name'],h['level'],n,sol.fun,float(check(h)),flush=True)


def check(h):
    cert=read(certfile(h))
    xyz=[s[:3] for s in h['stations']]+cert['core_um']
    u=cert['prices']
    assert len(cert['core_um'])==4 and len(u)==len(xyz)
    assert all(len(p)==3 and all(type(v) is int for v in p) for p in xyz+u)
    m=len(h['stations'])
    assert m%h['coils']==0
    num=den=1
    for i,j in edges(h['coils'],m//h['coils']):
        d=[v-w for v,w in zip(xyz[i],xyz[j])]
        du=[v-w for v,w in zip(u[i],u[j])]
        work=sum(v*w for v,w in zip(d,du))
        err=2*sum(map(abs,du))
        low=sum(max(abs(v)-2,0)**2 for v in d)
        assert low>0
        for sign,unit in [(1,TIE),(-1,STRUT)]:
            a=unit.numerator*low*10**9
            b=unit.denominator*(sign*work+err)
            if b*num>a*den:
                num,den=a,b
    # Allow ±1 N per reported force component, at all 512 stations.
    paid=sum((a*f-abs(a)) for prices,row in zip(u,h['stations']) for a,f in zip(prices,row[3:]))
    assert paid>0 and 0<num<=den
    return Q(num*paid,den*10**15)


if __name__=='__main__':
    for h in read(HERE/'work_inputs.json'):
        discover(h)
