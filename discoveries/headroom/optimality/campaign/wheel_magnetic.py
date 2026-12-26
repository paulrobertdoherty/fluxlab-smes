"""Grid-by-grid outward-rounded magnetic and winding verification for O2d.
No search floats enter this file. See WHEEL.md for transfer and symmetry.
"""

from certificate import (
    V,
    PI,
    TAU,
    C,
    SIGT,
    LOW,
    HIGH,
    BC,
    LIMIT,
    cholesky,
    imax,
    sin_small,
    pos,
)
from wheel_fields import rows


def geometry(packs):
    assert len(packs) in range(3, 7)
    for (r, z, w, h), (a, b, u, v) in zip(packs, packs[::-1]):
        assert (r, z, w, h) == (a, -b, u, v)
        assert all(type(t) is int for t in (r, z, w, h))
        assert 1000 <= w <= 2000000 and 1000 <= h <= 10000000 and abs(z) <= 20000000
    x = [[V(t) / 1000000 for t in pack] for pack in packs]
    diag = [(w.sq() + h.sq()).sqrt() for r, z, w, h in x]
    for i, (r, z, w, h) in enumerate(x):
        pos(20 - r - diag[i] / 2)
        pos(r - diag[i] / 2)
        for j, (a, b, u, v) in enumerate(x[:i]):
            pos(z - b)
            pos(
                ((a - r).sq() + (z - b).sq()).sqrt()
                - (diag[i] + diag[j]) / 2
                - imax(r, a) * (TAU / 1024).sq() / 4
            )
    return x, diag


