"""Certified cyclic dead-load tangent, using interval entries and integer witnesses.

The input bars are per sector. Each row is (i,j,h,N,EA), in N. Equivalent
bars may be pooled only for symmetry orbits as described in BRACED.md.
"""

from math import isqrt

import numpy as np

from brace_bound import trig
from braced import PINS, M, layout, flip, MODULUS, braces, apply, installed
import wide
from certificate import V, S, I, exact
from common import HERE, table, save

ZERO = V(0)
UNIT = 1_000_000


def prepare(pins, m, bars):
    """Collect phase-independent and inter-node terms in MN/m."""
    entries = {}
    for i, j, h, N, EA in bars:
        r, z = pins[i]
        t, w = pins[j]
        c, s = trig(m, h)
        a = (r - t * c, -t * s, z - w)
        b = (t - r * c, r * s, w - z)
        L2 = (r - t).sq() + (z - w).sq() + 2 * r * t * (1 - c)
        L = L2.sqrt()
        assert L.lo > 0
        g = N / (UNIT * L)
        k = (EA - N) / (UNIT * L * L2)
        rotation = ((c, -s, ZERO), (s, c, ZERO), (ZERO, ZERO, V(1)))

        def add(p, q, step, x):
            if x.hi or x.lo:
                key = p, q, step % m
                entries[key] = entries.get(key, ZERO) + x

        for d in range(3):
            for e in range(3):
                if d <= e and (d == 1) == (e == 1):
                    dg = g if d == e else ZERO
                    add(3 * i + d, 3 * i + e, 0, k * a[d] * a[e] + dg)
                    add(3 * j + d, 3 * j + e, 0, k * b[d] * b[e] + dg)
                if h or (d == 1) == (e == 1):
                    # A cross term between the two ends contributes twice to
                    # the quadratic form, including when they fold to one DOF.
                    add(3 * i + d, 3 * j + e, h, k * a[d] * b[e] - g * rotation[d][e])
    return list(entries.items())


def block(pins, m, mirror, entries, harmonic, parity):
    """Real coordinates on (radial, i*tangential, axial) amplitudes."""
    dofs = {}
    index = {}
    for i, (r, z) in enumerate(pins):
        j = mirror(i)
        assert mirror(j) == i and (r - pins[j][0]).lo <= 0 <= (r - pins[j][0]).hi
        assert (z + pins[j][1]).lo <= 0 <= (z + pins[j][1]).hi
        for d in range(3):
            sign = parity * (-1 if d == 2 else 1)
            if i == j and sign < 0:
                continue
            if min(i, j) == 0 and (
                (harmonic == 0 and parity == -1 and d == 2)
                or (harmonic == 1 and parity == 1 and d == 0)
            ):
                continue
            key = (min(i, j), d)
            index[3 * i + d] = (dofs.setdefault(key, len(dofs)), 1 if i <= j else sign)
    n = len(dofs)
    B = [[ZERO] * n for _ in range(n)]
    for (p, q, h), v in entries:
        if p not in index or q not in index:
            continue
        a, x = index[p]
        b, y = index[q]
        if h:
            c, s = trig(m, h * harmonic)
            v = v * (c if (p % 3 == 1) == (q % 3 == 1) else s if p % 3 == 1 else -s)
        v = v * (x * y)
        if a == b:
            B[a][a] += v * (2 if p != q or h else 1)
        else:
            B[a][b] += v
            B[b][a] = B[a][b]
    return B


def witness(B, shift):
    """Return a lower bound in units 1/S from exact diagonal dominance."""
    L = []
    off = [0] * len(B)
    diag = []
    for i, row in enumerate(B):
        li = []
        for j in range(i + 1):
            y = row[j]
            s = sum(a * b for a, b in zip(li, L[j] if j < i else li))
            x = (y.lo + y.hi) // 2 - s
            if i == j:
                if x <= shift:
                    return None
                val = isqrt(x - shift)
                diag.append(y.lo - s - val * val)
            else:
                val = x // L[j][j]
                p = s + val * L[j][j]
                err = max(y.hi - p, p - y.lo)
                off[i] += err
                off[j] += err
            li.append(val)
        L.append(li)
    return min(a - b for a, b in zip(diag, off))


