"""Test the near-tie around wrap0161 with one drive across levels 7–10."""
from itertools import product
import argparse
import csv
import math

from common import HERE, TARGET, LEVELS, SWEEP, Runner, read, replay, save, show, table
from paths import config


def proposals():
    for minor, w, h, f in product(
        (1.5, 1.55, 1.6, 1.65), (.9875, 1.025, 1.055), (.69, .75), (0., .5, 1.)
    ):
        yield minor, w, h, f


def make(minor, w, h, f):
    c, _ = config('wrap', 4, 8, w, h, minor, minor)
    control = read(SWEEP / 'g2011_128.json')['config']['contour']
    for key, i in [('a', 2), ('c', 1), ('c', 2)]:
        c['contour'][key][i] = f * control[key][i]
    c['major_radius'] -= c['contour']['a'][2]
    return c


def screen(run, c):
    levels = []
    for l in LEVELS:
        r = run(dict(mode='screen', config=c, counts=[128], level=l))
        if 'error' in r:
            return dict(issue=r['error'])
        levels.append(r)
    cases = [r['cases'][0] for r in levels]
    fill = max(q['fill'] for q in cases)
    bearing = max(q['bearing'] for q in cases)
    inv = [1 / r['drive']**2 for r in levels]
    error = (max(inv) - min(inv)) / (max(inv) + min(inv))
    estimate = max(q['pack'] for q in cases) + max(
        q['beam'] + q['attachments'] + q['projected'] for q in cases)
    limits = [('fill', fill > .948), ('bearing', bearing > 99.85)]
    return dict(fill=fill, bearing_mpa=bearing, estimate_kg=estimate,
                screen_ppm=1e6*error, issue='|'.join(k for k, v in limits if v))


def tune(run, row, c):
    c['fill'] = max(.05, math.ceil(10000 * (.001 + row['fill'] * .84 / .85)) / 10000)
    values = [run(dict(config=c, level=l, mode='energy'))['kwh'] for l in LEVELS]
    c['current'] = round(c['current'] * math.sqrt(2 * TARGET / (min(values) + max(values))), 5)
    row['drive'] = c['current']
    row['installed_fill'] = c['fill']
    err = (max(values) - min(values)) / (max(values) + min(values))
    row['matrix_ppm'] = 1e6*err
    if err > .0001999:
        row['issue'] = 'energy'
        return None
    return dict(mode='full', config=c, stations=128, level=10, integrate=True)


def search(run):
    rows = []
    for i, p in enumerate(proposals()):
        rows.append(dict(name=f'W{i:03}', minor=p[0], w=p[1], h=p[2], shape=p[3],
                         **screen(run, make(*p))))
        if i % 10 == 0:
            print('screen', i, flush=True)
    selected = {}
    for row in sorted(rows, key=lambda r: r.get('estimate_kg', math.inf)):
        if row['issue']:
            continue
        params = [row[k] for k in ('minor', 'w', 'h', 'shape')]
        q = tune(run, row, make(*params))
        print(row, flush=True)
        if q is not None:
            selected[row['name']] = q
        if len(selected) == 4:
            break
    table(HERE / 'wrap_refined.csv', rows)
    save(HERE / 'wrap_cases.json', selected)


def recovered():
    """Restore the three already energy-matched requests while the screen finishes."""
    cases = {}
    with (HERE / 'wrap_partial.csv').open() as f:
        for row in csv.DictReader(f):
            if row['issue']:
                continue
            c = make(*(float(row[k]) for k in ('minor','w','h','shape')))
            c.update(current=float(row['drive']),fill=float(row['installed_fill']))
            cases[row['name']] = dict(mode='full',config=c,stations=128,level=10,integrate=True)
    return cases


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('jobs', nargs='*')
    args = ap.parse_args()
    with Runner() as run:
        if not args.jobs:
            search(run)
        for job in args.jobs:
            name, levels = job.split(':')
            for level in map(int, levels.split(',')):
                file = HERE / 'wrap_cases.json'
                cases = read(file) if file.exists() else recovered()
                if file.exists() and name in recovered():
                    assert cases[name] == recovered()[name]
                q = dict(cases[name], level=level)
                show(name, q, replay(run, name, q))
