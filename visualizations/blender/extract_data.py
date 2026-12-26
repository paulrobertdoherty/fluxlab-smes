"""Build the audit ledger and integrate field lines without changing the solver."""
from package_inputs import read_bytes
import csv, hashlib, json, math, subprocess, re
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
D = ROOT / "discoveries"
H = D / "headroom"
C = BASE / "cache"
C.mkdir(exist_ok=True)
load = lambda f: json.loads(read_bytes(f))
sha = lambda f: hashlib.sha256(read_bytes(f)).hexdigest()

def check(a,b,tol=1e-6):
    assert math.isclose(float(a),float(b),abs_tol=tol,rel_tol=1e-8), (a,b)

def check_metrics(r,row):
    for k in ('wh_kg','energy_kwh','peak_t','mass_kg','current_margin','diameter','stray_mt','field_residual','virial_residual'):
        if k in row and row[k]!='':
            check(r[k],row[k])

def traces(r):
    # Link the unmodified release library. Each winding uses four subfilaments.
    deps=ROOT/'target/release/deps'
    exe=C/'trace'
    for lib in sorted(deps.glob('libserde_json-*.rlib')):
        run=subprocess.run(['rustc','--edition=2021','-O',str(BASE/'field.rs'),'-L',f'dependency={deps}',
             '--extern',f'fluxlab={deps}/libfluxlab.rlib','--extern',f'serde_json={lib}','-o',exe],capture_output=True)
        if not run.returncode: break
    else: raise RuntimeError(run.stderr.decode())
    data=subprocess.check_output([exe],input=json.dumps(r['packs']).encode())
    lines=json.loads(data)
    assert len(lines)==42 and all(len(l)>10 and all(math.isfinite(p[3]) and p[3]>0 for p in l) for l in lines)
    (C/'flux.json').write_bytes(data)
    print('Flux samples',sum(map(len,lines)),max(p[3] for l in lines for p in l))

