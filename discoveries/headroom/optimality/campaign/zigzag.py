"""O2d trial — stagger the mechanical stations by half a sector.

Struts only connect adjacent rings. One beam and one distinct tension bar
span each neighboring pair of stations on a winding. Units N, kg, m.
"""

from math import pi, tau, sin, cos
import numpy as np

from axis_model import E0, critical
from common import HERE, table
from transverse import uniform_field
from axis_model import case

EC = 164e9
ET = 107e9
ST = 1312e6
SC = 552e6


def stagger(r, z, m):
    c = cos(pi / m)
    d = r[:-1] - c * r[1:]
    e = r[1:] - c * r[:-1]
    b = np.diff(z)
    L = np.sqrt(np.diff(r) ** 2 + 2 * (1 - c) * r[1:] * r[:-1] + b**2)
    return d, e, b, L


def equilibrate(r, z, m, force):
    d, e, b, L = stagger(r, z, m)
    q = -np.cumsum(force[:, 1])[:-1] / (2 * m * b)
    h = (force[:, 0] / m - 2 * (np.r_[q * d, 0.0] + np.r_[0.0, q * e])) / (
        2 * sin(pi / m)
    )
    return h, q * L


def sizes(r, z, m, force, height):
    H, T = equilibrate(r, z, m, force)
    d, e, b, L = stagger(r, z, m)
    g = np.minimum(height[:-1], height[1:]) / 2
    Ah = H / ST
    At = np.maximum.reduce(
        [
            np.ones_like(T) * 0.0001,
            -T / SC,
            -4 * T * 1.5 * L**2 / (pi**2 * ET * g**2),
            np.sqrt(4 * abs(T) * 1.5 * L**2 / (pi * ET)),
        ]
    )
    return Ah, At


def unloaded(r, z, m, force, Ah, At):
    H, T = equilibrate(r, z, m, force)
    L = stagger(r, z, m)[-1]
    r0 = r / (1 + H / EC / Ah)
    l0 = L / (1 + T / ET / At)
    d0 = np.sqrt(l0**2 - np.diff(r0) ** 2 - 2 * (1 - cos(pi / m)) * r0[:-1] * r0[1:])
    z0 = np.cumsum(np.r_[0.0, d0])
    return r0, z0 - z0[-1] / 2