def enclose(B):
    # Floating point proposes a shift and a test vector only.
    approx = np.array([[(x.lo + x.hi) / (2 * S) for x in row] for row in B])
    values, vectors = np.linalg.eigh(approx)
    u = [int(x * 10**14) for x in vectors[:, 0]]
    v = sum(
        B[i][j] * (u[i] * u[j] * (1 if i == j else 2))
        for i in range(len(B))
        for j in range(i + 1)
    )
    upper = (v / sum(a * a for a in u)).hi
    for eps in (1e-8, 1e-6, 1e-4, 1e-2, 0.1, 1.0, 10.0, 100.0, 1e5):
        lower = witness(B, int((values[0] - eps) * S))
        if lower is not None:
            assert lower <= upper
            if lower > 0 or upper <= 0 or eps >= 1e-2:
                break
    assert lower is not None
    return I(lower, upper) * UNIT


def certify(pins, m, mirror, bars, verbose=False, subdivision=1):
    # Adjacent rims may be offset by half of a mechanical sector.
    divisions = m * subdivision
    entries = prepare(pins, divisions, bars)
    rows = []
    for h in range(m // 2 + 1):
        for p in (-1, 1):
            B = block(pins, divisions, mirror, entries, h, p)
            bound = enclose(B)
            lo, hi = bound.display(5)
            row = dict(
                harmonic=h,
                parity=p,
                dofs=len(B),
                lo_N_m=lo,
                hi_N_m=hi,
                positive=bound.lo > 0,
            )
            if verbose and (h <= 2 or not row["positive"]):
                print(row, flush=True)
            rows.append(row)
    assert (
        sum(row["dofs"] * (1 if row["harmonic"] in (0, m // 2) else 2) for row in rows)
        == 3 * len(pins) * m - 3
    )
    return rows


def braced_bars():
    q = exact(HERE / "braced.json")
    cert = exact(HERE / "braced_certificate.json")
    assert cert["model"] == q and list(cert["grids"]) == ["32", "48", "64", "96", "128"]
    bars = {(i, j, h): (n, e) for i, j, h, n, e in cert["comparison_N_EA"]}
    assert len(bars) == 68
    for (i, j, h), (n, e) in bars.items():
        a, b = sorted((flip(i), flip(j)))
        assert bars[a, b, h] == (n, e) and (i == j or h == 0)
        yield i, j, h, V(n), V(e)
    for key, _, area in layout(q):
        yield *key, area * q["tie_stress_Pa"], area * MODULUS


def check_exceptional(records):
    # A negative comparison direction need not be negative at any single grid.
    design = exact(HERE / "braced.json")
    q = exact(HERE / "wide.json")
    amps = [V(c["current"] * 1000) for c in q["config"]["poses"]]
    changes, extra = braces(design)
    lower = list(braced_bars())
    checks = []
    loads = {}
    for k in wide.GRIDS:
        state = wide.loads(k, amps)
        combined = apply(state, changes, extra["added_tension_J"])
        result, issues = wide.verify(q, combined)
        assert not issues
        bars = []
        for (edge, N, EA), (i, j, h, n, e) in zip(
            installed(q, wide.network(combined)), lower
        ):
            assert edge == (i, j, h) and N.lo >= n.hi and EA.lo >= e.hi
            bars.append((*edge, N, EA))
        assert len(bars) == 68
        loads[k] = dict(
            meridian_N=[
                [x.display(10) for x in pair] for row in state["force"] for pair in row
            ],
            primary_N=[b[3].display(10) for b in bars],
        )
        entries = prepare(PINS, M, bars + lower[68:])
        for rec in records:
            if rec["positive"]:
                continue
            h, p = rec["harmonic"], rec["parity"]
            bound = enclose(block(PINS, M, flip, entries, h, p))
            lo, hi = bound.display(5)
            row = dict(
                k=k,
                harmonic=h,
                parity=p,
                lo_N_m=lo,
                hi_N_m=hi,
                positive=bound.lo > 0,
                negative=bound.hi < 0,
            )
            checks.append(row)
            print(row, flush=True)
            table(HERE / "braced_exceptions.csv", checks)
    save(HERE / "braced_loads.json", loads)
    return checks


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    records = certify(PINS, M, flip, list(braced_bars()), True)
    table(HERE / "braced_modes.csv", records)
    print("minimum", min(records, key=lambda row: float(row["lo_N_m"])))
    checks = check_exceptional(records)
    assert all(row["positive"] or row["negative"] for row in checks)
    print("PD on all five grids:", all(row["positive"] for row in checks))
