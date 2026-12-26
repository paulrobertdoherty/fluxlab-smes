"""Check common thicknesses under multiple loads. Never credit an off-target mesh."""
import copy
import csv
import math
from collections import defaultdict

from common import HERE, WORK, TARGET, LEVELS, Runner, read, save, table, replay, show
from pilot import tune_current


def scale(c, k):
    v=copy.deepcopy(c)
    v['current']*=k
    for p in v['poses']:
        p['current']*=k
    return v


def conduct(run, c, level):
    return run(dict(config=c,level=level,mode='full',integrate=False))


def constraints(r):
    return max(max(l['utilization'], l['compression_utilization'], l['buckling_utilization'],
                   l['strain']/.0025) for l in r['loads'])


def refine(run, name, c):
    row=dict(name=name,count=c['count'])
    c = tune_current(run,c,10)
    for p in c['poses']:
        p.update(band=.3,former=1.)
    # Re-check the level-10 allowed domain even for screens that were pessimistic.
    last = conduct(run,c,10)
    if 'error' in last:
        return dict(row,issues=last['error']),None
    row.update(bearing10=last['bearing_mpa'],buckling10=max(l['buckling_utilization'] for l in last['loads']))
    if row['bearing10']>100 or row['buckling10']>1:
        return dict(row,issues='bearing or buckling at maximum former'),None
    rr = [conduct(run,c,l) for l in [5,7,8,9]]+[last]
    energies = [r['energy_kwh'] for r in rr[1:]]
    d = (max(energies)-min(energies))/(max(energies)+min(energies))
    row['minimax_ppm']=d*1e6
    # Center the band if jointly possible. Otherwise score at level 10 alone.
    k=math.sqrt(2*TARGET/(max(energies)+min(energies))) if d<.0002 else 1.
    c=scale(c,k)
    # Thin carbon band and titanium pressure/axial buckling floors. Increase
    # gauges below for combined strength, strain and Euler as necessary.
    for i,p in enumerate(c['poses']):
        r=p['radius']
        h=p['height']
        ls=[v['loads'][i] for v in rr]
        fout=max(l['outward_n'] for l in ls)*k**2
        pin=max(l['inward_n'] for l in ls)*k**2/(math.tau*r*h)
        axial=max(l['axial_compression_n'] for l in ls)*k**2
        p['band']=min(1.,max(.0002,1.02*1.25*fout/(math.tau*h*1312e6)))
        wall=r*(1.5*1.25*pin*4*(1-.31**2)/(.25*107e9))**(1/3)
        ax=math.sqrt(1.5*1.25*axial*math.sqrt(3*(1-.31**2))/(.25*107e9*math.tau))
        p['former']=min(1.,max(.0002,1.02*wall,1.04*ax))
    for trial in range(5):
        rr=[conduct(run,c,l) for l in [5,*LEVELS]]
        if any('error' in r for r in rr):
            return dict(row,issues='wall geometry'),None
        for i,p in enumerate(c['poses']):
            ls=[r['loads'][i] for r in rr]
            ratio=max(max(l['utilization'],l['compression_utilization'],l['buckling_utilization']) for l in ls)
            if (ratio>1 and p['former']<1 and max(r['bearing_mpa'] for r in rr)<100 and trial<4):
                p['former']=min(1.,p['former']*max(1.08,1.015*math.sqrt(ratio)))
            else:
                continue
            break
        else:
            break
    row.update(kg=rr[-1]['mass_kg'],worst_util=max(map(constraints,rr)),
               margin=min(r['current_margin'] for r in rr),diameter=rr[-1]['diameter'])
    failures=set(x for r in rr for x in r['violations'])
    if row['margin']<.15: failures.add('margin')
    row['issues']=' | '.join(sorted(failures))
    return row, c


def main(run):
    rec=read(WORK/'axial_screen.json')
    candidates={}
    rows=[]
    with (HERE/'axial_screen.csv').open() as f:
        for line in csv.DictReader(f):
            name=line['name']
            if 'config' not in rec[name] or float(line['bearing'])>106:
                continue
            row, c=refine(run,name,rec[name]['config'])
            row['family']=line['family']
            rows.append(row)
            if c is not None and not row['issues']:
                candidates[name]=c
    table(HERE/'axial_refined.csv',rows)
    save(WORK/'axial_refined.json',candidates)
    for group in ('graded','uniform','opposed','single'):
        good=sorted((r for r in rows if r['name'] in candidates and r['family']==group), key=lambda x:x['kg'])
        print(group,len(good),sum(r['minimax_ppm']<=200 for r in good),flush=True)
        chosen=good[:2]+[r for r in good[2:] if r['minimax_ppm']<200][:1]
        for row in chosen:
            name=row['name']
            for level in (5,*LEVELS):
                q=dict(level=level,config=candidates[name],mode='full',integrate=True)
                show(name,q,replay(run,name,q))


if __name__=='__main__':
    with Runner() as run:
        main(run)
