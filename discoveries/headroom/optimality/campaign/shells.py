"""Independent family seeds. Shell screening uses exact matrix scaling, then inner sizing."""
import argparse
from itertools import product
import math
import random

from common import HERE, WORK, TARGET, Runner, base, axial, save, table, read


def proposals(which):
    rng = random.Random(71442)
    if which == 'axial':
        for n,r,w,h,gap,grade in product((1,2,3,4), (13.,16.,18.), (.6,1.,1.5), (4.,6.,8.,10.), (.08,2.), (1.,.82)):
            if n == 1 and (gap != .08 or grade != 1):
                continue
            yield ('single' if n==1 else 'uniform' if grade==1 else 'graded'), axial(
                r, [(w,h, grade if i==0 else 1.) for i in range(n)],gap)
        for n,r,w,h,gap,ratio in product((2,3),(12.,16.,18.),(.85,1.55),(4.,8.),(.1,4.),(.2,1.)):
            yield 'opposed', axial(r, [(w,h, -ratio if i%2 else 1.) for i in range(n)],gap)
        for n in (2,3,4):
            for _ in range(300):
                r = rng.uniform(14,19.2)
                h = rng.uniform(9/n, min(10,24/n))
                w = rng.uniform(.38, min(1.55,19.9-r))
                outer = (w, h, 1.)
                inner = (min(w*rng.uniform(.85,1.6),2), min(10,h*rng.uniform(.75,1.4)), rng.uniform(.48,1.28))
                packs = [outer] + [inner]*(n-2) + [outer] if n>=3 else [outer,inner]
                yield 'graded', axial(r,packs,rng.uniform(.02,4))
    if which == 'toroid':
        for n,r,w,h in product((4,6,8,10,12,16), (1.,2.,3.,4.), (.5,1.2,1.85), (.6,2.,5.)):
            yield 'modules', base(family='toroidal',count=n,radius=r,major_radius=19.4-r-w,build=w,height=h)
        for n,k,r,w,h in product((2,3,4,6,8),(1,4,8,12,16),(1.2,2.4,4.),(.65,1.25),(.6,1.15)):
            yield 'helical',base(family='helical', count=n, radius=r, pitch_number=k,
                                major_radius=19.-r-math.hypot(w,h)/2,build=w,height=h)


def screen(run, which):
    rows = []
    rec = {}
    for i,(family,c) in enumerate(proposals(which)):
        name = f'{family}{i:04}'
        q = dict(config=c,level=5 if which=='axial' else 2,mode='size')
        r=run(q)
        rec[name]=r
        row=dict(name=name, family=family, level=q['level'], count=c['count'], pitch=c['pitch_number'])
        if 'error' in r:
            row['issues']=r['error']
        else:
            failed=[k for k,v in [('diameter',r['diameter']>40),('fill',r['required_fill']>.95),
                ('strength/strain',r['util']>1),('bearing',r['bearing']>100),
                ('virial',r['virial']>.12)] if v]
            issues = [v for v in r['violations'] if v!='Engineering critical current exceeded']
            row.update({k:v for k,v in r.items() if k not in ('config','violations')})
            row['issues']=' | '.join(issues+failed)
        rows.append(row)
        if i%100==0: print(name,flush=True)
    table(HERE/f'{which}_screen.csv',rows)
    save(WORK/f'{which}_screen.json',rec)
    for family in sorted({r['family'] for r in rows}):
        good=[r for r in rows if r['family']==family and not r['issues']]
        print(family,len(good),sorted(good,key=lambda x:x['kg'])[:2],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('which',choices=['axial','toroid'])
    args=parser.parse_args()
    with Runner() as run:
        screen(run,args.which)