def cuts(W, q):
    # The axis points outward from the beam vertex into each half-section.
    # A positive tail sum in these coordinates is tension.
    k = len(q)
    assert k % 2 == 0
    work = V(0)
    peak = []
    bins = []
    for side in (-1, 1):
        u = V(0)
        line = []
        for i, f in enumerate(q[::-side][: k // 2]):
            u += side * f
            line.append(abs(u))
            work += u * W / (2 * k if i + 1 == k // 2 else k)
        peak.append(imax(*line))
        assert k % 16 == 0
        step = k // 16
        # Each bin also sees the previous running force for its first half
        # cell. The order is edge to beam vertex.
        bins.append(
            [imax(*line[max(0, j - 1) : j + step]) for j in range(0, len(line), step)]
        )
    return work, peak, bins


def magnetic(packs, drives, k):
    coords, diag = geometry(packs)
    n = len(coords)
    assert len(drives) == n and drives == drives[::-1]
    assert all(type(a) is int and 1 <= a <= 10**10 for a in drives)
    it = rows(packs, k)
    base = []
    matrices = []
    smoothed = []
    fields = []
    for i, (R, Z, W, H) in enumerate(coords[: (n + 1) // 2]):
        a = drives[i]
        radii = [R + W * (2 * j + 1 - k) / (2 * k) for j in range(k)]
        Fx, Fz = [V(0)] * k, [V(0)] * k
        gross, torque, work, peak = [V(0)] * 4
        M = [V(0)] * n
        Ms = [V(0)] * n
        for y in range(k):
            t = H * (2 * y + 1 - k) / (2 * k)
            for j, r in enumerate(radii):
                br, bz = V(0), V(0)
                for source, (m, u, v, s) in enumerate(next(it)):
                    M[source] += m
                    Ms[source] += s
                    br += drives[source] * u
                    bz += drives[source] * v
                B = (br.sq() + bz.sq()).sqrt()
                peak = imax(peak, B)
                d = TAU * r * a / (k * k)
                X, Y = d * bz, -d * br
                Fx[j] += X
                Fz[y] += Y
                gross += d * B
                torque += t * X - (r - R) * Y
                work += r * X + (Z + t) * Y
        matrices.append([x / (k * k) for x in M])
        smoothed.append([x / (k * k) for x in Ms])
        radial, axial = sum(Fx), sum(Fz)
        wr, pr, bribs = cuts(W, Fx)
        wz, pz, bzibs = cuts(H, Fz)
        err = work - (R * radial + Z * axial + wr + wz)
        assert err.lo <= 0 <= err.hi
        pressure = imax(imax(*pr) / (TAU * (R - W / 2) * H), imax(*pz) / (TAU * R * W))
        field = peak + V("2e-7") * a / (W * H / PI).sqrt()
        fields.append(field)
        if i == n - 1 - i:
            for z in [torque, axial]:
                assert z.lo <= 0 <= z.hi
            axial = torque = V(0)
            pz = [imax(*pz)] * 2
            bzibs = [[imax(x, y) for x, y in zip(*bzibs)]] * 2
        base.append(
            dict(
                force=[radial, axial],
                torque=torque,
                gross=gross,
                ribs=pr + pz,
                profiles=bribs + bzibs,
                work=work,
                local=wr + wz,
                pressure=pressure,
                peak=field,
            )
        )

    def extend(matrix):
        return matrix + [line[::-1] for line in matrix[: n // 2][::-1]]

    M = extend(matrices)
    for i in range(n):
        for j in range(i):
            diff = M[i][j] - M[j][i]
            assert diff.lo <= 0 <= diff.hi
    pivot = cholesky(M)

    def quadratic(matrix):
        return (
            sum(
                drives[i] * drives[j] * v
                for i, line in enumerate(matrix)
                for j, v in enumerate(line)
            )
            / 2
        )

    energy = quadratic(M)
    lower = quadratic(extend(smoothed))
    pos(energy - lower)
    for v in base[: n // 2][::-1]:
        x, y = v["force"]
        a, b, c, d = v["ribs"]
        u, w, g, h = v["profiles"]
        base.append(
            dict(
                v,
                force=[x, -y],
                ribs=[a, b, d, c],
                profiles=[u, w, h, g],
                torque=-v["torque"],
            )
        )
    stray = V(0)
    count = 0
    for row in it:
        count += 1
        br = sum(a * h[1] for a, h in zip(drives, row))
        bz = sum(a * h[2] for a, h in zip(drives, row))
        stray = imax(stray, (br.sq() + bz.sq()).sqrt() * 1000)
    assert count == 97
    total = sum(v["work"] for v in base)
    vertex = total - sum(v["local"] for v in base)
    return dict(
        k=k,
        energy=energy,
        loads=base,
        pivot=pivot,
        field_error_upper=1 - lower / energy,
        virial=abs(total / energy - 1),
        vertex_virial=abs(vertex / energy - 1),
        work=total,
        vertex=vertex,
        peak=imax(*fields),
        stray=stray,
    )


def winding(q, v):
    coords, diag = geometry(q["packs_um"])
    m = q["sectors"]
    assert type(m) is int and 12 <= m <= 512 and m % 4 == 0
    a = PI / m
    sn = sin_small(a)
    sinc = sn / a
    co = (1 - sn.sq()).sqrt()
    needed = []
    checks = []
    pressures = []
    strains = []
    spans = []
    for i, ((r, z, w, h), load, drive) in enumerate(
        zip(coords, v["loads"], q["drives_At"])
    ):
        L = 2 * r * sn
        F, G = load["force"]
        T = abs(sinc * load["torque"] - r * (sinc - co) * G)
        bearing = C * load["gross"] / (L * w * m)
        strain = V(".0001") / (2 * r - diag[i]) + bearing / 65000000000
        peak = load["peak"]
        pos(BC - peak)
        pos(LIMIT - strain)
        cap = (
            2000000000 * (1 - peak / BC) / (1 + peak / 5) * (1 - (strain / LIMIT).sq())
        )
        needed.append(V(drive) / (w * h * V(".85") * cap))
        extra = V(q["registration_um"]) / 1000000 * load["gross"]
        depth = (6 * (C * load["gross"] * L / 4 + T + extra) / (m * w * SIGT)).sqrt()
        checks.append(depth)
        spans.append(L)
        pressures.append(bearing)
        strains.append(strain)
    return dict(
        needed=imax(*needed),
        depth=checks,
        span=spans,
        bearing=imax(*pressures),
        pressure=imax(*(load["pressure"] for load in v["loads"])),
        strain=imax(*strains),
    )


def check_magnetic(q, v, w):
    pos(v["energy"] - LOW)
    pos(HIGH - v["energy"])
    pos(V(".1") - v["field_error_upper"])
    pos(V(".12") - imax(v["virial"], v["vertex_virial"]))
    pos(V(100000000) - imax(w["bearing"], w["pressure"]))
    f = V(q["fill"])
    pos(f - w["needed"])
    pos(f - V(".05"))
    pos(V(".95") - f)
    return dict(
        energy_Wh=v["energy"] / 3600,
        field_error_upper=v["field_error_upper"],
        magnetic_virial=v["virial"],
        node_virial=v["vertex_virial"],
        pivot=v["pivot"],
        peak_T=v["peak"],
        stray_35m_mT=v["stray"],
        bearing_MPa=w["bearing"] / 10**6,
        rib_pressure_MPa=w["pressure"] / 10**6,
        required_fill=w["needed"],
        margin=1 - V(".85") * w["needed"] / f,
        strain=w["strain"],
    )
