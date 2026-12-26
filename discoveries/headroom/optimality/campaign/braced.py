"""O2c static equilibrium and metrology, with initial tension in added ties.

The parent winding and the original rod, hoop and beam sections stay fixed.
The braces have nonzero initial force and change the existing member loads.
"""
import argparse
from collections import Counter
from fractions import Fraction as Q

from common import HERE, WORK, save
from certificate import V, S, PI, pos, exact, imax, imin, SIGT
from brace_bound import trig
import wide

M = wide.N
PINS = [(V(r), V(z)) for z in wide.Y for r in wide.RHO]
DENSITY = 1570
MODULUS = 164000000000


def flip(i):
    return 4*(7-i//4)+i%4


def orbit(i,j,h):
    """All directed triples in this group, up to sector rotations."""
    return sorted({(z(a),z(b),angle%M)
                   for a,b in ((i,j),(j,i))
                   for z in (lambda x:x, flip)
                   for angle in (h,-h)})


def length(i,j,h):
    r,z=PINS[i]
    s,y=PINS[j]
    c,_=trig(M,h)
    return ((r-s).sq()+(z-y).sq()+2*r*s*(1-c)).sqrt()


def layout(design):
    assert design['parent']=='wide.json' and design['sectors']==M
    assert design['model']=='O2c' and design['columns']==['i','j','step','group_mm2']
    listed=set()
    for i,j,h,area in design['braces']:
        assert all(type(v) is int for v in (i,j,h,area))
        assert 0<=i<=j<len(PINS) and 0<=h<=M//2 and (i!=j or h)
        assert area>0
        edges=orbit(i,j,h)
        assert not listed.intersection(edges)
        listed.update(edges)
        assert len(edges)<=8 and (area*2)%len(edges)==0
        yield (i,j,h),edges,V(area)/1000000


def braces(design):
    stress=V(design['tie_stress_Pa'])
    pos(stress)
    pos(SIGT-stress)
    # Force components integrated over all sectors at each radial/height point.
    changes=[[V(0),V(0),V(0)] for _ in PINS]
    mass,work=V(0),V(0)
    outer_r=V(wide.R)+wide.DIAG/2
    outer_z=V(wide.Z[-1])+wide.DIAG/2
    total=0
    degree=Counter()
    areas=[]
    lengths=[]
    for key,edges,group_area in layout(design):
        size=len(edges)*M//2
        A=group_area*2/len(edges)
        assert A.lo>=V('.000001').lo
        areas.append(A)
        ell=length(*key)
        lengths.append(ell)
        pos(ell-V('1e-8'))
        mass+=DENSITY*ell*A*size
        N=A*stress
        work+=ell*N*size
        total+=size
        radius=(A/PI).sqrt()
        for i,j,h in edges:
            degree[i]+=1
            r,z=PINS[i]
            s,y=PINS[j]
            pos(outer_r-r-radius)
            pos(outer_z-abs(z)-radius)
            c,sn=trig(M,h)
            changes[i][0]+=M*N*(s*c-r)/ell
            changes[i][1]+=M*N*(y-z)/ell
            changes[i][2]+=M*N*s*sn/ell
    for i,(x,y,z) in enumerate(changes):
        assert z.lo<=0<=z.hi
        for err in [changes[flip(i)][0]-x, changes[flip(i)][1]+y]:
            assert err.lo<=0<=err.hi
    assert M*sum(degree.values())==2*total
    residual=work+sum(r*x+z*y for (r,z),(x,y,_) in zip(PINS,changes))
    assert residual.lo<=0<=residual.hi
    report=dict(ties=total,groups=len(areas),max_ties_at_pin=max(degree.values()),
                ties_kg=mass,added_tension_J=work,active_stress_Pa=stress,
                tie_strain=stress/MODULUS,min_mm2=imin(*areas)*10**6,max_mm2=imax(*areas)*10**6,
                min_length_m=imin(*lengths),max_length_m=imax(*lengths))
    return changes,report


def apply(state,changes,work):
    # Superpose the forces exerted by the new ties. The existing structure
    # balances these plus the magnetic loads. Its virial decreases by work.
    F=[[[v+changes[4*i+j][a] for a,v in enumerate(force)] for j,force in enumerate(row)]
       for i,row in enumerate(state['force'])]
    return dict(state,work=state['work']-work,force=F)


def installed(zero,graph):
    hw=zero['installed']
    t=hw['hoop_m2']
    d=hw['radial_m2']
    a=hw['vertical_m2']
    edges=[(4*j+i,4*j+i,1) for j in range(8) for i in range(2)]
    edges+=[(4*j+i,4*j+i+1,0) for j in range(8) for i in range(3)]
    edges+=[(i,i+4,0) for i in range(28)]
    forces=graph['hoop']+[-f for f in graph['rods']]
    assert len(edges)==len(forces)==len(t+d+a)
    return [(edge,N,V(area)*(MODULUS if i<len(t) else 107000000000))
            for i,(edge,N,area) in enumerate(zip(edges,forces,t+d+a))]


def render(item):
    return {k:x.display(11) if hasattr(x,'display') else x for k,x in item.items()}


def verify(design,grids,verbose=False):
    zero=exact(HERE/'wide.json')
    # This test changes the braces only. No thinning the parent winding.
    assert design['fill']==zero['config']['fill']
    changes,added=braces(design)
    report=render(added)
    amp=[V(p['current']*1000) for p in zero['config']['poses']]
    loads=[]
    tests={}
    for k in grids:
        state=wide.loads(k,amp)
        combined=apply(state,changes,added['added_tension_J'])
        result,issues=wide.verify(zero,combined)
        if issues:
            print('failed parent bars',issues,render(result),flush=True)
        assert not issues
        frame=wide.network(combined)
        loads.append(installed(zero,frame))
        kg=result['kg']+added['ties_kg']
        score=state['energy']/(3600*kg)
        slack=state['energy']/72000-kg
        pos(slack)
        pos(score-20)
        # The original electromagnetic force moment is recovered when all
        # tie forces are included, including the new pretension.
        virial=abs(state['work']/state['energy']-1)
        pos(V('.12')-virial)
        result.update(kg=kg,wh_kg=score,spare_kg=slack,virial_error=virial,
                      extra_ties_kg=added['ties_kg'])
        tests[str(k)]=render(result)
        if verbose:
            print(k,score,slack,result['compression'],result['euler'],flush=True)
    lower=[]
    # Stress-dependent geometric stiffness is monotone in signed tension.
    # Use the least favorable force independently for each bar over all grids.
    for entries in zip(*loads):
        edge,_,ea=entries[0]
        assert all(edge==e and (ea.lo,ea.hi)==(a.lo,a.hi) for e,f,a in entries)
        n=imin(*(f for _,f,_ in entries))
        lower.append([*edge,n.display(6)[0],ea.display(6)[0]])
    # Make the lower comparison matrix exactly symmetric under z reflection.
    for e in lower:
        i,j,h=e[:3]
        u,v=sorted((flip(i),flip(j)))
        partner,=[x for x in lower if x[:3]==[u,v,h]]
        assert partner[4]==e[4]
        value=min([e[3],partner[3]],key=Q)
        partner[3]=e[3]=value
    return dict(model=design,added=report,grids=tests,comparison_N_EA=lower)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    from common import read
    parser=argparse.ArgumentParser()
    parser.add_argument('k',nargs='*',type=int,default=wide.GRIDS)
    args=parser.parse_args()
    design=read(HERE/'braced.json')
    print(render(braces(design)[1]),flush=True)
    data=verify(exact(HERE/'braced.json'),args.k,True)
    data['model']=design
    if tuple(args.k)==wide.GRIDS:
        save(HERE/'braced_certificate.json',data)
    else:
        save(WORK/'braced_subset.json',data)
