"""Circular transverse grid search. Exact cell sums in floating point.

Identical height cells let us reuse the same vertical displacements across
rows. Mixed heights are allowed in the screen and use direct cross sums.
A single core per grid is taken from the smallest w+h.
"""

from math import tau
import numpy as np
from scipy.special import ellipk, ellipe

from axis_model import E0, MU
from zigzag import summarize


def value(r, a, d, e):
    s = d * d + e * e
    q = (r + a) ** 2 + s
    t = (r - a) ** 2 + s
    m = 4 * r * a / q
    K, E = ellipk(m), ellipe(m)
    M = MU * np.sqrt(a * r / m) * ((2 - m) * K - 2 * E)
    G = MU / (tau * np.sqrt(q))
    Br = G * d / r * (-K + (a * a + r * r + s) * E / t)
    Bz = G * (K + (a * a - r * r - s) * E / t)
    return np.stack([M, Br, Bz])


def pair(r, a, z, h, g, k, e, offset):
    if h == g:
        # k x k output, all source radii summed. Chunk vertical differences.
        rows = []
        chunk = max(2, 250000 // k**2)
        d = z + np.arange(1 - k, k) * h / k
        for i in range(0, len(d), chunk):
            x = value(
                r[None, :, None], a[None, None, :], d[i : i + chunk, None, None], e
            )
            rows.append(x.sum(-1))
        prefix = np.cumsum(np.concatenate(rows, axis=1), axis=1)
        merged = prefix[:, k - 1 :, :].copy()
        merged[:, 1:, :] -= prefix[:, :-k, :]
        return merged / k**2
    d = z + offset[:, None] * h - offset[None, :] * g
    return (
        value(
            r[None, None, :, None], a[None, None, None, :], d[:, :, None, None], e
        ).sum((2, 4))
        / k**2
    )


def response(design, k):
    r, z, w, h = [np.asarray(design[key], float) for key in ("r", "z", "w", "h")]
    n = len(r)
    assert all(np.allclose(v, v[::-1], rtol=0.0, atol=1e-12) for v in (r, w, h))
    assert max(abs(z + z[::-1])) < 1e-12
    assert (np.diff(z) > 0).all()
    e = 0.2235 * (w + h).min() / k
    offsets = (np.arange(k) + 0.5) / k - 0.5
    rx = r[:, None] + w[:, None] * offsets
    zx = z[:, None] + h[:, None] * offsets
    p = np.stack(np.broadcast_arrays(rx[:, None, :], zx[:, :, None]), axis=3)
    data = np.empty((n, n, 3, k, k))
    seen = {}
    for i in range((n + 1) // 2):
        for j in range(n):
            key = r[i], r[j], w[i], w[j], h[i], h[j], round(abs(z[i] - z[j]), 12)
            if key not in seen:
                seen[key] = pair(
                    rx[i], rx[j], abs(z[i] - z[j]), h[i], h[j], k, e, offsets
                )
            x = seen[key]
            if i < j:
                data[i, j] = x[:, ::-1, :]
                data[i, j, 1] *= -1
            else:
                data[i, j] = x
        if i != n - 1 - i:
            data[n - 1 - i] = data[i, ::-1, :, ::-1, :]
            data[n - 1 - i, :, 1] *= -1
    return r, z, w, h, p, data


def field(cache, drive, normalized=True):
    r, z, w, h, p, data = cache
    k = p.shape[1]
    a = np.array(drive, dtype=float)
    n = len(r)
    raw = np.einsum("ijcab,j->ciab", data, a)
    energy = 0.5 * raw[0].mean((1, 2)) @ a
    if normalized:
        scale = (E0 / energy) ** 0.5
        a *= scale
        raw *= scale
        energy = E0
    b = np.hypot(raw[1], raw[2])
    j = np.broadcast_to(a[:, None, None] / k**2, (n, k, k))
    F = (tau * p[:, :, :, 0] * j)[:, :, :, None] * np.stack([raw[2], -raw[1]], axis=-1)
    s = summarize(p.reshape(-1, 2), j.ravel(), b.ravel(), F.reshape(-1, 2), r, z, w, h)
    # A second check of local loads. For each Cartesian component, cut
    # from the edge toward the loaded station on the same side.
    compression = 0.0
    tension = 0.0
    pressure = 0.0
    ribs = []
    for axis, dim, other in [(0, w, h), (1, h, w)]:
        f = F[:, :, :, axis].sum(axis=1 + axis)
        for side in (-1, 1):
            y = side * np.cumsum(f[:, ::-side][:, : k // 2], axis=1)
            dx = np.full(k // 2, 1.0 / k)
            dx[-1] /= 2
            compression += dim @ (np.maximum(-y, 0.0) @ dx)
            tension += dim @ (np.maximum(y, 0.0) @ dx)
            pressure = max(pressure, (np.max(abs(y), axis=1) / (tau * r * other)).max())
            ribs.append(np.max(abs(y), axis=1))
    assert abs(s["moment"] - s["node_moment"] + compression - tension) < 5.0
    s.update(
        energy=energy,
        compression=compression,
        tension=tension,
        pressure=pressure,
        ribs=np.stack(ribs, axis=1),
    )
    return s


def reflect(x, n):
    return np.r_[x, x[: n - len(x)][::-1]]


def build(n, width, height, inset, gaps, ratio, edge=19.97):
    w, h, step, a = [
        reflect(np.array(x, dtype=float), n) for x in (width, height, inset, ratio)
    ]
    r = edge - 0.5 * np.hypot(w, h) - step
    diag = np.hypot(w, h)
    dz = np.sqrt(
        ((diag[:-1] + diag[1:]) / 2 + reflect(np.array(gaps), n - 1)) ** 2
        - np.diff(r) ** 2
    )
    z = np.cumsum(np.r_[0.0, dz])
    z -= z[-1] / 2
    return dict(
        r=r.tolist(), z=z.tolist(), w=w.tolist(), h=h.tolist(), drive=a.tolist()
    )


def test():
    from zigzag import uniform

    d = build(4, [1.75] * 2, [0.34] * 2, [0.0, 0.0], [0.012] * 2, [0.989, 1.0])
    for k in (6, 8):
        s = field(response(d, k), d["drive"])
        ref = uniform(k=k, drive=d["drive"])
        for key, y in ref.items():
            assert np.allclose(s[key], y, rtol=1e-8, atol=1e-6), key
        print(k, s["compression"] / 1e9, s["tension"] / 1e9, s["pressure"] / 1e6)


if __name__ == "__main__":
    test()
