"""Design search for hub and rim frames with staggered compression struts.
All mechanical forces and lengths of each candidate correspond to one state.
Use the separate interval verifier to test fixed hardware at other loads.
"""

from math import pi, tau, sin, cos
import numpy as np

from axis_model import critical
from zigzag import EC, ET, ST, SC, stagger, equilibrate, sizes, unloaded
from common import HERE, table
from graded import build, response, field
from shared import tangent


def distribute(r, z, m, force, hub, bias=None):
    n = len(r)
    radial = equilibrate(r, z, m, force)[0] * 2 * sin(pi / m)
    if np.min(radial) <= 0:
        return None
    # Symmetric split. Balance at both hub node classes. For even n their
    # radial components match by symmetry, leaving one axial equation.
    # For odd n the axial equations close and we match radial sums.
    target = radial[: (n + 1) // 2]
    if bias is not None:
        target = target * bias
    h = np.zeros_like(target)
    for i in range(0, n, 2) if n % 2 == 0 else range(n):
        h[min(i, n - 1 - i)] += z[i] / (r[i] - hub) if n % 2 == 0 else (-1) ** i
    x = target - h * (target @ h) / (h @ h)
    if np.min(x) <= 0:
        return None
    y = np.r_[x, x[: n - len(x)][::-1]]
    return y / np.max(y / radial)


def em_price(s, m, fill=None):
    r, z, w, h, force, gross, torque, amps, peak = [
        s[k] for k in ("r", "z", "w", "h", "force", "gross", "torque", "amps", "peak")
    ]
    a = pi / m
    L = 2 * r * sin(a)
    bearing = 1.25 * gross / (w * L * m)
    strain = 1e-4 / (2 * r - np.hypot(w, h)) + bearing / 65e9
    need = amps / (0.85 * w * h * np.maximum(1.0, critical(peak, strain)))
    if fill is None:
        fill = max(0.05, np.max(need))
    volume = tau * r @ (w * h)
    torque_span = abs(sin(a) / a * torque - r * (sin(a) / a - cos(a)) * force[:, 1])
    depth = np.sqrt(6 * (1.25 * gross * L / 4 + torque_span) / (m * w * ST))
    return dict(
        fill=fill,
        required=max(need),
        bearing=max(bearing),
        strain=max(strain),
        conductor=volume * 8500 * fill,
        matrix=volume * 1500 * (1 - fill),
        beam=1570 * m * L @ (w * depth),
        depth=depth,
        local=s["compression"] * 4420 / SC + s["tension"] * 1570 / ST,
    )


def schedule(s, m, hub, share, gain=1.012, bias=None, all_modes=False, split=False,
             rim_scale=1.0):
    r, z, w, h, force = [s[k] for k in ("r", "z", "w", "h", "force")]
    n = len(r)
    rate = distribute(r, z, m, force, hub, bias)
    if rate is None:
        return None
    radial = share * rate
    spokes = radial * np.hypot(r - hub, z) / (r - hub)
    transfer = np.column_stack([radial, radial * z / (r - hub)])
    balance = force - m * transfer
    H, C = equilibrate(r, z, m, balance)
    if min(H) <= 0 or max(C) >= 0:
        return None
    a = pi / m
    hubload = radial[::2].sum() / (2 * sin(a / 2))
    assert abs(radial[::2].sum() - radial[1::2].sum()) < 1e-5
    assert abs(transfer[::2, 1].sum()) < 1e-5
    # Set bar stiffnesses by working back from the loaded equilibrium to a
    # single unstressed geometry. This then fixes spoke strains and sections.
    ah, at = sizes(r, z, m, balance, h)
    if split:
        # Matched axial stiffness in the two angular directions. One uses
        # paired half-area columns. Each passes Euler independently.
        L = stagger(r, z, m)[-1]
        at = np.maximum(at, np.sqrt(8 * (-C) * 1.5 * L**2 / (pi * ET)))
    # A small change in free rim radii changes spoke stiffness strongly.
    ah *= gain * rim_scale
    at *= gain
    radius, levels = unloaded(r, z, m, balance, ah, at)
    hub0 = hub / (1 + ST / (EC * gain))
    P = np.vstack([np.column_stack([r, z]), [[hub, 0.0], [hub, 0.0]]])
    X = np.vstack([np.column_stack([radius, levels]), [[hub0, 0.0], [hub0, 0.0]]])
    edges = []
    cost = dict(rims=0.0, spokes=0.0, struts=0.0, hub=0.0)

    def edge(i, j, step, N, kind):
        def length(p):
            x, b = p[i]
            y, c = p[j]
            return np.sqrt(
                (x - y) ** 2 + 4 * x * y * sin(step * a / 2) ** 2 + (b - c) ** 2
            )

        L, L0 = length(P), length(X)
        E = EC if N > 0 else ET
        A = N / (E * (L / L0 - 1))
        cost[kind] += m * A * max(L, L0) * (1570 if N > 0 else 4420)
        edges.append((i, j, step, N, A, E, L))

    for i in range(n):
        edge(i, i, 2, H[i], "rims")
        edge(i, n + i % 2, 0, spokes[i], "spokes")
        if i:
            for side in (-1, 1):
                edge(i - 1, i, side, C[i - 1], "struts")
    for side in (-1, 1):
        edge(n, n + 1, side, hubload, "hub")
    if min(e[4] for e in edges) <= 0:
        return None
    width = 2 * np.sqrt(np.max([e[4] for e in edges if e[1] >= n and e[0] < n]) / pi)
    clear = 2 * hub * sin(a / 2) - width
    ev = None
    if all_modes is not None:
        ks = np.arange(m // 2 + 1 if all_modes else min(21, m // 2 + 1))
        ev = tangent(m, P, edges, ks)
    return dict(
        edges=edges,
        P=P,
        X=X,
        ev=ev,
        cost=cost,
        clear=clear,
        stress=max(N / A for i, j, k, N, A, E, L in edges if N > 0) / ST,
    )


def assess(s, m, hub, share, gain=1.012, bias=None, all_modes=False):
    p = em_price(s, m)
    v = schedule(s, m, hub, share, gain, bias, all_modes)
    if v is None:
        return None
    total = p["conductor"] + p["matrix"] + p["beam"] + sum(v["cost"].values())
    out = dict(
        m=m,
        hub_m=hub,
        share=share,
        gain=gain,
        fill=p["fill"],
        bearing=p["bearing"] / 1e6,
        pressure=s["pressure"] / 1e6,
        virial=s["node_moment"] / s["energy"] - 1,
        stress=v["stress"],
        clearance_mm=v["clear"] * 1e3,
        pack_t=(p["conductor"] + p["matrix"]) / 1000,
        beam_t=p["beam"] / 1000,
        **{k + "_t": x / 1000 for k, x in v["cost"].items()},
        internal_t=p["local"] / 1e3,
        score=s["energy"] / 3600 / total,
        with_internal=s["energy"] / 3600 / (total + p["local"]),
    )
    if v["ev"] is not None:
        out.update(min_MN_m=min(v["ev"]), mode=int(np.argmin(v["ev"])))
    return out


def initial():
    rows = []
    for n in range(3, 7):
        a = (n + 1) // 2
        for width, h in [
            (min(2.0, 6.0 / n), 0.43),
            (min(2.0, 6.5 / n), 0.36),
            (min(2.0, 5.55 / n), 0.47),
        ]:
            design = build(
                n,
                [width] * a,
                [h] * a,
                [0.0] * a,
                [0.015] * (n // 2),
                [0.965] + [1.0] * (a - 1),
            )
            s = field(response(design, 16), design["drive"])
            best = None
            for m in [128, 160, 192, 224, 248, 272, 320]:
                for hub in [6.0, 8.0, 10.0, 12.0]:
                    for frac in [0.45, 0.6, 0.75, 0.9]:
                        b = assess(s, m, hub, frac)
                        if b is None:
                            continue
                        rows.append(dict(n=n, w=width, h=h, **b))
                        if (
                            b["min_MN_m"] > 0.025
                            and b["clearance_mm"] > 1.0
                            and b["stress"] < 1.0
                            and (
                                best is None
                                or best["with_internal"] < b["with_internal"]
                            )
                        ):
                            best = b
            print(
                n,
                width,
                h,
                [
                    round(float(best[k]), 4)
                    for k in (
                        "m",
                        "hub_m",
                        "share",
                        "score",
                        "with_internal",
                        "pressure",
                        "virial",
                        "min_MN_m",
                    )
                ]
                if best
                else None,
                flush=True,
            )
    table(HERE / "wheel_initial.csv", rows)


if __name__ == "__main__":
    initial()
