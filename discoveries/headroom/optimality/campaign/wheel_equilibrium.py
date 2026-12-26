"""Interval equilibrium for an elastic, unprestressed five-ring hub truss.

Symmetric generalized coordinates have seven components. This solver proves
existence of a root in that subspace. The all-mode test is independent.
"""

import numpy as np

from certificate import S, I, V, imax, imin, pos, SIGT, SIGC, SF, PI
from brace_bound import trig

ZERO = V(0)
EC = 164000000000
ET = 107000000000
# Upper or self-reflected rim/hub vertices are expanded from the same vector.
MAP = [
    [(0, 1), (1, 1)],
    [(2, 1), (3, 1)],
    [(4, 1), (0, 0)],
    [(2, 1), (3, -1)],
    [(0, 1), (1, -1)],
    [(5, 1), (0, 0)],
    [(6, 1), (0, 0)],
]
D = 7


def mirror(i):
    return 4 - i if i < 5 else i


def midpoint(x):
    return (x.lo + x.hi) / (2 * S)


def point(x):
    return I((x.lo + x.hi) // 2, (x.lo + x.hi) // 2)


def cartesian(u):
    return [tuple(u[i] * w for i, w in pair) for pair in MAP]


def reduce_points(p):
    return [p[0][0], p[0][1], p[1][0], p[1][1], p[2][0], p[5][0], p[6][0]]


def metric(p, edge):
    i, j, step, A, E, c = edge
    r, z = p[i]
    t, y = p[j]
    return ((r - t).sq() + 2 * r * t * (1 - c) + (z - y).sq()).sqrt()


def read_bars(q):
    n = len(q["packs_um"])
    assert n == 5 and q["model"] == "O2d" and q["turns"] == 1000
    assert q["materials"] == "DOMAIN.md"
    m = q["sectors"]
    assert m % 4 == 0 and 12 <= m <= 512
    X = q["rest_rz_um"]
    assert len(X) == n + 2 and all(len(u) == 2 for u in X)
    assert all(type(v) is int and abs(v) < 20000000 for pair in X for v in pair)
    for i, (r, z) in enumerate(X):
        assert r > 0 and X[mirror(i)] == [r, -z]
    rest = [tuple(V(t) / 10**6 for t in row) for row in X]
    expected = {(i, i, 2) for i in range(n)} | {(i, n + i % 2, 0) for i in range(n)}
    expected.update((i, i + 1, s) for i in range(4) for s in (-1, 1))
    expected.update((5, 6, s) for s in (-1, 1))
    raw = q["bars_i_j_halfstep_area_01mm2"]
    assert all(len(e) == 4 and all(type(v) is int for v in e) for e in raw)
    areas = {(i, j, h): a for i, j, h, a in raw}
    assert len(areas) == len(raw) and set(areas) == expected
    bars = []
    for (i, j, h), a in areas.items():
        assert 0 < a <= 20000000
        if i != j and h:
            assert areas[i, j, -h] == a
        u, v = sorted((mirror(i), mirror(j)))
        assert areas[u, v, h] == a
        E = ET if i < j < 5 else EC
        A = V(a) / 10**7
        c = trig(2 * m, h)[0]
        entry = i, j, h, A, E, c
        L0 = metric(rest, entry)
        pos(L0)
        bars.append((*entry, L0))
    return rest, bars


def evaluate(u, bars, F, keep=False):
    p = cartesian(u)
    g = [-t for t in F]
    J = [[ZERO] * D for i in range(D)]
    states = []
    for i, j, h, A, E, c, L0 in bars:
        r, z = p[i]
        t, y = p[j]
        L = metric(p, (i, j, h, A, E, c))
        pos(L)
        # D^T D x = half the gradient of the squared length.
        diff = z - y
        vector = (r - c * t, diff, t - c * r, -diff)
        index = MAP[i] + MAP[j]
        matrix = ((1, 0, -c, 0), (0, 1, 0, -1), (-c, 0, 1, 0), (0, -1, 0, 1))
        N = A * E * (L / L0 - 1)
        rate = N / L
        k = A * E / (L * L.sq())
        for a, (s, x) in enumerate(index):
            if not x:
                continue
            g[s] += rate * vector[a] * x
            for b, (v, w) in enumerate(index):
                if w:
                    J[s][v] += (rate * matrix[a][b] + k * vector[a] * vector[b]) * (
                        x * w
                    )
        if keep:
            states.append((i, j, h, A, E, L0, L, N))
    return g, J, states


def matvec(R, g):
    return [sum(a * b for a, b in zip(row, g)) for row in R]


def inverse(J):
    # Binary64 only proposes the preconditioner. Its actual coefficients
    # enter the inclusion and contraction tests as decimal intervals.
    A = np.array([[midpoint(e) for e in row] for row in J])
    return [[V(format(v, ".17g")) for v in row] for row in np.linalg.inv(A)]


def contraction(J, R):
    return [
        [V(int(i == j)) - sum(R[i][k] * J[k][j] for k in range(D)) for j in range(D)]
        for i in range(D)
    ]


def enclose(center, g, J, R):
    delta = matvec(R, g)
    B = contraction(J, R)
    lip = imax(*(sum(abs(t) for t in row) for row in B))
    pos(1 - lip)
    radius = imax(*(abs(t) for t in delta)) / (1 - lip)
    return [v + I(-radius.hi, radius.hi) for v in center], radius, lip


def loads(v, m):
    F = [ZERO] * D
    for pair, load in zip(MAP, v["loads"]):
        for (i, w), f in zip(pair, load["force"]):
            F[i] += w * f / m
    return F


def equilibrium(q, v):
    rest, bars = read_bars(q)
    m = q["sectors"]
    F = loads(v, m)
    norm = imax(*[abs(x) for x in F])
    pos(norm)
    x0 = reduce_points(rest)
    # Linearized K0 u = F in the same subspace at the common free geometry.
    _, K0, _ = evaluate(x0, bars, [ZERO] * D)
    R0 = inverse(K0)
    u0 = [point(y) for y in matvec(R0, F)]
    g0 = [a - b for a, b in zip(matvec(K0, u0), F)]
    du, linear_error, linear_lip = enclose(u0, g0, K0, R0)
    center = [point(a + b) for a, b in zip(x0, du)]
    for _ in range(8):
        g, J, _ = evaluate(center, bars, F)
        if max(abs(x).hi for x in g) < S // 10**4:
            break
        step = matvec(inverse(J), g)
        center = [point(a - b) for a, b in zip(center, step)]
    g, J, _ = evaluate(center, bars, F)
    R = inverse(J)
    # Pick an outer box adaptively, then verify a self-map in that box.
    # A strict contraction also proves the preconditioner nonsingular.
    radius = max(10**16, 4 * max(abs(v).hi for v in matvec(R, g)))
    for _ in range(6):
        outer = [t + I(-radius, radius) for t in center]
        _, Jbox, _ = evaluate(outer, bars, F)
        box, error, lip = enclose(center, g, Jbox, R)
        if error.hi < radius:
            break
        radius = 2 * error.hi
    assert error.hi < radius
    residual = imax(*map(abs, g)) / norm
    pos(V("1e-6") - residual)
    _, _, states = evaluate(box, bars, F, True)
    p = cartesian(box)
    # Confirm every individual nodal equation independently of the reduced
    # coordinates, including both tangential reactions at each offset.
    G = [[ZERO] * 3 for _ in p]
    for i, j, h, A, E, L0, L, N in states:
        c, s = trig(2 * m, h)
        r, z = p[i]
        t, y = p[j]
        for d, i1, v1, i2, v2 in [
            (0, i, r - c * t, j, t - c * r),
            (1, i, -s * t, j, s * r),
            (2, i, z - y, j, y - z),
        ]:
            G[i1][d] += N * v1 / L
            G[i2][d] += N * v2 / L
    eq = []
    for i, (x, y, z) in enumerate(G):
        a, b = v["loads"][i]["force"] if i < 5 else [ZERO, ZERO]
        for diff in (x - a / m, y, z - b / m):
            assert diff.lo <= 0 <= diff.hi, (i, diff)
            eq.append(abs(diff))
    nodal = imax(*eq) / norm
    pos(V("1e-6") - nodal)
    moment = m * sum(L * N for i, j, h, A, E, L0, L, N in states)
    external = sum(
        r * load["force"][0] + z * load["force"][1]
        for (r, z), load in zip(p, v["loads"])
    )
    err = abs(moment - external) / v["energy"]
    pos(V("1e-6") - err)
    nominal = [(V(r) / 10**6, V(z) / 10**6) for r, z, w, h in q["packs_um"]]
    offset = imax(
        *(((x - r).sq() + (y - z).sq()).sqrt() for (x, y), (r, z) in zip(p, nominal))
    )
    pos(V(q["registration_um"]) / 10**6 - offset)
    drift = imax(*(abs(b - a - d) for a, b, d in zip(x0, box, du)))
    # Complete virial includes the transverse pickup within each beam and
    # the registration difference between applied resultants and the pins.
    aux = v["work"] - external
    virial = abs((moment + aux) / v["energy"] - 1)
    pos(V(".12") - imax(virial, abs(moment / v["energy"] - 1)))
    checks = dict(
        root_radius_m=error,
        outer_radius_m=I(radius, radius),
        contraction=lip,
        residual_at_center=residual,
        nodal_residual=nodal,
        work_residual=err,
        loaded_virial=virial,
        loaded_frame_virial=abs(moment / v["energy"] - 1),
        linear_error_m=linear_error,
        linear_contraction=linear_lip,
        registration_m=offset,
        linear_difference_m=drift,
    )
    return p, states, checks, du


def bar_checks(q, p, states):
    m = q["sectors"]
    masses = {k: ZERO for k in ("rim", "spoke", "strut", "hub")}
    tension = []
    stress = []
    buckling = []
    gauge = []
    sign = []
    radius = []
    top = []
    tangent = []
    for i, j, h, A, E, L0, L, N in states:
        r, z = p[i]
        t, y = p[j]
        u = (A / PI).sqrt()
        radius.append(imax(r, t) + u)
        top.append(imax(abs(z), abs(y)) + u)
        if E == ET:
            pos(-N)
            pos(A - V(".0001"))
            stress.append(-N / (A * SIGC))
            pieces = 2 if h == 1 and "fork_um" in q else 1
            pos(A / pieces - V(".0001"))
            buckling.append(-4 * N * pieces * SF * L0.sq() / (PI * E * A.sq()))
            g = V(min(min(q["packs_um"][s][2:]) for s in (i, j))) / 2000000
            gauge.append(-4 * N * SF * L0.sq() / (PI.sq() * E * A * g.sq()))
            kind = "strut"
            if pieces == 2:
                arm = V(q["fork_um"]) / 1000000
                radius.append(imax(r, t) + arm + (A / (2 * PI)).sqrt())
        else:
            pos(N)
            sign.append(N)
            tension.append(N / (A * SIGT))
            kind = "rim" if i == j else "hub" if i >= 5 else "spoke"
        masses[kind] += m * A * imax(L, L0) * (4420 if E == ET else 1570)
        # dN/dL = EA/L0. The input to the tangent builder is L dN/dL.
        tangent.append((i, j, h, N, A * E + N))
    values = dict(
        tension=imax(*tension),
        compression=imax(*stress),
        euler=imax(*buckling),
        gauge=imax(*gauge),
        min_tension_N=imin(*sign),
    )
    pos(1 - imax(*[values[k] for k in ("tension", "compression", "euler", "gauge")]))
    return values, masses, tangent, imax(*radius), imax(*top)
