"""Interval verification of equal-pitch native O1 shell stacks.

The code targets the finite real equations. It additionally compares each
enclosure to a full integrated Rust replay when --compare is supplied.
"""
import argparse
from fractions import Fraction as Q
import json
import subprocess
from math import isqrt

from common import HERE, WORK, LEVELS, axial, read, save
from certificate import (LOW, HIGH, PI, TAU, SF, C, BC, LIMIT, V, S, imax, imin,
                         cholesky, pos, exact)
from wide_fields import compile_kernel, HEADER, decode

SRC = HERE/'axial_kernel.cpp'
BIN = WORK/'axial_kernel'
MICRO = 10**6
GPA = 10**9
MPA = 10**6


def grid_count(level, ratio, limit):
    # Verify rounding and exclude half-integer ties.
    x = level*level*ratio
    m = isqrt(x.numerator//x.denominator)
    assert 4*x != (2*m+1)**2
    return min(limit*level, max(1, m + (4*x > (2*m+1)**2)))


def validate(q):
    c = q['config']
    n = c['count']
    p = c['poses']
    r, w, h = (p[0][key] for key in ('radius', 'build', 'height'))
    step = p[1]['z'] - p[0]['z']
    assert 2 <= n == len(p) <= 16
    assert 10 <= r < 20 and Q('.001') <= w <= 2 and Q('.001') <= h <= 10
    assert h < step <= 20 and 0 < step-h <= 10
    assert 1 <= c['turns'] <= 100000 and type(c['turns']) is int
    assert c['fill'] == Q('.05') and Q('.001') <= c['current'] <= 10**7
    # Reconstruct a minimal input, enabling only the explicit overrides here.
    canonical = axial(10., [(1., 1., 1.)]*n)
    template = json.loads(json.dumps(canonical), parse_float=Q)
    template.update(current=c['current'], fill=c['fill'])
    for i, a in enumerate(p):
        assert a['z'] == step*Q(2*i+1-n, 2) and abs(a['z']) <= 20
        assert Q('.00001') <= a['current'] <= 10**7
        for key in ['band', 'former']:
            assert Q('.0002') <= a[key] <= 1
        expected = dict(radius=r, build=w, height=h, current=a['current'],
                        z=a['z'], band=a['band'], former=a['former'], reverse=False)
        assert expected == a and a == dict(p[-1-i], z=a['z'])
        template['poses'][i] = expected
        # Only the thin-wall branch of BandFormer is used below.
        assert a['former']/r < Q('.15') and a['band']/(r+w) < Q('.15')
        assert a['former'] + Q('.001') < r
    assert template == c
    assert q == dict(config=c, mode='full', level=10, integrate=True)
    return n, r, w, h, step


def um(q):
    x = q*MICRO
    assert x.denominator == 1
    return int(x)


def rows(geometry, level, nr, nz):
    n, r, w, h, step = geometry
    values = [n, level, um(r), um(w), um(h), um(step), nr, nz]
    if not BIN.exists() or BIN.stat().st_mtime_ns < max(
            p.stat().st_mtime_ns for p in [SRC, HEADER]):
        compile_kernel(SRC, BIN)
    key = '_'.join(map(str, values))
    path = WORK/f'axial_{key}.bin'
    if not path.exists() or path.stat().st_mtime_ns < BIN.stat().st_mtime_ns:
        tmp = path.with_suffix('.partial')
        with tmp.open('wb') as f:
            subprocess.run([BIN], input=(key.replace('_', ' ')+'\n').encode(), stdout=f, check=True)
        tmp.replace(path)
    count = (nr*nz+4*(2*level+1))*((n+1)//2) + 33
    assert path.stat().st_size == count*n*64
    return decode(path, count, n)


def electromagnetic(c, geometry, level):
    n, r, w, h, step = geometry
    nr = grid_count(level, w/h, 20)
    nz = grid_count(level, h/w, 24)
    cells = nr*nz
    data = rows(geometry, level, nr, nz)
    currents = [V(q['current']*c['turns']) for q in c['poses']]
    matrix, smoother, states = [], [], []

    def field(line):
        br = sum(a*t[1] for a, t in zip(currents, line))
        bz = sum(a*t[2] for a, t in zip(currents, line))
        return br, bz, (br.sq()+bz.sq()).sqrt()

    for i in range((n+1)//2):
        m = [V(0)]*n
        sm = [V(0)]*n
        inward, outward, radial, peak = [V(0)]*4
        axial = []
        for b in range(nz):
            fz = V(0)
            for a in range(nr):
                row = next(data)
                for j, (u, _, _, v) in enumerate(row):
                    m[j] += u
                    sm[j] += v
                br, bz, norm = field(row)
                peak = imax(peak, norm)
                rho = V(r + w*Q(2*a+1, 2*nr))
                scale = TAU*rho*currents[i]/cells
                fr = scale*bz
                fz -= scale*br
                inward += imax(0, -fr)
                outward += imax(0, fr)
                radial += fr*rho
            axial.append(fz)
        for _ in range(4*(2*level+1)):
            peak = imax(peak, field(next(data))[2])
        matrix.append([x/cells for x in m])
        smoother.append([x/cells for x in sm])
        states.append(dict(inward=inward, outward=outward, radial=radial,
                           peak=peak, axial=axial))
    half = n//2
    for i in range(half-1, -1, -1):
        matrix.append(matrix[i][::-1])
        smoother.append(smoother[i][::-1])
        states.append(dict(states[i], axial=[-x for x in states[i]['axial'][::-1]]))
    stray = imax(*(field(line)[2] for line in data))*1000
    for j in range(n):
        for k in range(j):
            diff = matrix[j][k] - matrix[k][j]
            assert diff.lo <= 0 <= diff.hi
    pivot = cholesky(matrix)
    pos(pivot.sq() - imax(*(row[i] for i, row in enumerate(matrix)))*V('1e-15'))

    def energy(mat):
        return sum(I*sum(M*J for M, J in zip(row, currents))
                   for I, row in zip(currents, mat))/2

    E = energy(matrix)
    pos(E)
    delta = 1-energy(smoother)/E
    # A single bore group. Plane spacing is positive and no 1e-12 ties occur
    # between different planes. Equal-height radial samples merge exactly.
    pos(V(min(h/nz, step-h)) - V('1e-12'))
    cut, compression, tension, work = [V(0)]*4
    for p, state in zip(c['poses'], states):
        work += state['radial']
        for j, f in enumerate(state['axial']):
            height = V(p['z'] + h*Q(2*j+1-nz, 2*nz))
            work += height*f
            cut += f
            compression = imax(compression, cut)
            tension = imax(tension, -cut)
    # Exact zero by reflection, including the middle layer if n is odd.
    assert cut.lo <= 0 <= cut.hi
    results = dict(energy_Wh=E/3600, field_error_upper=delta, pivot=pivot,
                   virial_error=abs(work/E-1), stray_35m_mT=stray,
                   peak_T=imax(*(a['peak'] for a in states)),
                   compression_N=compression, tension_N=tension)
    return nr, nz, states, results


def mechanics(c, geometry, states, result):
    n, r, w, h, pitch = geometry
    r, w, h, pitch = map(V, (r, w, h, pitch))
    span = (n-1)*pitch+h
    a = r+w
    pack_area = PI*(a.sq()-r.sq())
    volume = n*pack_area*h
    fill = V(c['fill'])
    conductor, matrix = volume*fill*8500, volume*(1-fill)*1500
    fc, ft = result['compression_N'], result['tension_N']
    F = imax(fc, ft)
    bearing = C*F/pack_area
    shear = C*F/(PI*r*h)
    nu = V('.31')
    Es = 107*GPA
    sleeve, band, bend, utilization, buckling, radius = [V(0)]*6
    margin = V(1)
    for i, (q, state) in enumerate(zip(c['poses'], states)):
        t, d = V(q['former']), V(q['band'])
        radius = imax(radius, a+d)
        pi_n = state['inward']/(TAU*r*h)
        po = state['outward']/(TAU*a*h)
        hoop_t, hoop_c = C*po*a/d, C*pi_n*r/t
        tube = PI*(r.sq() - (r-t).sq())
        # A bridge takes the exact cross section of the preceding sleeve.
        sleeve += 4420*tube*(pitch if i+1 < n else h)
        band += 1570*PI*((a+d).sq()-a.sq())*h
        sigma, tensile = C*fc/tube, C*ft/tube
        area_moment = PI*(r.sq().sq()-(r-t).sq().sq())/4
        euler = PI.sq()*Es*area_moment/(4*span.sq())
        s_buckle = Es*t/(4*(3*(1-nu.sq())).sqrt()*r)
        p_buckle = Es*(t/r).sq()*(t/r)/(16*(1-nu.sq()))
        buckling = imax(buckling, SF*C*pi_n/p_buckle, SF*sigma/s_buckle, SF*C*fc/euler)
        utilization = imax(utilization,
            SF*hoop_t/(2724*MPA),
            SF*((hoop_c+sigma)/(828*MPA)+shear/(478*MPA)),
            SF*tensile/(828*MPA), SF*bearing/(150*MPA), SF*po/(150*MPA),
            SF*C*pi_n/(150*MPA), SF*shear/(55*MPA),
            hoop_t/(164*GPA*V('.008')), imax(hoop_c+sigma, tensile)/(Es*V('.005')))
        strain = imax(V('.0001')/(2*r), (bearing+C*(po+pi_n))/(65*GPA), tensile/Es)
        bend = imax(bend, strain)
        peak = state['peak']
        pos(BC-peak)
        pos(LIMIT-strain)
        jc = 2*GPA*(1-peak/BC)/(1+peak/5)*(1-(strain/LIMIT).sq())
        j = V(q['current']*c['turns'])/(w*h*fill)
        margin = imin(margin, 1-j/jc)
        bearing_max = imax(result.get('bearing_MPa', V(0))*MPA, bearing, C*pi_n, po)
        result.update(bearing_MPa=bearing_max/MPA)
    pos(20-radius)
    pos(35-(radius.sq()+(span/2).sq()).sqrt())
    mass = band+sleeve+conductor+matrix
    result.update(height_m=span, diameter_m=2*radius, conductor_kg=conductor,
                  matrix_kg=matrix, bands_kg=band, supports_kg=sleeve, kg=mass,
                  wh_kg=result['energy_Wh']/mass, stress_strain_use=utilization,
                  buckling_use=buckling, strain=bend, margin=margin)


def check(name, request, level, compare=False):
    geometry = validate(request)
    c = request['config']
    nr, nz, states, info = electromagnetic(c, geometry, level)
    mechanics(c, geometry, states, info)
    tests = dict(band_low=info['energy_Wh']-LOW/3600, band_high=HIGH/3600-info['energy_Wh'],
                 field=V('.1')-info['field_error_upper'], virial=V('.12')-info['virial_error'],
                 bearing=100-info['bearing_MPa'], strength=1-info['stress_strain_use'],
                 stability=1-info['buckling_use'], strain=LIMIT-info['strain'],
                 margin=info['margin']-V('.15'))
    issues = [key for key, value in tests.items() if value.lo <= 0]
    if compare:
        record = read(WORK/f'raw/{name}_{level}.json')
        assert json.loads(json.dumps(dict(request, level=level), default=float)) == record['request']
        raw = record['result']
        # Numerical cross-check only. These tolerances do not enter the proof.
        for code, key in [('kg', 'mass_kg'), ('wh_kg', 'wh_kg'), ('height_m', 'height'),
                          ('diameter_m', 'diameter'), ('peak_T', 'peak_t'), ('margin', 'current_margin'),
                          ('stray_35m_mT', 'stray_mt'), ('bearing_MPa', 'bearing_mpa'),
                          ('virial_error', 'virial_residual'), ('strain', 'strain')]:
            x = info[code]
            assert x.lo/S-1e-8*max(abs(raw[key]), 1) <= raw[key] <= x.hi/S+1e-8*max(abs(raw[key]), 1), key
        assert raw['field_residual'] < .1 and (issues or raw['feasible'])
    print(name, level, info['wh_kg'], info['bearing_MPa'], issues, flush=True)
    return dict(nr=nr, nz=nz, issues=issues, **{k: v.display(10) for k, v in info.items()})


def verify(name, q, compare=False):
    rows = {str(l): check(name, q, l, compare) for l in LEVELS}
    for k in ['energy_Wh', 'peak_T']:
        assert max(Q(r[k][1]) for r in rows.values()) < Q('1.08')*min(Q(r[k][0]) for r in rows.values())
    return rows


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser = argparse.ArgumentParser()
    parser.add_argument('names', nargs='*')
    parser.add_argument('--compare', action='store_true')
    opt = parser.parse_args()
    cases = exact(HERE/'stack_cases.json')
    if (HERE/'native_cases.json').exists():
        cases.update(exact(HERE/'native_cases.json'))
    names = opt.names or ['stack0933', 'stack0931']
    for key in names:
        result = verify(key, cases[key], opt.compare)
        assert all(not result[str(l)]['issues'] for l in ((9, 10) if key.startswith('two') else LEVELS))
        save(HERE/f'{key}_certificate.json', result)
