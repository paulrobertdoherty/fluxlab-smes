"""Check physical fork offsets by separating planes, including the original V."""

import argparse
from functools import lru_cache

from certificate import PI, V, exact, imax, imin, pos
from brace_bound import trig
from common import HERE, save, read
from wheel_equilibrium import read_bars
from wheel_routing import interval, phase, separation


def scan(q, p):
    m = q["sectors"]
    _, raw = read_bars(q)
    arm = V(q["fork_um"]) / 10**6
    bars = []
    for i, j, h, A, E, c, L0 in raw:
        if i == j or i >= 5:
            continue
        split = j < 5 and h > 0
        for side in (-1, 1) if split else (0,):
            bars.append((i, j, h, side, (A / (2 if split else 1) / PI).sqrt()))
    assert len(bars) == 17
    radius = imin(*(r for r, z in p)) * trig(4 * m, 1)[0]
    biggest = imax(*(x[-1] for x in bars))
    step = 3
    while step < m:
        far = 2 * radius * trig(4 * m, step - 2)[1] - 2 * (arm + biggest)
        if far.lo > V(".05").hi:
            break
        step += 1
    assert step < m

    def xyz(i, t):
        r, z = p[i]
        c, s = trig(2 * m, t)
        return (r * c, r * s, z)

    @lru_cache(None)
    def segment(index, t):
        i, j, h, side, rad = bars[index]
        a = phase(i) + 2 * t
        assert (a + h) % 2 == phase(j)
        ends = ((i, a % (2 * m)), (j, (a + h) % (2 * m)))
        c, s = trig(4 * m, 2 * a + h)
        offset = (arm * c * side, arm * s * side, V(0))
        P, Q = [tuple(x + y for x, y in zip(xyz(*node), offset)) for node in ends]
        L = sum((x - y).sq() for x, y in zip(P, Q)).sqrt()
        # These are socket envelopes, not deductions from the mass or
        # effective buckling length. The entire member is always priced.
        t0 = V(".160") if j < 5 else V(".320")
        t1 = V(".160") if j < 5 else V(".460")
        pos(L - t0 - t1)
        A = tuple(x + (y - x) * t0 / L for x, y in zip(P, Q))
        B = tuple(y + (x - y) * t1 / L for x, y in zip(P, Q))
        return ends, (P, Q), (A, B)

    minima = {key: far for key in ("independent", "V", "incident_exposed")}
    count = {key: 0 for key in minima}
    for i, g in enumerate(bars):
        e, one, trim = segment(i, 0)
        for j, h in enumerate(bars):
            for t in range(-step, step + 1):
                if i == j and not t:
                    continue
                if abs(phase(h[0]) + 2 * t - phase(g[0])) >= step:
                    continue
                f, two, trim2 = segment(j, t)
                if not set(e) & set(f):
                    key = "independent"
                    d = separation(*one, *two)
                elif g[:2] == h[:2] and g[1] < 5:
                    # The opposing slants and the two parallel branches,
                    # including all the way to the actual attachment faces.
                    key = "V"
                    d = separation(*one, *two)
                else:
                    key = "incident_exposed"
                    d = separation(*trim, *trim2)
                gap = d - g[-1] - h[-1]
                assert gap.lo > 0, (i, j, t, key, gap)
                count[key] += m
                minima[key] = imin(minima[key], gap)
    total = len(bars) * m
    assert all(v % 2 == 0 for v in count.values())
    count = {k: v // 2 for k, v in count.items()}
    count["independent"] = (
        total * (total - 1) // 2 - count["V"] - count["incident_exposed"]
    )
    return dict(
        bars=total,
        pairs=count,
        lower_gap_m={key: v.display(9)[0] for key, v in minima.items()},
    )


def run(name):
    q = exact(HERE / f"{name}.json")
    cert = read(HERE / f"{name}_certificate.json")
    assert cert["complete"] and cert["input"] == f"{name}.json" and "fork_um" in q
    states = [read_bars(q)[0]] + [
        [tuple(map(interval, pair)) for pair in grid["loaded_rz_m"]]
        for grid in cert["grids"].values()
    ]
    results = {str(k): scan(q, p) for k, p in zip(["free", *cert["grids"]], states)}
    print(results["128"], flush=True)
    save(HERE / f"{name}_routing.json", results)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    run(ap.parse_args().name)
