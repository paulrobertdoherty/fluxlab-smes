"""Deterministic Fourier search. The two-point screen is never a feasibility check."""
import argparse
import csv
from itertools import product
import math
import random

from common import HERE, WORK, TARGET, LEVELS, Runner, read, save, table, replay, show, spatial, base, loop
from pilot import tune_current


def ring_array(section,w,h,wave=0.,k=3,ellipse=0.):
    maxr=19.90-math.hypot(w,h)/2
    curves=[loop(z,maxr-dr,wave,k,ellipse) for dr,z in section]
    return base(family='curve_3d',count=len(curves),curves=curves,build=w,height=h)


def arrangements(n,d,layout):
    for i in range(n):
        t=i-(n-1)/2
        if layout=='flat':
            yield i*d,0.
        if layout=='stack':
            yield 0.,t*d
        if layout=='zig':
            yield d*(i%2),t*d*.7
        if layout=='block':
            yield d*(i//2),d*(i%2-.5)
        if layout=='bow':
            yield .35*t*t*d,t*d
        if layout=='fan':
            yield .72*i*d,.72*t*d


def config(label,n,k,w,h,d,wave,a=0.,b=0.,alpha=0.):
    if label in ('flat','stack','zig','block','bow','fan'):
        return ring_array(arrangements(n,d,label),w,h,wave,k), max(4,min(8,32//n))
    f=dict(a=[d,0.,a,0.],b=[0.]*4,c=[wave,0.,b,0.],d=[0.]*4,alpha=[alpha,0.,0.],
           continuous=label=='wrap')
    return base(family='contour_toroid',count=n,build=w,height=h,major_radius=19.91-d-abs(a)-math.hypot(w,h)/2,
                contour=f,pitch_number=k),1


def proposals(which):
    if which=='arrays':
        for n,layout,wt,h,gap,z in product((3,4,5,6),('flat','stack','zig','block','bow','fan'),
                                          (4.25,5.1),(.58,.83),(.06,.65),(0.,.65)):
            w=wt/n
            d=math.hypot(w,h)+gap
            yield layout,n,3,w,h,d,z
    elif which=='wrap':
        for n,k in [(3,11),(3,12),(3,13),(3,14),(4,8),(4,9),(4,10),(5,8),(6,7)]:
            for r,aspect,total,h in product((1.25,1.6,1.95),(.82,1.,1.25),(3.95,4.55),(.55,.75)):
                yield 'wrap',n,k,total/n,h,r,r*aspect
        for n,r in product((6,10,14,16),(1.45,2.1,3.,4.)):
            yield 'disc',n,1,1.25,.95,r,r


def stations(c,factor):
    limit=512//c['count']
    k=c['pitch_number'] if c['family']=='contour_toroid' else factor
    return sorted({limit,limit//k*k,limit//(4*k)*4*k,
                   480//c['count'],448//c['count'], 400//c['count']} - {0})


def geometry_cases(run, pars, levels, prefix, counts=None):
    c,factor=config(*pars)
    counts=counts or stations(c,factor)
    levels=list(levels)
    results=[]
    for l in levels:
        r=run(dict(mode='screen',level=l,config=c,counts=counts,factor=factor))
        if 'error' in r:
            return [dict(id=prefix,layout=pars[0],n=c['count'],error=r['error'])]
        results.append(r)
    cases=[]
    for j,st in enumerate(counts):
        vals=[r['cases'][j] for r in results]
        bearing=max(v['bearing'] for v in vals)
        fill=max(v['fill'] for v in vals)
        pack=max(v['pack'] for v in vals)
        local=max(v['beam']+v['attachments'] for v in vals)
        projected=max(v['projected'] for v in vals)
        issues=' | '.join(k for k,fail in [('bearing',bearing>99.75),('fill',fill>.948)] if fail)
        cases.append(dict(id=prefix,layout=pars[0],n=c['count'],pitch=c['pitch_number'],factor=factor,
                          st=st,levels='-'.join(map(str,levels)),bearing=bearing,fill=fill,
                          drive=results[-1]['drive'],peak=max(r['peak'] for r in results),
                          pack=pack,local=local,projected=projected,estimate=pack+local+projected,error=issues))
    return cases


def group(row,pars):
    if pars[0] in ('wrap','disc'):
        return pars[:3]
    return pars[0],pars[1],pars[6]!=0


def search(run,which):
    pars={f'{which}{i:04}':v for i,v in enumerate(proposals(which))}
    save(HERE/f'{which}_parameters.json',pars)
    rows=[]
    for i,(key,p) in enumerate(pars.items()):
        # Coarse screen on one matched longitudinal mesh.
        rows.extend(geometry_cases(run,p,[7],key))
        if i%20==0:
            print(which,i,flush=True)
            save(WORK/f'{which}_partial.json',rows)
    table(HERE/f'{which}_coarse.csv',rows)
    selected={}
    for r in sorted(rows,key=lambda r:r.get('estimate',1e99)):
        if r['error']:continue
        p=pars[r['id']]
        keep=selected.setdefault(group(r,p),set())
        if len(keep)<2:keep.add(r['id'])
    fine=[]
    for name in sorted(set().union(*selected.values())):
        fine.extend(geometry_cases(run,pars[name],LEVELS,name))
    table(HERE/f'{which}_fine.csv',fine)
    for r in sorted([r for r in fine if not r['error']],key=lambda r:r['estimate'])[:12]:
        print(r,pars[r['id']],flush=True)


def request(run,name,st,level=10,fill=None):
    which=name.rstrip('0123456789')
    raw=read(HERE/f'{which}_parameters.json')[name]
    c,factor=config(*raw)
    with (HERE/f'{which}_fine.csv').open() as stream:
        row,=[r for r in csv.DictReader(stream) if r['id']==name and int(r['st'])==st]
    c['fill']=fill or math.ceil((float(row['fill'])+.0007)*1000)/1000
    c=tune_current(run,c,10,factor)
    return dict(mode='full',config=c,factor=factor,stations=st,integrate=True,level=level)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('which',choices=['arrays','wrap','full'])
    p.add_argument('jobs',nargs='*',help='geometry:stations:levels (comma separated)')
    args=p.parse_args()
    with Runner() as run:
        if args.which!='full':
            search(run,args.which)
        for job in args.jobs:
            name,st,levels=job.split(':')
            key=f'{name}n{st}'
            q=request(run,name,int(st))
            for level in map(int,levels.split(',')):
                q['level']=level
                show(key,q,replay(run,key,q))
