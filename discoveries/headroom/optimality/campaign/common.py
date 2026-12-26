"""Inputs, deterministic request/reply utilities and numerical acceptance."""
import csv
import json
import math
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT / 'target/optimality'
SWEEP = HERE.parents[1] / 'bundle_sweep'
TARGET = 36674.233  # kWh
CONTROLS = ('g2011_128', 'g2043_128')
LEVELS = (7, 8, 9, 10)


def base(**updates):
    c = json.loads((SWEEP / 'g2011_128.json').read_text())['config']
    c.pop('contour')
    c.update(pitch_number=1, count=1, fill=.95, current=15000., band=.0002, former=.0002)
    c.update(updates)
    return c


def read(file):
    return json.loads(Path(file).read_bytes())


def save(file, data):
    file = Path(file)
    file.parent.mkdir(exist_ok=True, parents=True)
    tmp = file.with_suffix(file.suffix + '.partial')
    tmp.write_text(json.dumps(data, separators=(',', ':'), allow_nan=False) + '\n')
    tmp.replace(file)


def table(file, rows):
    rows = list(rows)
    keys = dict.fromkeys(k for row in rows for k in row)
    with Path(file).open('w') as f:
        w = csv.DictWriter(f, fieldnames=keys, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


class Runner:
    def __enter__(self):
        self.p = subprocess.Popen([WORK / 'o1'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        return self

    def __call__(self, q):
        self.p.stdin.write(json.dumps(q, allow_nan=False).encode() + b'\n')
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())

    def __exit__(self, *exc):
        self.p.stdin.close()
        self.p.stdout.close()
        if self.p.wait() and not exc[0]:
            raise RuntimeError('study driver failed')


def loop(z, r, wave=0., k=3, ellipse=0., tilt=0., x=0.):
    """Closed Fourier loop, made directly from Cartesian coefficients."""
    u, v = ([[0.]*3 for _ in range(4)] for _ in range(2))
    u[0] = [r, 0., tilt]
    v[0] = [0., r-ellipse, 0.]
    v[k-1][2] = wave
    return dict(center=[x, 0., z], u=u, v=v)


def spatial(n, r, w, h, dz, wave=0., k=3, ellipse=0., tilt=0., step=0.):
    curves = [loop((i-(n-1)/2)*dz, r-step*abs(i-(n-1)/2), wave, k, ellipse, tilt)
              for i in range(n)]
    return base(family='curve_3d', count=n, curves=curves, build=w, height=h)


def axial(r, packs, gap=0.):
    # packs = [(radial build, axial height, signed relative drive), ...]
    z = -0.5*(sum(p[1] for p in packs) + (len(packs)-1)*gap)
    poses = []
    for w,h,drive in packs:
        poses.append(dict(radius=r, build=w, height=h, z=z+h/2,
                          current=abs(drive)*15000., reverse=drive < 0))
        z += h+gap
    return base(family='freeform', count=len(packs), connection='independent', poses=poses)


def replay(run, name, q, label=None):
    """Never silently reuse different hardware or numerical settings."""
    key = f'{name}_{q["level"]}' if label is None else f'{name}_{label}_{q["level"]}'
    file = WORK / 'raw' / f'{key}.json'
    if file.exists():
        data = read(file)
        if data['request'] != q:
            raise ValueError('input mismatch at ' + key)
        return data['result']
    result = run(q)
    save(file, dict(request=q, result=result))
    return result


def show(name, q, r):
    keys = ('wh_kg','energy_kwh','mass_kg','diameter','bearing_mpa','current_margin','peak_t',
            'stray_mt','field_residual','virial_residual')
    print(name,q['level'],*(round(r[k],6) if r.get(k)!=None else '-' for k in keys),
          r.get('error',r.get('violations')),flush=True)
