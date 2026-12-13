"""Scale a fixed winding's current in FluxLab's decoupled Nb3Sn model.

This is a sensitivity check. It gives no credit for resizing or strengthening
the structure. The results do not establish a feasible operating current.
"""
import csv
import json
import math
from pathlib import Path

folder = Path(__file__).resolve().parent
configs = {
    '216': 'nb3sn_margin.json',
    '360': 'variable_pitch/ten_turns.json',
    '480': 'independent_supports/winding_480.json',
    '512': 'independent_supports/winding_512.json',
}


def rows(name):
    with (folder / name).open() as f:
        return list(csv.DictReader(f))


def analyze(record, bundles):
    stations = record['stations']
    config = json.loads((folder.parent / configs[stations]).read_text())
    sc = config['sc']
    assert config['coupling'] == 'decoupled' and sc['id'] == 'nb3sn'
    assert sc['anisotropy'] == 1 and sc['temperature'] == sc['referenceTemperature']
    assert len(bundles) == config['count']
    cutoff = sc['bc2'] * (1 - (sc['temperature'] / sc['tc'])**2)
    pressure_limit = sc['transverseCompressive'] / config['safety']
    samples = []
    for b in bundles:
        build, height = float(b['build_m']), float(b['height_m'])
        assert (build, height) == (config['build'], config['height'])
        bend = config['strand_thickness'] / (2 * float(b['bend_radius_m']) - math.hypot(build, height))
        compression = float(b['loaded_strain']) - bend
        current_density = float(b['turns']) * config['current'] / (build * height * config['fill'])
        samples.append((float(b['peak_t']), bend, compression, current_density))
    pressure = max(s[2] for s in samples) * sc['transverseYoung']

    def margin(ratio):
        # Same isotropic critical_j and per-bundle worst case as src/solver.rs.
        values = []
        for field, bend, compression, j in samples:
            strain = bend + compression * ratio**2
            field *= ratio
            if field >= cutoff or strain >= sc['strainLimit']:
                return -1.
            jc = sc['je0'] * (1 - field / cutoff) / (1 + field / sc['b0'])
            jc *= 1 - (strain / sc['strainLimit'])**2
            values.append(1 - j * ratio / jc)
        return min(values)

    def ratio_at_margin(required):
        low, high = 1., 2.
        assert margin(low) >= required > margin(high)
        for _ in range(60):
            mid = (low + high) / 2
            if margin(mid) >= required:
                low = mid
            else:
                high = mid
        return low

    assert math.isclose(margin(1), float(record['current_margin']), abs_tol=1e-10)
    target = math.sqrt(20 / float(record['wh_kg']))
    return dict(stations=stations, baseline_margin=margin(1), bearing_mpa=pressure / 1e6,
                current_factor_at_15pct_margin=ratio_at_margin(.15),
                current_factor_at_zero_margin=ratio_at_margin(0),
                current_factor_at_bearing_limit=math.sqrt(pressure_limit / pressure),
                current_factor_for_20=target, margin_at_20=margin(target),
                bearing_mpa_at_20=pressure * target**2 / 1e6,
                peak_t_at_20=float(record['peak_t']) * target)


if __name__ == '__main__':
    loads = rows('bundle_loads.csv')
    results = [analyze(r, [b for b in loads if b['stations'] == r['stations']])
               for r in rows('milestones.csv') if r['mesh'] == '10']
    assert [r['stations'] for r in results] == list(configs)
    with (folder / 'current_limits.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(results)
