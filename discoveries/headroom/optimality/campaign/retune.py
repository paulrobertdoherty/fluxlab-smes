"""Reuse each full four-level solve with only the decoupled conductor fraction changed."""
import json
import math
from common import HERE,SWEEP,CONTROLS,LEVELS,read,table,save,TARGET
from work_bound import raw


def retune(name):
    q=read(SWEEP/f'{name}.json')
    c=q['config']
    f0=c['fill']
    results=[]
    for l in LEVELS:
        record=raw(name,l)
        assert dict(q,level=l)==record['request']
        r=record['result']
        assert r['feasible'] and abs(r['energy_kwh']/TARGET-1)<=.0002
        results.append(r)
    fill=math.ceil(10000*max(f0*(1-r['current_margin'])/.85 for r in results))/10000
    assert c['coupling']=='decoupled' and c['sc']['id']=='nb3sn'
    assert .05<=fill<=.95 and fill<f0
    c['fill']=fill
    save(HERE/f'{name}_fill.json',q)
    for r in results:
        volume=r['mass']['conductor']/(c['sc']['density']*f0)
        margin=1-(1-r['current_margin'])*f0/fill
        kg=r['mass_kg']+(fill-f0)*7000*volume
        assert margin>=.15
        yield dict(name=name,level=r['level'],current=c['current'],fill=fill,
            energy_kwh=r['energy_kwh'],mass_kg=kg,conductor_kg=8500*fill*volume,
            matrix_kg=1500*(1-fill)*volume,margin=margin,
            diameter_m=r['diameter'],height_m=r['height'],stray_mt=r['stray_mt'],
            wh_kg=r['energy_kwh']*1000/kg,excess_at20_kg=kg-r['energy_kwh']*50)


if __name__=='__main__':
    table(HERE/'retuned.csv',(row for name in CONTROLS for row in retune(name)))