def main():
    report=(D/'REPORT.md').read_text()
    counts=[(name,int(a.replace(',','')),int(b.replace(',',''))) for name,a,b in
            re.findall(r'^\| ([^|*]+) \| ([\d,]+) \| ([\d,]+) \|$',report,re.M)][:9]
    assert (sum(r[1] for r in counts),sum(r[2] for r in counts))==(135400,51378)
    records={a['file'][:2]:a for a in load(D/'archives/verified_selections.json').values()}
    assert len(records)==16
    files={}
    for k,r in records.items():
        f=D/r['file']
        assert sha(f)==r['config_sha256'] and r['feasible'] and r['mesh_7']['feasible']
        assert not r['violations'] and not r['mesh_7']['violations'] and load(f)['family']==r['family']
        check(1000*r['energy_kwh']/r['mass_kg'],r['wh_kg'])
        out=C/f'{k}.json'
        if not out.exists():
            print('Replaying',f.name,flush=True)
            data=subprocess.check_output([ROOT/'bin/fluxlab-linux-x86_64','evaluate',f])
            check_metrics(json.loads(data),r)
            out.write_bytes(data)
        files[k]=out
    files.update({key:ROOT/'target'/f'{p}.json' for key,p in dict(
        g6='support/g6_160_10',g61='support/g61_128_10',ten='pitch/extra_25_10',
        six='headroom/margin-10',match='headroom/match06-std',std='headroom/solenoid-std',
        fail='headroom/solenoid-10').items()})
    paths=dict(mesh='mesh_checks',pitch='variable_pitch/evaluations',beam='variable_pitch/beam_spacing',
               tubes='variable_pitch/tube_sensitivity',support='independent_supports/evaluations',
               screen='independent_supports/screening',timeline='progress/milestones',
               limits='progress/mass_limits',current='progress/current_limits')
    tables={k:list(csv.DictReader((H/(p+'.csv')).read_text().splitlines())) for k,p in paths.items()}
    rows=tables['timeline']
    assert len(rows)==8 and len([v for v in tables['screen'] if v['level']=='7'])==894
    assert '9.390' in (ROOT/'ENERGY_DENSITY_HEADROOM_ANALYSIS.txt').read_text()
    check(rows[2]['energy_kwh'],float(rows[1]['energy_kwh'])*.85**2)
    for row,w in zip(rows,[1.65,6.50,9.39,13.11,13.82,17.26,17.73,17.60]):
        check(row['wh_kg'],w,.005)
    meta={}
    for key,f in files.items():
        r=load(f)
        check(sum(r['mass'].values()),r['mass_kg'])
        check(r['energy_kwh']*1000/r['mass_kg'],r['wh_kg'])
        assert r['mass']['auxiliary']==0 and r['feasible']==(key!='fail')
        if key in records: check_metrics(r,records[key])
        if key in ('match','six','ten','g6','g61','06'):
            idx={'match':3,'six':4,'ten':5,'g6':6,'g61':7,'06':1}[key]
            check_metrics(r,rows[idx])
            if idx>=3:
                for name,source in zip(('conductor','matrix','carbon','titanium'),('conductor','winding_matrix','reinforcement','supports')):
                    check(rows[idx][name+'_kg'],r['mass'][source])
        if key in ('std','fail','match','six'):
            case=dict(std='original_02',fail='original_02',six='nb3sn_margin',match='nb3sn_match_06')[key]
            row=next(v for v in tables['mesh'] if v['case']==case and int(v['level'])==r['level'] and v['mode']==('production' if key in ('std','match') else 'fixed'))
            check_metrics(r,row)
            if key=='fail':
                check(r['loads'][0]['buckling_utilization'],110.5,.05)
                check(r['loads'][0]['inward_n']/1e6,664,.5)
        roles={k:[m for m in r['structures'] if m['kind']==k] for k in ('winding beam','compression strut','tension tie')}
        n=len(roles['winding beam'])
        omitted=sum(m['mass'] for m in r['structures'] if m['link'] and m['outer']<.002)
        assert omitted<.005*r['mass_kg']
        rec={k:r[k] for k in ('wh_kg','mass','mass_kg','energy_kwh','diameter','height','peak_t','current_margin','stray_mt','level','crushing_ratio','feasible','violations')}
        rec.update(file=str(f.relative_to(ROOT)),sha256=sha(f),counts={k:len(t) for k,t in roles.items()},omitted_kg=omitted)
        if key in ('six','ten','g6','g61'):
            row=next(v for v in tables['support'] if int(v['total_stations'])==n and v['level']=='10' and v['source']=='full')
            check_metrics(r,row)
            limit=next(v for v in tables['limits'] if int(v['stations'])==n)
            current=next(v for v in tables['current'] if int(v['stations'])==n)
            check(current['bearing_mpa'],row['bearing_mpa'])
            check(limit['cut_needed_for_20_wh_kg'],r['mass_kg']-r['energy_kwh']*50)
            check(limit['compression_over_energy'],r['crushing_ratio'])
            check(limit['magnetic_pressure_scale_mpa'],r['peak_t']**2/(.8*math.pi))
            for name,members in zip(('beams','struts','ties'),roles.values()):
                check(row[name+'_kg'],sum(m['mass'] for m in members))
            if key.startswith('g'):
                study=load(H/f'independent_supports/study_{n}.json')
                cfg=study['config']
                assert len(r['paths'])==cfg['count'] and all(len(p)==1281 for p in r['paths'])
                assert n==cfg['count']*study['counts'][0]
                for pack in r['packs']:
                    for k in ('current','build','height','turns'): check(pack[k],cfg[k])
                bearing=max((l['strain']-cfg['strand_thickness']/(2*p['bend_radius']-math.hypot(p['build'],p['height'])))*cfg['sc']['transverseYoung']/1e6 for p,l in zip(r['packs'],r['loads']))
                check(bearing,row['bearing_mpa'])
                rec['bearing']=bearing
                rec['fill']=cfg['fill']
                screen=[float(v['bearing_mpa']) for v in tables['screen'] if v['geometry']==key[1:] and int(v['stations_total'])==n]
                assert len(screen)==4
                rec['screen']=max(screen)
                check(max(screen),99 if n==480 else 81.7,.05)
                print(key,rec,flush=True)
                if n==480: traces(r)
        meta[key]=rec
    tables['campaign']=counts
    ledger=dict(results=meta,records=records,tables=tables)
    from verify_numbers import verify
    verify(ledger)
    tmp=C/'summary.tmp'
    tmp.write_text(json.dumps(ledger,ensure_ascii=False,indent=1))
    tmp.replace(C/'summary_data.json')
    print('Checked',len(files),'result sets and',sum(map(len,tables.values())),'table rows')

if __name__=='__main__': main()
