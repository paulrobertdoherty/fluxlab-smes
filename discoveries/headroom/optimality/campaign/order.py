"""Representation test. Reverse both a path parameter and its current.

The physical paths and the direction of circulation stay fixed. The local
tripod elimination order can change. Do not count these as new windings.
"""
import argparse
import math
from common import HERE, WORK, Runner, read, save, show, table, replay, base, loop
from pilot import tune_current


def reverse(q, flips):
    for p, path, flip in zip(q['config']['poses'], q['config']['curves'], flips):
        if flip:
            p['reverse'] = True
            path['v'] = [[-a for a in row] for row in path['v']]
    return q


def variant(key):
    path, change = key.split('-')
    q = read(HERE/f'{path}.json')
    q.pop('ring', None)
    n = q['config']['count']
    if change == 'rev':
        reverse(q, [True]*n)
    elif change != 'orig':
        raise ValueError(key)
    q.update(lp_steps=150000)
    return q


def run_order(run, key, multiples):
    if '-' in key:
        q = variant(key)
    else:
        q = read(HERE/'order_cases.json')[key]
    for mult in multiples:
        name = key + '_x' + str(mult)
        q.update(segments=q['stations']*mult)
        show(name, q, replay(run, name, q))


def optimize():
    from round_screen import case, local
    from axis_model import magnet
    from scipy.optimize import minimize
    import numpy as np
    seeds = read(HERE/'round_choices.json')
    trials = []
    selected = {}
    for label, (_, start, _) in seeds.items():
        n = len(start['z'])
        st = start['st']
        def evaluate(x):
            w, h, gap, grade = map(float, x)
            r = 19.96 - math.hypot(w,h)/2
            c = case(n, w, h, gap, r=r, grade=grade, st=st,
                     middle=start['drives'][1] if n >= 5 else 1.)
            c['reversed'] = [True]*n
            results = [local(c, k) for k in [2, 4]]
            line = results[0]
            row = dict(seed=label, w=w, h=h, gap=gap, grade=grade, r=r,
                       fill=line['fill'], bearing_mpa=line['bearing'], issue=line['error'])
            trials.append(row)
            if line['error']:
                return 3e6+10000*line['bearing']+1e6*line['fill']
            worst = max(s['kg'] for s in results)
            row.update(kg2=results[0]['kg'], kg4=results[1]['kg'])
            if label not in selected or worst < selected[label][0]:
                selected[label] = worst, c, line['fill']
            return worst

        w, h = start['w'], start['h']
        x0 = [w, h, start['z'][1]-start['z'][0]-math.hypot(w, h), start['drives'][0]]
        minimize(evaluate, x0, method='Nelder-Mead',
                 bounds=[(3.1/n, 5.8/n), (.36, 1.3), (.01, 1.3), (.62, 1.16)],
                 options={'maxiter': 120, 'xatol': 1e-5, 'fatol': 2.})
        print(label, selected[label], flush=True)
    table(HERE/'order_search.csv', trials)
    candidates = {}
    for key, (cost, c, fill) in sorted(selected.items(), key=lambda item: item[1][0]):
        n = len(c['z'])
        currents = magnet(c)[1].reshape(n, 4).sum(1)
        cfg = base(family='curve_3d', count=n, curves=[loop(z, c['r']) for z in c['z']],
                   build=c['w'], height=c['h'], fill=math.ceil(fill*10000)/10000,
                   current=round(currents.max()/1000, 5), connection='independent',
                   poses=[dict(current=round(1.00004*a/1000, 5)) for a in currents])
        q = dict(config=cfg, factor={3:5, 4:8, 5:6}[n], stations=c['st'],
                 level=10, integrate=True, mode='full', lp_steps=150000)
        candidates['order'+key] = reverse(q, c['reversed'])
    save(HERE/'order_cases.json', candidates)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('jobs', nargs='*')
    args = p.parse_args()
    if not args.jobs:
        optimize()
    else:
        with Runner() as run:
            for spec in args.jobs:
                key, multiples = spec.split(':')
                run_order(run, key, map(int, multiples.split(',')))
