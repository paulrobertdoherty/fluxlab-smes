"""Numerical O2d ranking. Only the separate fixed-hardware verifier accepts a design."""

from math import pi, tau

import numpy as np
from scipy.optimize import root

from circles import expand
from axis_model import E0, critical
from graded import build, field
from shared import tangent
from wheel import em_price, schedule

REGISTRATION_UM = 3000
# The existing size_joint adds 13 mm. Budget two more for the facing legs.
EXTRA_ARM_UM = 2000


def geometry(x):
    """Outer, inner and central widths, height, three insets, two gaps (m)."""
    d = build(5, x[:3], [x[3]] * 3, x[4:7], x[7:9], [1.] * 3, edge=20.)
    return np.rint(np.array([d[key] for key in "rzwh"]).T * 1e6).astype(int).tolist()


def frame(x):
    hub, share, bias, count, gain = x[9:]
    return dict(m=int(round(count / 4)) * 4, hub=round(float(hub), 6),
                share=float(share), bias=[float(bias), 1., 1.], gain=float(gain), split=True)


def grade(c, m):
    """Balance the three distinct required fill fractions at the target energy."""
    r, z, w, h, p, coeff = c
    # Fold the symmetric sources. Equal drives in each reflected pair.
    a = coeff[:3]
    mix = np.stack((a[:, 0] + a[:, 4], a[:, 1] + a[:, 3], a[:, 2]), axis=1)
    mutual = mix[:, :, 0].mean((2, 3))
    area = w[:3] * h[:3]
    span = 2 * r[:3] * np.sin(pi / m)
    bend = .0001 / (2 * r[:3] - np.hypot(w[:3], h[:3]))

    def residual(x):
        amps = np.array([*x, 1.])
        amps *= np.sqrt(2 * E0 / ((amps * [2, 2, 1]) @ mutual @ amps))
        br, bz = np.einsum("ijcab,j->ciab", mix[:, :, 1:], amps)
        b = np.sqrt(br**2 + bz**2)
        peak = b.max((1, 2)) + 2e-7 * amps / np.sqrt(area / pi)
        gross = (tau * p[:3, :, :, 0] * b).mean((1, 2)) * amps
        strain = bend + 1.25 * gross / (m * span * w[:3] * 65e9)
        capacity = area * critical(peak, strain)
        if min(capacity) <= 0:
            raise ValueError("No current margin")
        need = amps / capacity
        return need[:2] / need[-1] - 1

    result = root(residual, [1.06, 1.04])
    if not result.success or min(result.x) <= 0 or max(abs(result.fun)) > 1e-7:
        raise ValueError("Current grading did not converge")
    return np.r_[result.x, 1., result.x[::-1]]


