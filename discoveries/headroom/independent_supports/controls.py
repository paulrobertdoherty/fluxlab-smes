"""Re-solve complete trusses at fixed electromagnetic loading."""
import json
from pathlib import Path
import subprocess
import sys

from search import here, work

sys.path.insert(0, str(here.parent / 'variable_pitch'))
from beam_spacing import recover


def replay(config, original, n):
    # The truss emits loads grouped first by path position and then by cell.
    # The EM model supplies them in the opposite order within each bundle.
    if config['coupling'] != 'decoupled' or original['model'] != 'truss_membrane_lp':
        raise ValueError("Expected decoupled truss output")
    if len(original['packs']) != config['count'] or any(
            original['packs'][i][key] != config[key] for i in range(config['count'])
            for key in ('build', 'height', 'turns', 'current')):
        raise ValueError("Configuration does not match the saved packs")
    points, beams = recover(original)
    count = len(points) // (4 * config['count'])
    cells = []
    for i in range(config['count']):
        for q in range(4):
            for k in range(count):
                position, force = points[4 * (i * count + k) + q]
                cells.append([position, force, i])
    if len(cells) != len(points):
        raise ValueError("Incomplete set of forces")
    request = dict(config=config, counts=[n], mode='clp', level=original['level'], loads=cells)
    p = subprocess.run([work / 'study'], input=json.dumps(request)+'\n',
                       text=True, stdout=subprocess.PIPE, check=True)
    row = json.loads(p.stdout)
    if 'error' in row:
        raise ValueError(row['error'])
    if n * config['count'] == len(beams):
        if abs(row['mass_kg'] / original['mass_kg'] - 1.) > .001:
            raise ValueError("Mass differs by more than 0.1% on same-count replay")
    return row


if __name__ == '__main__':
    config_path, result_path, name, *counts = sys.argv[1:]
    config = json.loads(Path(config_path).read_text())
    original = json.loads(Path(result_path).read_text())
    for n in map(int, counts):
        row = replay(config, original, n)
        (work / f'{name}_{n}_replay.json').write_text(json.dumps(row))
        print(name, n, row['mass_kg'], row['violations'], flush=True)
