"""Independent integer/interval bound for initially unloaded direct braces.

There is no dependency on the optimizer, a floating-point eigenvalue, or SciPy.
See STABILITY.md for the dead-load hypothesis and derivation.
"""
from fractions import Fraction as Q
from functools import lru_cache
from math import ceil,floor

from common import HERE,read,table
from certificate import PI,TAU,S,I,V,Problem,exact,sin_small
from braces import round_loads
import wide

UM=10**6
T=10**14
TITANIUM=Q(107000000000,4420)
CARBON=Q(164000000000,1570)


@lru_cache(None)
def trig(m,j):
    """cosine, sine of j full sector steps, reduced to an octant."""
    assert m%8==0
    q,t=divmod(j%m,m//4)
    flip=t>m//8
    if flip:t=m//4-t
    b=sin_small(TAU*t/m)
    a=(1-b.sq()).sqrt()
    if flip:a,b=b,a
    return [(a,b),(-b,a),(-a,-b),(b,-a)][q]


def trig_int(m,j):
    out=[]
    for x in trig(m,j):
        t=(x.lo+x.hi)*T//(2*S)
        if x.hi*T>(t+1)*S:t+=1
        assert (t-1)*S<=x.lo*T<=x.hi*T<=(t+1)*S
        assert abs(t)<=T
        out.append(t)
    return out


def frame(name):
    if name=='round':
        p=Problem(HERE/'four_rings.json')
        r,z,h,m,axial,H,e,kg=round_loads()
        v=p.state(*p.drive[:2])
        hoop=[sum(v['fr'][j:j+2])/(2*m*sin_small(PI/m)) for j in range(0,16,2)]
        radial=[-v['fr'][2*j+1]/m for j in range(8)]
        axial=[x/m for row in axial for x in row]
        areas=p.hw['hoop']+p.hw['radial']+sum(p.hw['axial'],[])
    else:
        q=exact(HERE/'wide.json')
        v=wide.loads(int(name),[V(c['current']*1000) for c in q['config']['poses']])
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
    hoops=[(n*j+i,n*j+i,1) for j in range(t) for i in range(h)]
    radials=[(n*j+i,n*j+i+1,0) for j in range(t) for i in range(n-1)]
    axial_bars=[(n*j+i,n*(j+1)+i,0) for j in range(t-1) for i in range(n)]
    edges=hoops+radials+axial_bars
    forces=hoop+[-v for v in radial+axial]
    assert len(edges)==len(forces)==len(areas)
    pieces=[(edge,N,V(A)*(164000000000 if j<len(hoops) else 107000000000))
            for j,(edge,N,A) in enumerate(zip(edges,forces,areas))]
    return [(a,b) for b in z for a in r],m,e,kg,pieces


def installed(coords,m,pieces,motions):
    total=V(0)
    for (i,j,step),N,EA in pieces:
        a,z=coords[i]
        b,w=coords[j]
        c,s=trig(m,step)
        delta=[a-c*b,-s*b,z-w]
        length=sum(x.sq() for x in delta).sqrt()
        for k,u in motions:
            x,y=u[i],u[j]
            C,D=trig(m,k*step)
            rot=[[c*y[0][t]-s*y[1][t],s*y[0][t]+c*y[1][t],V(y[2][t])] for t in [0,1]]
            for part in (0,1):
                relative=[x[l][part]-C*rot[part][l]+(1-2*part)*D*rot[1-part][l] for l in range(3)]
                norm=sum(q.sq() for q in relative)
                along=sum(p*q for p,q in zip(delta,relative))/length
                total+=(N*norm+(EA-N)*along.sq())/length
    assert total.hi<0
    return total*m


def micrometres(x):
    n=x.lo*UM//S
    assert n*S==x.lo*UM==x.hi*UM
    return n


def all_pairs(coords,m,motions):
    points=[(micrometres(a),micrometres(b)) for a,b in coords]
    rmax=max(r for r,z in points)
    assert min(r for r,z in points)>0 and max(abs(z) for r,z in points)<rmax
    scale=max(abs(t) for k,u in motions for p in u for axis in p for t in axis)
    error=24*rmax*T*scale
    num,den=0,1
    count=0
    for step in range(m//2+1):
        C,D=trig_int(m,step)
        trials=[(*trig_int(m,k*step),u) for k,u in motions]
        for i,(a,z) in enumerate(points):
            for j,(b,w) in enumerate(points):
                if step==0 and j<=i:continue
                count+=1
                # Lower bound on T times squared length in square micrometres.
                l2=T*((a-b)**2+(z-w)**2)+2*a*b*(T-C-1)
                assert l2>0
                A=a*T-b*C
                B=-b*D
                F=b*T-a*C
                G=a*D
                H=(z-w)*T
                value=0
                for c,s,u in trials:
                    (x,X),(y,Y),(q,Q_)=u[i]
                    (p,P),(v,V_),(r,R)=u[j]
                    x1=A*x+B*y+H*q
                    y1=A*X+B*Y+H*Q_
                    x2=F*p+G*v-H*r
                    y2=F*P+G*V_-H*R
                    # Enclose T^2 times d dot relative motion (real, imaginary).
                    value+=(abs(T*x1+c*x2-s*y2)+error)**2
                    value+=(abs(T*y1+c*y2+s*x2)+error)**2
                if value*den>num*l2*l2:
                    num,den=value,l2*l2
    # Dot products used um, squared lengths used um^2. Return inverse m^2.
    return count,Q(num*UM*UM,den*T*T)


def verify(name):
    ref='round' if name=='round' else '32'
    data=read(HERE/f'motions_{ref}.json')
    motions=[(row['harmonic'],row['pattern']) for row in data]
    points,m,E,M,pieces=frame(name)
    for k,u in motions:
        assert type(k) is int and 0<=k<=m//2 and len(u)==len(points)
        assert all(len(p)==3 and all(len(a)==2 and all(type(t) is int for t in a) for a in p) for p in u)
    W=installed(points,m,pieces,motions)
    count,maximum=all_pairs(points,m,motions)
    lower=-Q(W.hi,S)/maximum
    row=dict(frame=name,pins=m*len(points),directions=2*len(motions),pair_tests=count,
             bare_kg=V(Q(M.lo,S)).display(4)[0],allowed_extra_kg=ceil(Q(E.hi,S*72000)-Q(M.lo,S)))
    # For tension-only braces consider both signs of every test motion.
    # An unloaded tie supplies axial stiffness in at most one of these signs.
    for label,rate in [('titanium',TITANIUM),('unilateral',max(TITANIUM,CARBON/2)),
                       ('either',max(TITANIUM,CARBON))]:
        kg=lower/rate
        score=Q(E.hi,3600*S)/(Q(M.lo,S)+kg)
        row[label+'_kg_floor']=floor(kg)
        row[label+'_mWh_kg_upper']=ceil(score*1000)
    return row


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    rows=[]
    for name in ['round','32']:
        row=verify(name)
        rows.append(row)
        assert row['titanium_mWh_kg_upper']<20000
        if name=='32':assert row['unilateral_mWh_kg_upper']<20000
        print(row,flush=True)
    table(HERE/'brace_bounds.csv',rows)
