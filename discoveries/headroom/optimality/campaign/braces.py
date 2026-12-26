"""A separate kinematic-rigidity and initial-stress sensitivity.

This is a dead-load test on the pin frame by itself. The original solver
checks individual member buckling, not the tangent stiffness of a frame.
"""
from itertools import product
from certificate import Problem,PI,V,I,TAU,sin_small,imax,imin,exact
from common import HERE,table
import wide


def round_loads():
    p=Problem(HERE/'four_rings.json')
    r=[p.x[i][0] for i in (0,1)]
    z=[x[1] for x in p.x[::2]]
    v=p.state(*p.drive[:2])
    vertical=[]
    totals=[V(0),V(0)]
    for j in range(7):
        totals=[x+y for x,y in zip(totals,v['fz'][2*j:2*j+2])]
        vertical.append(totals)
    # Horizontal stress work equals the radial moment by equilibrium.
    horizontal=sum(x*f for (x,_),f in zip(p.x,v['fr']))
    return r,z,1,p.m,vertical,horizontal,p.energy(*p.drive[:2]),p.verify()['kg']


def wide_loads(k):
    q=exact(HERE/'wide.json')
    amps=[V(c['current']*1000) for c in q['config']['poses']]
    v=wide.loads(k,amps)
    result,issues=wide.verify(q,v)
    assert not issues
    vertical=[]
    totals=[V(0)]*4
    for row in v['force'][:7]:
        totals=[x+y for x,(_,y) in zip(totals,row)]
        vertical.append(totals)
    horizontal=sum(V(radius)*x for row in v['force'] for radius,(x,_) in zip(wide.RHO,row))
    return list(map(V,wide.RHO)),list(map(V,wide.Y)),2,wide.N,vertical,horizontal,v['energy'],result['kg']


def trial(name,data):
    r,z,h,m,f,H,e,kg=data
    n,t=len(r),len(z)
    vertices=m*n*t
    edges=m*(h*t+(n-1)*t+n*(t-1))
    s=sin_small(PI/m)
    sin2=2*s*(1-s.sq()).sqrt()
    added=0
    length=V(0)
    strain=V(0)
    # The seven nonempty coordinate subsets generate all edges of a
    # consistent six-tetrahedra split. Skip the already installed bars.
    for dr,dz,dk in product([0,1],repeat=3):
        if dr+dz+dk==0:continue
        for i in range(n-dr):
            for j in range(t-dz):
                if dr+dz+dk==1 and (not dk or i<h):continue
                a,b=r[i],r[i+dr]
                dist2=(b-a).sq()+(z[j+dz]-z[j]).sq()+4*a*b*dk*s.sq()
                ell=dist2.sqrt()
                added+=m
                length+=m*ell
                if dk and dz:
                    strain+=m*(2*a*b*sin2).sq()/(dist2*ell)
    W=H-4*sum(x*y.sq()/(z[j+1]-z[j]) for j,row in enumerate(f) for x,y in zip(row,r))
    assert W.hi<0
    limit=-W/(107000000000*strain)
    A=V('.0001')
    plus=length*A*4420
    critical=length*limit*4420
    braced=W+107000000000*A*strain
    def lo(x):return x.display(6)[0]
    def hi(x):return x.display(6)[1]
    return dict(name=name,pins=vertices,installed_links=edges,
                internal_mechanisms_at_least=3*vertices-6-edges,
                added_zero_force_bars=added,total_length_m_upper=hi(length),
                extra_kg_at_100mm2_upper=hi(plus),score_at_100mm2_lower=lo(e/(3600*(kg+plus))),
                bare_twist_TJ_upper=hi(W/10**12),twist_at_100mm2_TJ_upper=hi(braced/10**12),
                uniform_minimum_mm2_for_twist_lower=lo(limit*1000000),
                uniform_minimum_kg_for_twist_lower=lo(critical),
                uniform_twist_score_upper=hi(e/(3600*(kg+critical))))


if __name__=='__main__':
    rows=[trial('O2a rounded',round_loads())]
    for k in wide.GRIDS:
        rows.append(trial('O2b k='+str(k),wide_loads(k)))
    table(HERE/'brace_sensitivity.csv',rows)
