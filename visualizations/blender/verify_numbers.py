"""Independent checks for displayed labels, roundoff and screen versus full-solve comparisons."""
import json,math
from extract_data import C,ROOT,H,sha,check,load
from collections import Counter

def verify(data):
    t=data['tables']
    r=data['results']
    for result in r.values():
        assert sha(ROOT/result['file'])==result['sha256']
    for name in ['mesh','support','pitch']:
        for v in t[name]:
            check(1000*float(v['energy_kwh'])/float(v['mass_kg']),v['wh_kg'])
    for v in t['screen']:
        assert int(v['bundles'])*int(v['stations_per_bundle'])==int(v['stations_total'])
    assert Counter(v['level'] for v in t['screen'])=={'7':894,'8':52,'9':52,'10':178}
    assert len([v for v in t['screen'] if v['level']=='7' and v['screen_pass']=='True'])==477
    for sid,g,expected in [('468','0',[89.9,109.3,101.4,94.0]),('480','6',[88.,80.8,99.,92.3]),('512','61',[77.4,71.1,81.7,75.9])]:
        rows=[v for v in t['screen'] if v['stations_total']==sid and v['geometry']==g]
        assert len(rows)==4
        for v in rows: check(v['bearing_mpa'],expected[int(v['level'])-7],.05)
    for key,values in {'g6':(17.73,36.68,2069.2,15.34,92.3,22.6,.361,723.8,458.2,458.0,429.2,39.84),
                       'g61':(17.60,36.68,2084.4,14.74,75.9,20.5,.431,559.3,458.9,533.2,533.1,39.84)}.items():
        f=r[key]
        actual=[f['wh_kg'],f['energy_kwh']/1000,f['mass_kg']/1000,f['peak_t'],f['bearing'],100*f['current_margin'],f['crushing_ratio'],
              *(f['mass'][k]/1000 for k in ('conductor','winding_matrix','reinforcement','supports')),f['diameter']]
        for x,y,n in zip(actual,values,[2,2,1,2,1,1,3,1,1,1,1,2]): check(x,y,.5*10**-n)
        source=load(ROOT/f['file'])
        assert list(f['counts'].values())==([480,12932,8671] if key=='g6' else [512,15742,12671])
        cfg=load(H/'independent_supports'/('study_480.json' if key=='g6' else 'study_512.json'))['config']
        check(cfg['sc']['bc2']*(1-(4.2/cfg['sc']['tc'])**2),26.1,.05)
        check((4420/552)/(1570/1312),6.7,.05)
        for role,sgn in [('compression strut','compression'),('tension tie','tension')]:
            moment=sum(m['stress_pa']*math.pi*m['outer']**2*m['height'] for m in source['structures'] if m['kind']==role)
            check(moment,source[sgn+'_virial_j'])
        check(source['virial_j'],source['tension_virial_j']+source['compression_virial_j'])
    check(r['10']['stray_mt'],.069,.0005)
    check(r['07']['crushing_ratio'],.0014,.00005)
    check(r['02']['wh_kg'],10.47,.005)
    check(100*load(ROOT/r['02']['file'])['packs'][0]['former'],42.6,.05)
    check(r['06']['energy_kwh'],r['match']['energy_kwh'])
    check((1-r['match']['mass_kg']/r['06']['mass_kg'])*100,50.4,.05)
    check((r['six']['mass_kg']-r['ten']['mass_kg'])/1000,527.2,.05)
    check((r['six']['mass_kg']-r['g6']['mass_kg'])/1000,583.6,.05)
    v=next(v for v in t['support'] if v['design']=='g6' and v['level']=='10' and v['total_stations']=='360')
    check((float(v['mass_kg'])-r['g6']['mass_kg'])/1000,106.8,.05)
    pitch=t['pitch']
    check((float(pitch[2]['compression_strut_kg'])-float(pitch[0]['compression_strut_kg']))/1000,52.8,.05)
    check(pitch[2]['peak_t'],13.35,.005)
    check(pitch[0]['peak_t'],13.60,.005)
    check(t['tubes'][-2]['saved_kg'],41800,50)
    for v in t['limits']:
        check(float(v['tension_force_length_j'])-float(v['compression_force_length_j']),v['virial_j'])
        check(float(v['assembly_kg'])-float(v['energy_j'])/72000,v['cut_needed_for_20_wh_kg'])
    print('Checks passed for the campaign, both finalists, pitch, screen gates, component budgets and force-length sums.')

if __name__=='__main__': verify(load(C/'summary_data.json'))
