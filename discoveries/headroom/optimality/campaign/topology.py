"""Audit polygonal link diagrams and connectivity separately from the score.

All crossing arithmetic after snapping the vertices is integral. The output
describes closed pack centrelines. Electrical links and leads are excluded.
"""
from collections import Counter
from itertools import combinations
from math import pi,cos,sin,tau,hypot,dist,fsum
import json

from common import HERE,WORK,CONTROLS,read,table
from work_bound import raw


def crossings(paths):
    """Return pairwise linking, crossing counts and self crossing signs.

    Use an oblique rational view. Reject nongeneric endpoint crossings
    instead of deciding their orientation by a numerical tolerance.
    """
    for a,b in [(1357,-3985),(3473,1801),(-5489,7801),(8153,-9461)]:
        try:return diagram(paths,a,b)
        except ArithmeticError:pass
    raise ArithmeticError('No generic projection')


def diagram(paths,a,b):
    n=len(paths)
    edges=[]
    for i,path in enumerate(paths):
        v=[]
        for point in path:
            x,y,z=[round(s*10**10) for s in point]
            v.append((100000*x+a*z,100000*y+b*z,z))
        for k,(x,y) in enumerate(zip(v,v[1:]+v[:1])):
            assert x[:2]!=y[:2]
            edges.append((min(x[0],y[0]),max(x[0],y[0]),min(x[1],y[1]),max(x[1],y[1]),i,k,x,y))
    signs=Counter()
    counts=Counter()
    active=[]
    for edge in sorted(edges):
        lo,hi,v,w,i,k,p,p2=edge
        active=[e for e in active if e[1]>=lo]
        for l,h,low,high,j,u,q,q2 in active:
            if high<v or w<low:continue
            if i==j and (k-u)%len(paths[i]) in (1,len(paths[i])-1):continue
            x,y,z=[r-s for r,s in zip(p2,p)]
            X,Y,Z=[r-s for r,s in zip(q2,q)]
            dx,dy=q[0]-p[0],q[1]-p[1]
            det=x*Y-y*X
            t=dx*Y-dy*X
            s=dx*y-dy*x
            if det==0:
                if t==0:raise ArithmeticError
                continue
            if det<0:det,t,s,sg=-det,-t,-s,-1
            else:sg=1
            if min(t,s)<0 or max(t,s)>det:continue
            if 0 in (s,t) or det in (s,t):raise ArithmeticError
            top=(p[2]-q[2])*det+z*t-Z*s
            if top==0:raise ArithmeticError
            ind=min(i,j),max(i,j)
            signs[ind]+=sg*(1 if top>0 else -1)
            counts[ind]+=1
        active.append(edge)
    pairs=list(combinations(range(n),2))
    assert all(signs[p]%2==0 for p in pairs)
    return dict(view=[a,b],link=[signs[p]//2 for p in pairs],crossings=[counts[p] for p in pairs],
                self_counts=[counts[(i,i)] for i in range(n)],writhe=[signs[(i,i)] for i in range(n)])


def components(parts):
    # Do not connect bars just because they cross away from a node.
    parent={}
    def node(x):
        v=tuple(round(f,8) for f in x)
        parent.setdefault(v,v)
        return v
    def root(x):
        while parent[x]!=x:
            parent[x]=parent[parent[x]]
            x=parent[x]
        return x
    used=0
    for piece in parts:
        if not piece['link']:continue
        a,b=map(node,piece['link'])
        parent[root(a)]=root(b)
        used+=1
    cc=Counter(root(p) for p in parent)
    return len(parent),used,len(cc),sorted(cc.values(),reverse=True)[:6]


def reduce_stack(paths):
    """For concentric circles or the common vertical harmonic only."""
    from math import hypot
    profile=[]
    for path in paths:
        r=hypot(*path[0][:2])
        z=fsum(p[2] for p in path)/len(path)
        if max(abs(hypot(*p[:2])-r) for p in path)>1e-7:return None
        a=2*fsum(p[2]*sin(3*tau*i/len(path)) for i,p in enumerate(path))/len(path)
        if max(abs(p[2]-z-a*sin(3*tau*i/len(path))) for i,p in enumerate(path))>1e-7:return None
        profile.append((r,z,a))
    if max(p[2] for p in profile)-min(p[2] for p in profile)>1e-7:return None
    return signature(profile)


def signature(profile):
    # The azimuth origin can flip the common sine sign. A rigid half turn
    # reverses axial order. Center and sort so labels and translations vanish.
    middle=fsum(p[1] for p in profile)/len(profile)
    return min(tuple(sorted((round(r,8),round(sign*(z-middle),8),round(abs(a),8))
                            for r,z,a in profile)) for sign in (-1,1))


def duplicates():
    from paths import config
    seen={}
    read_pars=read(HERE/'arrays_parameters.json')
    for key,pars in read_pars.items():
        c,_=config(*pars)
        s=signature([(v['u'][0][0],v['center'][2],v['v'][2][2]) for v in c['curves']])
        primary=seen.setdefault(s,key)
        yield dict(name=key,same_centerlines_as=primary,same_pack=int(
            read_pars[primary][3:5]==pars[3:5]),duplicates_earlier=int(key!=primary))


def azimuth(path):
    """Winding about the laboratory z-axis by signed positive-ray crossings."""
    coords=[(round(x*1e10), round(y*1e10)) for x,y,z in path]
    winding=0
    for (x,y),(u,v) in zip(coords,coords[1:]+coords[:1]):
        if y<=0<v:
            if x*v-u*y>0:winding+=1
        elif v<=0<y:
            if x*v-u*y<0:winding-=1
        if x*v-u*y==0 and x*u+y*v<=0:
            raise ArithmeticError('Path hits winding axis')
    return winding


def report(name,seen=None):
    data=raw(name,10)
    c=data['request']['config']
    r=data['result']
    paths=[p['path'] for p in r['packs']]
    assert all(len(path) for path in paths)
    g=c['family']
    n=len(paths)
    profile=reduce_stack(paths)
    if g=='contour_toroid':
        layout='continuous contour' if c['contour']['continuous'] else 'discrete contour'
        pitch=c['pitch_number'] if c['contour']['continuous'] else 1
    elif profile:
        layout='coaxial' if not profile[0][2] else 'wavy ring array'
        pitch=0
    else:
        layout='other Cartesian'
        pitch=''
    az=[azimuth(path) for path in paths]
    signs=[1 if p['current']>0 else -1 for p in r['packs']]
    oriented=[a*b for a,b in zip(az,signs)]
    top=crossings(paths)
    if layout=='continuous contour':assert all(abs(v)==pitch for v in top['link'])
    if profile:assert all(v==0 for v in top['link'])
    nstations=sum(b['kind']=='winding beam' for b in r['structures'])//n
    length=fsum(dist(a,b) for path in paths for a,b in zip(path,path[1:]+path[:1]))
    bars=[p for p in r['structures'] if p['kind']!='winding beam']
    vertices,links,cc,sizes=components(bars)
    _,_,allcc,_=components(r['structures'])
    duplicate=''
    if profile is not None and seen is not None:
        duplicate=seen.setdefault(profile,name)
    return dict(name=name,layout=layout,packs=n,circuit=c['connection'],
        winding_signs=signs,azimuth_turns=az,oriented_azimuth_turns=oriented,
        poloidal_turns=pitch,**top,same_profile_as=duplicate,
        beam_stations=nstations*n,mean_arc_m=length/n/nstations,frame_vertices=vertices,
        frame_bars=links,frame_components=cc,largest_components=sizes,with_beams=allcc)


def main():
    keys=[*CONTROLS,'wrap0161n128','wrap0170n128','wavePilot','circlePilot_extended',
          'arrays0139n100','arrays0138n128','four_ringsO1_256','four_ringsO1_512_extended',
          'roundA3_086_320','roundA3_086_640','rebuilt','four_rings_256','A4_311_256']
    import csv
    with (HERE/'evaluations.csv').open() as f:
        for row in csv.DictReader(f):
            if row['level']=='10' and row['family'] in ('curve_3d','contour_toroid') and (
                    row['eligible']=='1' or row['name'].startswith('stock')):
                if row['name'] not in keys:keys.append(row['name'])
    rows=[]
    seen={}
    for name in keys:
        x=report(name,seen)
        rows.append(x)
        print(name,x['link'],x['frame_components'],x['with_beams'],flush=True)
    table(HERE/'topology.csv',rows)
    table(HERE/'array_duplicates.csv',duplicates())


if __name__=='__main__':
    main()
