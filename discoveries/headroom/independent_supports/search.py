"""Screen approximations by geometry and then re-evaluate selected trusses."""
from copy import deepcopy
import json
import math
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
work = here.parents[2] / 'target/support'
previous = here.parent / 'variable_pitch/ten_turns.json'
base = json.loads(previous.read_text())
six = json.loads((here.parent / 'nb3sn_margin.json').read_text())


def design(bundles, pitch, width, height, r, z=None, a=0, b=0):
    c = deepcopy(base)
    c.update(count=bundles, pitch_number=pitch, build=width, height=height,
             major_radius=round(19.92 - r - .011 - math.hypot(width, height) / 2, 5))
    c['contour']['a'][0] = r
    c['contour']['c'][0] = z or r
    c['contour']['alpha'] = [round(a / pitch, 6), round(b / (2*pitch), 6), 0.]
    return c


def geometries():
    yield base
    yield six
    for m, widths, pitches in [
        (3, [(1.31, .85), (1.38, .68), (1.24, .74)], [8, 10, 12, 14]),
        (2, [(1.65, 1.), (1.8, .83)], [13, 16, 18]),
        (4, [(1.10, .68), (1.17, .57)], [7, 9, 10])]:
        for radius in (1.3, 1.55, 1.12):
            for pitch in pitches:
                for width, height in widths:
                    yield design(m, pitch, width, height, radius)


def stations(c):
    p, m = c['pitch_number'], c['count']
    # Uniform independent counts plus the app's rule and a few ratios
    # chosen to sample both integer and fractional force cells per span.
    counts = {round(total/m) for total in range(216, 505, 36)}
    counts.update([512 // m, 12*p, 11*p, 14*p, 16*p, 18*p, 20*p, 22*p])
    return sorted(n for n in counts if n*m <= 512 and n >= 12)


def evaluate(cli, c, level, counts, mode='screen', integrate=True):
    req = dict(config=c, counts=counts, mode=mode, level=level, integrate=integrate)
    print(json.dumps(req), file=cli.stdin, flush=True)
    line = cli.stdout.readline()
    if not line:
        raise RuntimeError('Study runner exited before producing the next result')
    return json.loads(line)


def screen(items, batch, levels):
    with subprocess.Popen([work/'study'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as cli, (work/(batch+'.jsonl')).open('w') as output:
        for key, c in items:
            row = {'key':key, 'config':c}
            for level in levels:
                result = evaluate(cli, c, level, stations(c))
                row[str(level)] = result
                if 'error' in result:
                    break
            print(json.dumps(row, separators=(',', ':')), file=output, flush=True)
        cli.stdin.close()


def read(name):
    return [json.loads(line) for line in (work/(name+'.jsonl')).read_text().splitlines()]


def rank(items, levels):
    rows = []
    for item in items:
        c = item['config']
        if any('cases' not in item.get(str(l), {}) for l in levels):
            continue
        for ix, n in enumerate(stations(c)):
            cases = [item[str(l)]['cases'][ix] for l in levels]
            assert all(x['n'] == n for x in cases)
            mass = max(x['pack'] for x in cases) + max(x['beam'] + x['attachments'] for x in cases)
            bearing = max(x['bearing'] for x in cases)
            fill = max(x['fill'] for x in cases)
            if bearing <= 99.65 and fill < .948:
                rows.append((mass, item['key'], n, bearing, fill))
    return sorted(rows)


# The extra row includes a four-bundle layout selected on partial mass.
fine_keys = (0, 5, 6, 30, 7, 29, 62, 61, 60, 57, 3, 9, 33)
robust_keys = (6, 62, 61)


def merge():
    rows = read('coarse')
    for name in ('fine', 'extra', 'robust', 'original_mid'):
        for item in read(name):
            previous_row = rows[item['key']]
            if item['config'] != previous_row['config']:
                raise ValueError("Mesh cases refer to different windings")
            previous_row.update(item)
    return rows


def tuned(row, n):
    c = deepcopy(row['config'])
    idx = stations(c).index(n)
    fill = max(solution['cases'][idx]['fill'] for level, solution in row.items()
               if level.isnumeric())
    c['fill'] = math.ceil((fill + .0006) * 1000) / 1000
    c['current'] = round(row['7']['drive'] * 1.0001, 3)
    return c


def solve(key, n, level, mode):
    row = merge()[key]
    c = tuned(row, n)
    stem = f'g{key}_{n}'
    (work / (stem + '.json')).write_text(json.dumps(c, indent=2, ensure_ascii=False) + '\n')
    print(f'Running {mode} on {stem} at level {level}', flush=True)
    with subprocess.Popen([work/'study'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as cli:
        result = evaluate(cli, c, level, [n], mode)
        cli.stdin.close()
    if 'error' in result:
        raise RuntimeError(result['error'])
    path = work / f'{stem}_{level}{"" if mode == "clp" else "_native"}.json'
    path.write_text(json.dumps(result, separators=(',', ':')))
    print(path, result['wh_kg'], result['current_margin'], result['violations'], flush=True)


if __name__ == "__main__":
    action, *params = sys.argv[1:]
    configs = list(geometries())
    if action == 'coarse':
        screen(enumerate(configs), 'coarse', [7])
    elif action == 'fine':
        screen([(k, configs[k]) for k in fine_keys], 'fine', [10])
        screen([(63, configs[63])], 'extra', [10])
        screen([(k, configs[k]) for k in robust_keys], 'robust', [8, 9])
        screen([(0, base)], 'original_mid', [8, 9])
    elif action == 'rank':
        for result in rank(merge(), list(map(int, params)) or [7, 8, 9, 10])[:20]:
            print(result)
    elif action in ('clp', 'native'):
        for case in params:
            solve(*map(int, case.split(',')), action)
    else:
        raise SystemExit("Choose coarse, fine, rank, clp or native")
