"""Build a compact reproducible ledger of full O1/O2 evaluations.

The raw solver records (including draws and failed solves) live under target.
The input archive here keeps the complete requests, even for failed iterations.
"""
import argparse
from collections import Counter
import csv
import json
import math
import subprocess

from common import (CONTROLS, HERE, WORK, ROOT, LEVELS, TARGET, Runner,
                    read, save, table, replay, show)
from work_bound import raw

REVISION = '9767fa78ff2056ded973283b2684d145ac3fee04'
PATHS = ('curve_3d', 'contour_toroid')


def bearing(q, r):
    if 'bearing_mpa' in r:
        return r['bearing_mpa']
    c = q['config']
    assert c['family'] in PATHS
    return max((a['strain'] - c['strand_thickness'] /
                (2*b['bend_radius'] - math.hypot(b['build'], b['height']))) *
               c['sc']['transverseYoung']/1e6
               for a,b in zip(r['loads'], r['packs']))


def summarize(name, q, r):
    c = q['config']
    level = q['level']
    mode = 'O2' if 'ring' in q else 'O1'
    assert c['coupling'] == 'decoupled' and c['auxiliary_mass'] == 0.
    assert c['sc']['id'] == 'nb3sn' and c['sc']['temperature'] == 4.2
    assert c['support']['id'] == 'titanium' and c['reinforcement']['id'] == 'carbon'
    assert c['concentration'] == 1.25 and c['safety'] == 1.5
    row = dict(name=name, scenario=mode, family=c['family'], level=level,
               factor=q.get('factor',1), fill=c['fill'], circuit=c['connection'])
    if 'error' in r:
        return dict(row, eligible=0, issues=r['error'])
    assert q.get('integrate') and q['mode'] in ('clp','full')
    assert level == r['level'] and r['mass']['auxiliary'] == 0
    mass = r['mass_kg']
    energy = r['energy_kwh']
    assert math.isclose(sum(r['mass'].values()), mass, rel_tol=1e-10)
    assert math.isclose(r['wh_kg'], energy*1000/mass, rel_tol=1e-10)
    assert math.isclose(r['virial_j'], r['tension_virial_j']+r['compression_virial_j'],
                        abs_tol=1e-6, rel_tol=1e-12)
    assert math.isclose(r['virial_residual'], abs(r['virial_j']/r['energy_j']-1), abs_tol=1e-12)
    pressures = bearing(q, r)
    path = c['family'] in PATHS
    shell = not path
    count = len(r['packs'])
    equilibrium = max(a['equilibrium_residual'] for a in r['loads'])
    strain = r['strain']
    utilisations = [max(a[k] for a in r['loads']) for k in
                    ['utilization','compression_utilization','buckling_utilization']]
    beams = [b for b in r['structures'] if b['kind'] == 'winding beam']
    stations = len(beams)//count
    length = math.fsum(math.dist(a,b) for p in r['packs'] for a,b in
                      zip(p['path'],p['path'][1:] + p['path'][:1])) if path else 0.
    if path:
        assert stations*count == len(beams) <= 512 and stations >= 12
    drift = (energy/TARGET-1)*1e6
    issues = list(r['violations'])
    for key, passed in [
        ('solver', r['feasible'] and r['mechanical_supported']),
        ('band', abs(drift)<=200), ('diameter', r['diameter']<=40),
        ('current', r['current_margin']>=.15), ('bearing', pressures<=100),
        ('strain', strain<=.0025), ('members', max(utilisations)<=1+1e-10),
        ('force', shell or equilibrium<=1e-6), ('virial', r['virial_residual']<=.12),
        ('field', r['field_residual'] is not None and r['field_residual']<=.10),
        ('finite', all(math.isfinite(x) and x>0 for x in [mass,energy,r['peak_t']]))]:
        if not passed:
            issues.append(key)
    row.update(load_model=r['model'], hardware='installed' if shell or mode=='O2' else 'resized',
               packs=count, stations_per_pack=stations or '',
               mean_spacing_m=length/len(beams) if beams else '',
               segments_per_cell=(r['mesh_cells']//(4*count) if path else ''),
               mesh_cells=r['mesh_cells'], lp_steps=(q.get('lp_steps',25000)
               if mode=='O1' and path and q.get('stations',128)>0 else ''),
               eligible=int(not issues), energy_kwh=energy, offset_ppm=drift,
               mass_kg=mass, wh_kg=r['wh_kg'], excess_at20_kg=mass-energy*50,
               **{k+'_kg':v for k,v in r['mass'].items()},
               beam_kg=math.fsum(b['mass'] for b in beams),
               diameter_m=r['diameter'], height_m=r['height'], stray_35m_mT=r['stray_mt'],
               peak_T=r['peak_t'], margin=r['current_margin'], bearing_MPa=pressures,
               strain=strain, utilization=utilisations[0], compression_use=utilisations[1],
               buckling_use=utilisations[2], equilibrium=equilibrium if path else '',
               field_error=r['field_residual'], virial_error=r['virial_residual'],
               tension_J=r['tension_virial_j'], compression_J=r['compression_virial_j'],
               issues=' | '.join(issues))
    return row


def keys():
    for name in CONTROLS:
        for level in LEVELS:
            yield name,level
    for file in sorted((WORK/'raw').glob('*.json')):
        name, level = file.stem.rsplit('_',1)
        if name not in CONTROLS:
            yield name,int(level)


def archive():
    results = []
    requests = {}
    configs = {}
    settings = {}
    for name, level in keys():
        item = raw(name, level)
        q = dict(item['request'])
        assert q['level'] == level
        r = summarize(name, q, item['result'])
        results.append(r)
        c = q.pop('config')
        key = json.dumps(c, sort_keys=True, separators=(',',':'))
        if key not in configs:
            configs[key] = f'c{len(configs):03}'
            settings[configs[key]] = c
        r['configuration'] = configs[key]
        requests[f'{name}_{level}'] = dict(config_id=configs[key], **q)
    saved = dict(revision=REVISION, version='0.2.0', domain='DOMAIN.md',
                 configurations=settings, requests=requests)
    if (HERE/'requests.json').exists():
        old = read(HERE/'requests.json')
        assert set(old['requests']).issubset(requests), 'Restore any missing local records first'
        for key in old['requests']:
            assert unpack(old,key) == unpack(saved,key), key
    save(HERE/'requests.json', saved)
    table(HERE/'evaluations.csv', results)
    print(len(settings), 'configurations', len(results), 'evaluations')
    print(Counter((r['scenario'],r['family'],r['eligible']) for r in results))
    for family in ['contour_toroid','curve_3d','freeform']:
        for mode in ('O1','O2'):
            group = [r for r in results if r['scenario']==mode and r['family']==family
                     and r['eligible'] and r['level']==10]
            if group:
                print(mode, family, sorted([(round(r['wh_kg'],6), r['name']) for r in group],
                                            reverse=True)[:6])


def unpack(manifest, key):
    q = dict(manifest['requests'][key])
    q['config'] = manifest['configurations'][q.pop('config_id')]
    return q


def run_selected(names):
    manifest = read(HERE/'requests.json')
    with Runner() as run:
        found = set()
        for key in manifest['requests']:
            name, level = key.rsplit('_',1)
            if 'all' not in names and name not in names and key not in names:
                continue
            found.update([name, key, 'all'])
            q = unpack(manifest, key)
            if name in CONTROLS:
                # Match the old driver and its exact request schema. If its
                # raw file exists, reuse it without changing the control.
                try:
                    item = raw(name, int(level))
                except FileNotFoundError:
                    p = ROOT/'target/support/study'
                    data = subprocess.check_output([p], input=(json.dumps(q)+'\n').encode())
                    r = json.loads(data)
                    item = dict(request=q, result=r)
                    save(WORK/'raw'/f'{key}.json',item)
                assert item['request']==q
                r = item['result']
            else:
                r = replay(run, name, q)
            row = summarize(name, q, r)
            print(key, row.get('wh_kg'), row['issues'], flush=True)
        assert not set(names)-found, 'Unknown record'


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('replay', nargs='*', help='case names, name_level keys or all')
    args = p.parse_args()
    if args.replay:
        run_selected(args.replay)
    else:
        archive()
