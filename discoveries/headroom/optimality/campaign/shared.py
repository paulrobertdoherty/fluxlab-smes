"""Screen a common hub in a four-ring staggered frame."""

import numpy as np
from math import pi, cos, sin

from zigzag import EC, ET, ST, sizes, equilibrate, uniform, price
from common import HERE, table


def topology(m, r, z, f, h, hub, fraction, gain=1.01):
    # Two phases alternate. At each hub station, the meridian sees the
    # bottom end and opposite intermediate ring, or the mirror.
    H, _ = equilibrate(r, z, m, f)
    theta = pi / m
    radial = 2 * sin(theta) * H
    q = radial[1] * fraction / (r[1] - hub)
    outer = q * abs(z[1] / z[0])
    mult = np.array([outer, q, q, outer])
    transfer = np.column_stack([mult * (r - hub), mult * z])
    load = f - transfer * m
    H, C = equilibrate(r, z, m, load)
    if min(H) <= 0:
        return None
    ah, at = sizes(r, z, m, load, h)
    hub_hoop = (transfer[0, 0] + transfer[1, 0]) / (2 * sin(theta / 2))
    P = np.vstack([np.column_stack([r, z]), [[hub, 0.0], [hub, 0.0]]])
    edges = []

    def add(i, j, h, N, A=None):
        t, u = P[i]
        b, w = P[j]
        L = np.sqrt((t - b) ** 2 + 2 * t * b * (1 - cos(h * theta)) + (u - w) ** 2)
        area = N * gain / ST if A is None else A
        E = EC if N > 0 else ET
        edges.append((i, j, h, N, area, E, L))

    for i in range(4):
        add(i, i, 2, H[i])
        add(i, 4 + i % 2, 0, mult[i] * np.hypot(r[i] - hub, z[i]))
        if i:
            for side in (-1, 1):
                add(i - 1, i, side, C[i - 1], at[i - 1] * 1.01)
    for side in (-1, 1):
        add(4, 5, side, hub_hoop)
    return P, edges


def tangent(m, pins, edges, ks):
    n = len(pins)
    A = np.zeros((len(ks), 3 * n, 3 * n))
    B = np.diag([1, 1j, 1])
    for i, j, h, N, area, E, L in edges:
        angle = h * pi / m
        c, s = cos(angle), sin(angle)
        r, z = pins[i]
        t, y = pins[j]
        rot = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
        d = np.array([r - c * t, -s * t, z - y])
        K = ((E * area - N) * np.outer(d, d) / L**2 + N * np.eye(3)) / L
        u = slice(3 * i, 3 * i + 3)
        v = slice(3 * j, 3 * j + 3)
        A[:, u, u] += (B.conj() @ K @ B).real
        A[:, v, v] += (B.conj() @ rot.T @ K @ rot @ B).real
        cross = (np.exp(1j * ks[:, None, None] * angle) * (B.conj() @ K @ rot @ B)).real
        A[:, u, v] -= cross
        A[:, v, u] -= cross.transpose(0, 2, 1)
    e = np.linalg.eigvalsh(A) / 1e6
    ev = e[:, 0].copy()
    for i in np.flatnonzero(ks < 2):
        assert min(abs(e[i])) < 1e-5
        ev[i] = min(np.delete(e[i], np.argmin(abs(e[i]))))
    return ev


def screen(s):
    r, z, h, f = [s[k] for k in ["r", "z", "h", "force"]]
    rows = []
    for m in [104, 128, 152, 168, 184, 200, 224, 248]:
        p = price(m, **s, full=False)
        best = None
        for hub in [1.5, 2.5, 4.0, 6.0, 8.0, 10.0]:
            for share in [0.45, 0.6, 0.75, 0.85, 0.9, 0.95, 0.99]:
                for over in [1.012, 1.1, 1.2, 1.3, 1.45, 1.6, 1.9]:
                    P, edges = topology(m, r, z, f, h, hub, share, over)
                    ev = tangent(m, P, edges, np.arange(21))
                    mass = m * sum(
                        (1570 if N > 0 else 4420) * A * L
                        for i, j, k, N, A, E, L in edges
                    )
                    kg = mass + 1e3 * (p["pack_t"] + p["beam_t"])
                    row = dict(
                        m=m,
                        hub=hub,
                        share=share,
                        over=over,
                        structure=mass,
                        score=36674233 / kg,
                        minimum=min(ev),
                        mode=np.argmin(ev),
                    )
                    rows.append(row)
                    if min(ev) > 0.001:
                        if best is None or best["score"] < row["score"]:
                            best = row
                        break
        print(m, best, flush=True)
    return rows


if __name__ == "__main__":
    table(HERE / "shared.csv", screen(uniform(drive=[0.989, 1.0, 1.0, 0.989])))
