"""A priced fork and eight-section Ti rib option for O2d.

One chirality of the staggered columns runs down the center. Each bar
of the other chirality splits into equal parallel legs, with equal loads.
"""

from fractions import Fraction as Q
import json

from certificate import V, S, PI, imax, imin, pos, SIGT, SIGC, SF, C
from brace_bound import trig
from wheel_equilibrium import equilibrium, read_bars
from wheel_magnetic import geometry, magnetic


def cross(a, b):
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


def length(x):
    return sum(y.sq() for y in x).sqrt()


def requirements(q, p, states):
    """Check each half of a radial crosshead at both limiting sections."""
    m = q["sectors"]
    c, s = trig(2 * m, 1)
    ca, sa = trig(4 * m, 1)
    arm = V(q["fork_um"]) / 10**6
    end = [[] for _ in range(5)]
    for i, j, h, A, E, L0, L, N in states:
        if i >= j or j >= 5 or h != 1:
            continue
        # The two legs are parallel translations of the original axis.
        # Radial shifts point in the mid-azimuth of each slant.
        pos(arm - (A / PI).sqrt() - (A / (2 * PI)).sqrt())
        for a, b, side in ((i, j, 1), (j, i, -1)):
            r, z = p[a]
            t, y = p[b]
            F = [N * x / (2 * L) for x in (t * c - r, side * s * t, y - z)]
            end[a].append((side, F))
    for i, loads in enumerate(end):
        F = [sum(v) for v in zip(*(f for side, f in loads))]
        moments = []
        for offset in [arm * ca, V(0)]:
            values = [cross((offset, side * arm * sa, V(0)), f) for side, f in loads]
            moments.append(length([sum(v) for v in zip(*values)]))
        # Across the intervening crosshead the moment is affine, so its
        # norm is convex. Include full direct normal stress in addition.
        width = 2 * (V(q["packs_um"][i][0]) / 10**6 - arm) * s
        pos(width)
        f = C * abs(F[0]) / (width * SIGT)
        b = 6 * C * imax(*moments) / (width * SIGT)
        need = (f + (f.sq() + 4 * b).sqrt()) / 2
        yield need, width, f, b


def area_requirements(q, v):
    x, _ = geometry(q["packs_um"])
    m = q["sectors"]
    sizes = []
    for i, ((r, z, w, h), load) in enumerate(zip(x, v["loads"])):
        g = imin(h, w) / 2
        row = []
        for j, profile in enumerate(load["profiles"]):
            L = w if j < 2 else h
            peak = imax(*profile) / m
            minimum = imax(
                V(".0001"),
                (4 * peak * SF * L.sq() / (PI * 107000000000)).sqrt(),
                4 * peak * SF * L.sq() / (PI.sq() * 107000000000 * g.sq()),
            )
            row.append([imax(minimum, f / (m * SIGC)) for f in profile])
        sizes.append(row)
    return sizes


def roundup(x, gain, unit):
    return -((-((x * V(gain)).hi * unit)) // S)


def size_joint(design, grids):
    # Sizing is separate from acceptance. The verifier starts with the
    # rounded design, never reuses the loads or resizes a single part.
    q = json.loads(json.dumps(design), parse_float=Q)
    maxr = imax(
        *[
            (A / PI).sqrt() + (A / (2 * PI)).sqrt()
            for i, j, h, A, E, c, L0 in read_bars(q)[1]
            if i < j < 5
        ]
    )
    q["fork_um"] = 1000 * roundup(maxr + V(".013"), "1", 1000)
    heads = []
    profiles = []
    for k in grids:
        v = magnetic(q["packs_um"], q["drives_At"], k)
        p, states, _, _ = equilibrium(q, v)
        heads.append([t for t, w, f, b in requirements(q, p, states)])
        profiles.append(area_requirements(q, v))
        print("fork sizing", k, flush=True)
    design["fork_um"] = q["fork_um"]
    design["crosshead_10um"] = [
        roundup(imax(*(x[j] for x in heads for j in (i, 4 - i))), "1.02", 100000)
        for i in range(5)
    ]
    profiles_int = [
        [
            [
                roundup(imax(*(g[i][j][k] for g in profiles)), "1.012", 10**7)
                for k in range(8)
            ]
            for j in range(4)
        ]
        for i in range(5)
    ]
    design["ribs_area_01mm2"] = profiles_int


def head_check(q, p, states):
    m = q["sectors"]
    depths = q["crosshead_10um"]
    assert len(depths) == 5 and depths == depths[::-1]
    assert type(q["fork_um"]) is int and 0 < q["fork_um"] <= 500000
    arm = V(q["fork_um"]) / 10**6
    mass = V(0)
    usage = []
    for i, (need, w, f, b) in enumerate(requirements(q, p, states)):
        assert type(depths[i]) is int and depths[i] > 0
        d = V(depths[i]) / 100000
        pos(d - need)
        pos(V(q["packs_um"][i][2]) / 10**6 - 2 * arm)
        pos(V(q["packs_um"][i][3]) / 10**6 - d)
        usage.append(f / d + b / d.sq())
        mass += m * 2 * arm * w * d * 1570
    pos(1 - imax(*usage))
    return imax(*usage), mass
