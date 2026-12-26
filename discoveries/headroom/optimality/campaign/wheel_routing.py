"""Outward separation of spoke and strut capsules away from shared pins.

The continuous rim/hub belts and winding inserts are distinct modeled
sections. This is a routing test, not a connection or contact design.
"""

import argparse
import numpy as np
from itertools import product
from collections import Counter

from common import HERE, read, save
from certificate import PI, V, I, exact, imax, imin, pos
from brace_bound import trig
from wheel_equilibrium import midpoint, read_bars


def interval(pair):
    return I(V(pair[0]).lo, V(pair[1]).hi)


def direction(a, b, c, d):
    # Nearest-point candidate only. The four vertex tests below do the proof.
    a, b, c, d = np.array([[midpoint(v) for v in row] for row in [a, b, c, d]])
    u = b - a
    v = d - c
    h = a - c

    def endpoint(p, r, e):
        return p - r - e * np.clip((p - r) @ e / (e @ e), 0.0, 1.0)

    candidates = [
        endpoint(a, c, v),
        endpoint(b, c, v),
        -endpoint(c, a, u),
        -endpoint(d, a, u),
    ]
    n = np.cross(u, v)
    if n @ n > 1e-20:
        s, t = np.linalg.solve([[u @ u, -u @ v], [-u @ v, v @ v]], [-h @ u, h @ v])
        if 0 <= s <= 1 and 0 <= t <= 1:
            candidates.append(h + s * u - t * v)
    sep = min(candidates, key=lambda p: p @ p)
    assert np.linalg.norm(sep) > 1e-10
    return [int(x * 10**10) for x in sep / np.linalg.norm(sep)]


def separation(a, b, c, d):
    axis = direction(a, b, c, d)
    norm = V(sum(x * x for x in axis)).sqrt()
    return (
        imin(
            *(
                sum((x - y) * w for x, y, w in zip(p, q, axis))
                for p, q in product((a, b), (c, d))
            )
        )
        / norm
    )


def phase(i):
    return i % 2 if i < 5 else i - 5


def survey(q, p):
    m = q["sectors"]
    _, edges = read_bars(q)
    bars = [
        (i, j, h, (A / PI).sqrt()) for i, j, h, A, E, c, L0 in edges if i != j and i < 5
    ]
    assert len(bars) == 13
    radius = imin(*(r for r, z in p)) * trig(4 * m, 1)[0]
    thick = 2 * imax(*(r for i, j, h, r in bars))
    step = 3
    while True:
        far = 2 * radius * trig(4 * m, step - 2)[1] - thick
        if far.lo > V(".1").hi:
            break
        step += 1
        assert step < m

    def station(k, t):
        r, z = p[k]
        c, s = trig(2 * m, t)
        return (r * c, r * s, z)

    def coords(bar, d):
        i, j, h, r = bar
        x = phase(i) + 2 * d
        assert (x + h) % 2 == phase(j)
        return (i, x % (2 * m)), (j, (x + h) % (2 * m))

    stats = Counter()
    best = far
    example = None
    for i, g in enumerate(bars):
        a, b = coords(g, 0)
        for j, h in enumerate(bars):
            for t in range(-step, step + 1):
                c, d = coords(h, t)
                if (a, b) == (c, d):
                    continue
                if abs(c[1] - a[1]) >= step and 2 * m - abs(c[1] - a[1]) >= step:
                    continue
                if set((a, b)) & set((c, d)):
                    stats["incident"] += m
                    continue
                dist = separation(*(station(*v) for v in (a, b, c, d)))
                gap = dist - g[-1] - h[-1]
                pos(gap)
                if gap.lo < best.lo:
                    best = gap
                    example = [i, j, t]
                stats["tested"] += m
    total = len(bars) * m
    for x in stats:
        assert stats[x] % 2 == 0
    # Each strut pair departing the same point has a circular envelope
    # overlap close to the node. Bound the combined fractions at both ends.
    trim = V(0)
    for i, j, h, r in bars:
        if h != 1 or j >= 5:
            continue
        u = r / trig(2 * m, 1)[1] * (1 / p[i][0] + 1 / p[j][0])
        trim = imax(trim, u)
    return dict(
        links=total,
        incident=int(stats["incident"] // 2),
        nonincident=int(total * (total - 1) // 2 - stats["incident"] // 2),
        separating_axis_tests_after_rotations=int(stats["tested"] // 2),
        distant_gap_m=far.display(9)[0],
        min_gap_m=best.display(9)[0],
        witness_indices=example,
        largest_combined_V_trim_fraction=trim.display(9)[1],
    )


def run(name):
    q = exact(HERE / f"{name}.json")
    cert = read(HERE / f"{name}_certificate.json")
    assert cert["input"] == f"{name}.json" and cert["complete"]
    states = {"free": read_bars(q)[0]}
    for k, row in cert["grids"].items():
        states[k] = [tuple(map(interval, values)) for values in row["loaded_rz_m"]]
    report = {k: survey(q, p) for k, p in states.items()}
    print(name, report["128"], flush=True)
    save(HERE / f"{name}_routing.json", report)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    run(ap.parse_args().name)
