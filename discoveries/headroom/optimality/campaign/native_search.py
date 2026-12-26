"""Continuous parameter search, restricted to mirror-symmetric shell stacks.

Keep separate leaderboards for the four-mesh and the two finest mesh tests.
The loss functions select trials only. Feasibility requires independent replays.
"""
import argparse
from math import hypot
from scipy.stats import qmc
from scipy.optimize import differential_evolution
from common import HERE, Runner, LEVELS, read, save, table, replay, show
from stack import assess, request


def search():
    rows = []
    selected = {}
    for label, levels in [('two', (9, 10)), ('four', LEVELS)]:
        best = {}
        cases = [2, 3, 4, 5, 6, 8, 10, 12] if label == 'two' else list(range(7, 17))
        for n in cases:
            def score(x):
                r, w, total, gap, g = x
                h = total/n
                p = [n, round(r, 4), round(w, 4), round(h, 4), round(gap, 4), round(g, 4)]
                row, *_ = assess(*p, levels=levels, polish=True)
                key = f'{label}{len(rows):05}'
                row.update(name=key, meshes=label)
                rows.append(row)
                if not row['issue'] and row['kg'] < best.get(n, (1e25,))[0]:
                    best[n] = row['kg'], key, p
                size = row['kg']/1e6
                return (size + .12*max(row['max_ppm']-197, 0)
                        + .5*max(row['axial_mpa']-99.7, 0)
                        + .4*max(row['shear_mpa']-36.5, 0)
                        + 20*max(0, (n-1)*(h+gap)/2 - 20)
                        + 40*max(0, r+w-19.95)
                        + (10 if 'dimension' in row['issue'] else 0))
            bounds = [(10.5, 19.4), (.22, 1.15), (min(15., 5*n), min(10*n, 42.)),
                      (.002, .9 if n > 5 else 3.5), (.7, 1.3)]
            # Avoid indifferent second-coil scaling for n=2.
            if n == 2:
                bounds[-1] = (1., 1.)
            differential_evolution(score, bounds, seed=482+n, maxiter=24,
                                   popsize=7, tol=.0001, polish=False)
            print(label, n, best.get(n), flush=True)
        for cost, key, p in sorted(best.values())[:3]:
            selected[key] = request(p, levels=levels, polish=True)
        table(HERE/'native_screen.csv', rows)
        save(HERE/'native_cases.json', selected)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('jobs', nargs='*')
    args = p.parse_args()
    if not args.jobs:
        search()
    else:
        with Runner() as run:
            cases = read(HERE/'native_cases.json')
            for name in (cases if args.jobs == ['all'] else args.jobs):
                for level in LEVELS:
                    q = dict(cases[name], level=level)
                    show(name, q, replay(run, name, q))