def spectrum(v, m, full):
    # shared.tangent expects L*dN/dL = EA + N for the free-length law.
    edges = [(i, j, h, n, a * e + n, 1, l) for i, j, h, n, a, e, l in v["edges"]]
    return tangent(m, v["P"], edges, np.arange(m // 2 + 1 if full else 10))


def ribs(s, c, m):
    """Estimate the eight zones of each of the four stepped Ti ribs per ring."""
    r, z, w, h, p, data = c
    k = p.shape[1]
    br, bz = np.einsum("ijcab,j->ciab", data[:, :, 1:], s["amps"])
    factor = tau * p[:, :, :, 0] * s["amps"][:, None, None] / k**2
    force = np.stack(((factor * bz).sum(1), (-factor * br).sum(2)), axis=1)
    cuts = np.stack((force, force[:, :, ::-1]), axis=2).reshape(5, 4, k)
    profile = np.abs(np.cumsum(cuts[:, :, :k // 2], axis=2))
    peak = profile.max(-1)
    step = k // 16
    zones = profile.reshape(5, 4, 8, step).max(-1)
    # Include the incoming half-cell at every transition.
    zones[:, :, 1:] = np.maximum(zones[:, :, 1:], profile[:, :, step - 1:-1:step])
    length = np.stack((w, w, h, h), axis=1)
    gauge = np.minimum(w, h)[:, None] / 2
    load = 4 * peak * 1.5 * length**2 / (m * pi * 107e9)
    minimum = np.maximum(.0001, np.maximum(np.sqrt(load), load / (pi * gauge**2)))
    area = np.maximum(minimum[:, :, None], zones / (m * 552e6)) * 1.012
    pressure = max(np.max(peak[:, :2] / (tau * (r - w / 2) * h)[:, None]),
                   np.max(peak[:, 2:] / (tau * r * w)[:, None]))
    return 4420 * m / 2 * np.sum(length * area.mean(-1)), pressure


def heads(v, m):
    """Approximate the two moment checks in wheel_joint.requirements."""
    r, z = v["P"].T
    a = pi / m
    radius = max(np.sqrt(e[4] / pi) for e in v["edges"] if e[3] < 0)
    arm = radius * (1 + np.sqrt(.5)) + .0135 + EXTRA_ARM_UM / 1e6
    force = np.zeros((5, 3))
    moment = np.zeros((2, 5, 3))
    for i, j, step, n, area, modulus, length in v["edges"]:
        if n > 0 or step < 0:
            continue
        for x, y, sign in ((i, j, 1), (j, i, -1)):
            f = np.array([r[y] * np.cos(a) - r[x], sign * r[y] * np.sin(a),
                          z[y] - z[x]]) * (n / (2 * length))
            force[x] += f
            offset = sign * arm * np.sin(a / 2)
            moment[:, x] += np.cross([[arm * np.cos(a / 2), offset, 0.],
                                      [0., offset, 0.]], f)
    width = 2 * (r[:5] - arm) * np.sin(a)
    direct = 1.25 * np.abs(force[:, 0]) / (width * 1312e6)
    bend = 6 * 1.25 * np.linalg.norm(moment, axis=2).max(0) / (width * 1312e6)
    depth = .5 * (direct + np.sqrt(direct**2 + 4 * bend))
    return 1570 * m * 2 * arm * (depth @ width) * 1.02


def window(c, v, m):
    """Floating version of wheel_takeup's synchronized window test."""
    r, z, w, h = c[:4]
    r0, z0 = v["X"][:5].T
    slope2 = 8 / 3 * (1 - np.sqrt(1 - 3 * (r - r0) / (r0 - w / 2)))
    height = h * np.sqrt(1 + slope2 * (1 + 1 / m**2)) + 2 * np.sqrt(slope2) * (r + w / 2) / m
    rad = np.hypot(w, height) / 2
    chord = np.maximum(r[:-1], r[1:]) * (tau / 1024)**2 / 4
    sep = np.minimum(np.diff(z), np.diff(z0)) - rad[:-1] - rad[1:] - chord
    return min(np.min(20 - r - rad), min(sep))


def rank(x, half):
    c = expand(geometry(x), half)
    params = frame(x)
    m = params["m"]
    try:
        ratio = grade(c, m)
    except ValueError:
        return {"reject": "grading"}
    s = field(c, ratio)
    v = schedule(s, all_modes=None, **params)
    if v is None or v["stress"] >= .997 or v["clear"] < .020:
        return {"reject": "frame"}
    gap = window(c, v, m)
    if gap < .001:
        return {"reject": "window"}
    p = em_price(s, m)
    rib, pressure = ribs(s, c, m)
    if (max(pressure, p["bearing"]) > 98e6 or p["required"] + .0018 >= .95
            or abs(s["node_moment"] / E0 - 1) > .116):
        return {"reject": "loads"}
    full = half.shape[-1] == 128
    low = min(spectrum(v, m, full))
    if low <= 0:
        return {"reject": "unstable"}
    delta = 6 * REGISTRATION_UM * 1e-6 * s["gross"] / (m * s["w"] * 1312e6)
    depth = 1.008 * np.sqrt(p["depth"]**2 + delta)
    beam = 1570 * m * 2 * np.sin(pi / m) * np.sum(s["w"] * depth * s["r"])
    # Price the fill allowance plus half a rounding unit.
    winding = (p["conductor"] + p["matrix"]
               + tau * (s["r"] @ (s["w"] * s["h"])) * .00185 * 7000)
    mass = sum(v["cost"].values()) + rib + heads(v, m) + beam + winding
    if not np.isfinite([mass, low, gap]).all():
        raise ArithmeticError("Nonfinite score")
    # Adjacent even and odd spokes at the free hub. Full segment routing is
    # checked independently, after rounding and solving the loaded states.
    radii = [np.sqrt(e[4] / pi) for e in v["edges"] if e[0] < 5 <= e[1]]
    pitch = 2 * v["X"][5, 0] * np.sin(pi / (2 * m))
    hub_gap = pitch - max(radii[::2]) - max(radii[1::2])
    return dict(estimate_Wh_kg=E0 / 3600 / mass, estimate_kg=mass,
                min_MN_m=low, hub_gap_m=hub_gap, window_m=gap, required_fill=p["required"])