def blocks(r, z, m, force, Ah, At, ks=None, inertia=None, wheel=None):
    # Floating search, all angular harmonics. Work in the phase of each
    # individual node including its offset in the alternate rings.
    n = len(r)
    H, T = equilibrate(r, z, m, force)
    if ks is None:
        ks = np.arange(m // 2 + 1)
    size = n
    if wheel is not None:
        hub, share = wheel
        size = 2 * n
        r = np.r_[r, np.full(n, hub)]
        z = np.r_[z, z]
    A = np.zeros((len(ks), 3 * size, 3 * size), complex)

    def edge(i, j, a, N, EA):
        c, s = cos(a), sin(a)
        rot = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
        d = np.array([r[i] - c * r[j], -s * r[j], z[i] - z[j]])
        L = np.linalg.norm(d)
        K = ((EA - N) * np.outer(d, d) / L**2 + N * np.eye(3)) / L
        u = slice(3 * i, 3 * i + 3)
        v = slice(3 * j, 3 * j + 3)
        A[:, u, u] += K
        A[:, v, v] += rot.T @ K @ rot
        cross = np.exp(1j * ks[:, None, None] * a) * (K @ rot)
        A[:, u, v] -= cross
        A[:, v, u] -= cross.conj().transpose(0, 2, 1)

    for i in range(n):
        if wheel is None:
            edge(i, i, tau / m, H[i], Ah[i] * EC)
        else:
            fraction = np.broadcast_to(share, H.shape)[i]
            g = 2 * sin(pi / m) * fraction
            edge(i, i, tau / m, H[i] * (1 - fraction), Ah[i] * EC * (1 - fraction))
            edge(i, n + i, 0.0, H[i] * g, Ah[i] * EC * g)
            edge(n + i, n + i, tau / m, H[i] * fraction, Ah[i] * EC * fraction)
        if i:
            for side in (-1, 1):
                edge(i - 1, i, side * pi / m, T[i - 1], At[i - 1] * ET)
    if inertia is not None:
        # Additional bending resistance from a continuous beam. Incremental
        # angle changes between adjacent chords, about the z axis only.
        for i in range(n):
            a = pi / m
            L = 2 * r[i] * sin(a)
            u = slice(3 * i, 3 * i + 2)
            v = np.column_stack(
                [
                    2 * cos(a) * (np.cos(2 * ks * a) - 1),
                    -2j * sin(a) * np.sin(2 * ks * a),
                ]
            )
            A[:, u, u] += EC * inertia[i] / L**3 * v.conj()[:, :, None] * v[:, None, :]
    return A


def scan(r, z, m, force, Ah, At, ks=None, inertia=None, wheel=None):
    if ks is None:
        ks = np.arange(m // 2 + 1)
    A = blocks(r, z, m, force, Ah, At, ks, inertia, wheel)
    e = np.linalg.eigvalsh(A) / 1e6
    # Translation nullspaces. Do not drop a genuine negative direction.
    e0 = e[:, 0].copy()
    for i in np.flatnonzero(ks < 2):
        assert min(abs(e[i])) < 1e-5
        e0[i] = min(np.delete(e[i], np.argmin(abs(e[i]))))
    return e0


def uniform(n=4, w=1.75, h=0.34, gap=0.012, k=32, drive=None):
    c = case(n, w, h, gap, 19.97 - np.hypot(w, h) / 2)
    if drive is not None:
        c["drives"] = drive
    p, j, b, f, _ = uniform_field(c, k, k)
    return summarize(
        p, j, b, f, np.full(n, c["r"]), np.array(c["z"]), np.full(n, w), np.full(n, h)
    )


def summarize(p, j, b, f, r, z, w, h):
    n = len(r)
    amps = j.reshape(n, -1).sum(1)
    force = f.reshape(n, -1, 2).sum(1)
    gross = np.linalg.norm(f, axis=1).reshape(n, -1).sum(1)
    offset = p.reshape(n, -1, 2) - np.column_stack([r, z])[:, None, :]
    d = offset * f.reshape(n, -1, 2)[:, :, ::-1]
    torque = (d[:, :, 1] - d[:, :, 0]).sum(1)
    peak = b.reshape(n, -1).max(1) + 2e-7 * amps / np.sqrt(w * h / pi)
    return dict(
        force=force,
        gross=gross,
        torque=torque,
        peak=peak,
        r=r,
        z=z,
        w=w,
        h=h,
        amps=amps,
        moment=np.sum(f * p),
        node_moment=r @ force[:, 0] + z @ force[:, 1],
    )


def price(
    m,
    force,
    gross,
    torque,
    peak,
    r,
    z,
    w,
    h,
    amps,
    moment,
    node_moment,
    full=True,
    extra=1.01,
):
    a = pi / m
    span = 2 * r * sin(a)
    bearing = 1.25 * gross / (w * span * m)
    strain = 1e-4 / (2 * r - np.hypot(w, h)) + bearing / 65e9
    fill = max(
        0.05, np.max(amps / (0.85 * w * h * np.maximum(1.0, critical(peak, strain))))
    )
    pack = (tau * r @ (w * h)) * (1500 + 7000 * fill)
    moment_arm = abs(sin(a) / a * torque - r * (sin(a) / a - cos(a)) * force[:, 1])
    depth = np.sqrt(6 * (1.25 * gross * span / 4 + moment_arm) / (m * w * ST))
    beams = 1570 * m * span @ (depth * w)
    ah, at = sizes(r, z, m, force, h)
    ah, at = extra * ah, extra * at
    hoops = 1570 * m * (span @ ah)
    rods = 4420 * 2 * m * (stagger(r, z, m)[-1] @ at)
    mass = pack + beams + hoops + rods
    row = dict(
        n=len(r),
        m=m,
        fill=float(fill),
        bearing_MPa=max(bearing) / 1e6,
        pack_t=pack / 1e3,
        beam_t=beams / 1e3,
        hoop_t=hoops / 1e3,
        rod_t=rods / 1e3,
        score=E0 / (3600 * mass),
        min_hoop=min(ah),
        virial=abs(node_moment / E0 - 1),
    )
    if full:
        for key, inertia in [("pin", None), ("beam", depth * w**3 / 12)]:
            vals = scan(r, z, m, force, ah, at, inertia=inertia)
            row[key + "_min"] = min(vals)
            row[key + "_mode"] = np.argmin(vals)
    return row


if __name__ == "__main__":
    s = uniform(drive=[0.989, 1.0, 1.0, 0.989])
    rows = []
    for m in range(64, 257, 8):
        row = price(m, **s)
        rows.append(row)
        print(m, *(round(v, 3) for v in list(row.values())[4:]), flush=True)
    table(HERE / "zigzag.csv", rows)
