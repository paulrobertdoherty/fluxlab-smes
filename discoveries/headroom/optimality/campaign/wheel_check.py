"""Independent numerical regression of the interval wheel results.

Build complex Cartesian matrices directly, without reflection reduction.
The charge ramp holds the field shape fixed and varies the force with I².
"""

import argparse
import numpy as np
from math import tau, pi
from scipy.special import ellipk, ellipe

from common import HERE, read, table
from certificate import exact
from check_modes import direct
from wheel_equilibrium import (
    read_bars,
    midpoint,
    reduce_points,
    cartesian,
    loads,
    evaluate,
)
from wheel_routing import interval
from wheel_fields import GRIDS
from shared import tangent
from interval import as_i as V


def direct_field(q, k=32):
    """Explicit source/receiver pair summation, full stack at k=32."""
    packs = np.array(q["packs_um"]) / 1e6
    r, z, w, h = packs.T
    amp = np.array(q["drives_At"])
    core = 0.2235 * min(w + h) / k
    offsets = (np.arange(k) + 0.5) / k - 0.5
    R, Z = [
        u.ravel()
        for u in np.broadcast_arrays(
            r[:, None, None] + w[:, None, None] * offsets,
            z[:, None, None] + h[:, None, None] * offsets[:, None],
        )
    ]
    J = np.repeat(amp / k**2, k**2)
    total = 0.0
    force = []
    for start in range(0, len(R), 32):
        sl = slice(start, start + 32)
        x = R[sl, None]
        dz = Z[sl, None] - Z
        b = dz**2 + core**2
        u = (x + R) ** 2 + b
        t = (x - R) ** 2 + b
        a = 1 - t / u
        K, E = ellipk(a), ellipe(a)
        mutual = 2.0e-7 * pi * np.sqrt(u) * ((2 - a) * K - 2 * E)
        radial = 2.0e-7 * dz / (x * np.sqrt(u)) * (-K + (R**2 + x**2 + b) * E / t)
        axial = 2.0e-7 / np.sqrt(u) * (K + (R**2 - x**2 - b) * E / t)
        total += 0.5 * J[sl] @ mutual @ J
        force.append(
            (tau * x * J[sl, None]) * np.column_stack([axial @ J, -radial @ J])
        )
    return total, np.vstack(force).reshape(len(r), -1, 2).sum(1)


def ramp(q, report):
    m = q["sectors"]
    rest, bars = read_bars(q)
    row = report["grids"]["128"]
    F = loads(
        dict(
            loads=[
                dict(force=[interval(x) for x in pair]) for pair in row["resultants_N"]
            ]
        ),
        m,
    )
    u = reduce_points(rest)
    results = []
    for t in (
        0.0,
        0.01,
        0.025,
        0.05,
        0.1,
        0.2,
        0.3,
        0.4,
        0.5,
        0.6,
        0.7,
        0.8,
        0.9,
        0.95,
        1.0,
    ):
        f = [V(str(t)).sq() * x for x in F]
        for _ in range(12):
            g, J, states = evaluate(u, bars, f, True)
            v = np.array(list(map(midpoint, g)))
            if max(abs(v)) < 1e-4:
                break
            change = np.linalg.solve(
                np.array([[midpoint(x) for x in row] for row in J]), v
            )
            u = [V(format(midpoint(x) - s, ".17g")) for x, s in zip(u, change)]
        assert max(abs(v)) < 1.0e-4
        pins = np.array([[midpoint(y) for y in x] for x in cartesian(u)])
        edges = []
        active = []
        compression = []
        for i, j, h, A, E, L0, L, N in states:
            value = midpoint(N)
            K = midpoint(A * E + N)
            edges.append((i, j, h, value, K, 1.0, midpoint(L)))
            if E == 164000000000:
                active.append(value)
            else:
                compression.append(-value)
        vals = tangent(m, pins, edges, np.arange(m // 2 + 1))
        rec = dict(
            current_fraction=t,
            min_tension_N=min(active),
            min_compression_N=min(compression),
            minimum_eigenvalue_N_m=1e6 * min(vals),
            harmonic=int(np.argmin(vals)),
            max_residual_N=max(abs(v)),
        )
        results.append(rec)
        if t == 1.0:
            expected = np.array(
                [[midpoint(interval(x)) for x in p] for p in row["loaded_rz_m"]]
            )
            assert np.max(abs(expected - pins)) < 1e-9
            assert min(vals) > 0 and min(active) > 0 and min(compression) > 0
    return results


def run(name):
    q = exact(HERE / f"{name}.json")
    m = q["sectors"]
    report = read(HERE / f"{name}_certificate.json")
    assert report["complete"]
    for k in GRIDS:
        row = report["grids"][str(k)]
        if k == 32:
            energy, forces = direct_field(q)
            f = np.array(
                [[midpoint(interval(x)) for x in pair] for pair in row["resultants_N"]]
            )
            assert (
                abs(energy / 3600 / midpoint(interval(row["checks"]["energy_Wh"])) - 1)
                < 1.0e-10
            )
            assert np.max(abs(forces - f)) / np.max(abs(f)) < 1.0e-10
            print("direct field", energy / 3600, np.max(abs(forces - f)), flush=True)
        p = [tuple(midpoint(interval(x)) for x in pair) for pair in row["loaded_rz_m"]]
        entries = []
        for (i, j, h, A, E, c, L0), pair in zip(read_bars(q)[1], row["frame_N"]):
            N = midpoint(interval(pair))
            entries.append((i, j, h, N, midpoint(A * E) + N))
        spectrum = []
        for h in range(m // 2 + 1):
            A = direct(p, 2 * m, entries, h)
            w = np.linalg.eigvalsh(A)
            if h in (0, 1):
                t = np.tile([0.0, 0.0, 1.0] if not h else [1.0, 1j, 0.0], len(p))
                assert max(abs(A @ t)) < 1e-6
                assert abs(w[0]) < 1e-6
                w = w[1:]
            assert min(w) > 0
            spectrum.append(min(w))
        print(
            k,
            "unfolded minimum N/m",
            1.0e6 * min(spectrum),
            int(np.argmin(spectrum)),
            flush=True,
        )
    result = ramp(q, report)
    table(HERE / f"{name}_ramp.csv", result)
    print(result[0], result[-1], flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    run(ap.parse_args().name)
