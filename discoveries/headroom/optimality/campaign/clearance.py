"""Survey straight circular rods and ties, factoring out common rotations."""

from math import tau, pi
import numpy as np

from braced import orbit, M, PINS
from modes import num
from elastic import data
from common import HERE, read, save, table
from certificate import V


def build(pins, m, groups):
    # Each group is one undirected edge up to rotation. A self-diameter
    # has only m/2 copies. Sharing a pin is handled apart from collisions.
    points = np.array(
        [
            (r * np.cos(tau * t / m), r * np.sin(tau * t / m), z)
            for r, z in pins
            for t in range(m)
        ]
    )
    rows = []
    reps = []
    for tag, (i, j, h), a in groups:
        h %= m
        n = m // 2 if i == j and h == m // 2 else m
        reps.append((len(rows), n))
        rows.extend(
            (tag, i * m + u, j * m + (u + h) % m, (a / pi) ** 0.5) for u in range(n)
        )
    tags, i, j, radius = map(np.array, zip(*rows))
    return points, i, j, tags, radius, reps


def survey(pins, m, groups, focus):
    points, i, j, tags, radius, reps = build(pins, m, groups)
    p = points[i]
    v = points[j] - p

    def dot(x, y):
        return np.einsum("ij,ij->i", x, y)

    def norm(x):
        return np.sqrt(dot(x, x))

    ll = dot(v, v)
    assert min(ll) > 0
    lo = np.minimum(p, points[j]) - radius[:, None]
    hi = np.maximum(p, points[j]) + radius[:, None]
    result = {}
    worst = []
    seen = set()
    for a, count in reps:
        if tags[a] != focus:
            continue
        selected = np.flatnonzero(
            (lo[:, 0] <= hi[a, 0])
            & (hi[:, 0] >= lo[a, 0])
            & (lo[:, 1] <= hi[a, 1])
            & (hi[:, 1] >= lo[a, 1])
            & (lo[:, 2] <= hi[a, 2])
            & (hi[:, 2] >= lo[a, 2])
            & (np.arange(len(i)) != a)
        )
        if not len(selected):
            continue
        u = v[a]
        b = v[selected]
        z = p[a] - p[selected]
        # Min over closed segments by endpoints, then any stationary interior.
        uu = ll[a]
        vv = ll[selected]
        uv = b @ u
        uz = z @ u
        vz = dot(b, z)

        def clip(x):
            return np.clip(x, 0.0, 1.0)[:, None]

        d = np.minimum(
            norm(z - b * clip(vz / vv)), norm(z + u - b * clip((vz + uv) / vv))
        )
        d = np.minimum(d, norm(z - u * clip(uz / uu)))
        d = np.minimum(d, norm(z - b - u * clip((uz - uv) / uu)))
        cross = np.cross(u, b)
        det = dot(cross, cross)
        interior = det > 1e-20 * uu * vv
        safe = np.where(interior, det, 1.0)
        s = (uv * vz - vv * uz) / safe
        t = (uu * vz - uv * uz) / safe
        ok = interior & (s > 0) & (s < 1) & (t > 0) & (t < 1)
        d[ok] = np.minimum(d[ok], abs(dot(z, cross)[ok]) / np.sqrt(det[ok]))
        shared = ((i[a] == i[selected]) | (i[a] == j[selected])).astype(int)
        shared += (j[a] == i[selected]) | (j[a] == j[selected])
        gap = d - radius[a] - radius[selected]
        for tag in set(tags[selected]):
            mask = tags[selected] == tag
            independent = mask & (shared == 0)
            clash = independent & (gap < -1e-8)
            if clash.any():
                c = selected[clash]
                seen.add(a)
                worst.append(
                    dict(
                        kind=str(tag),
                        a=[int(i[a]), int(j[a])],
                        b=[int(i[c[0]]), int(j[c[0]])],
                        distance_m=float(d[clash][0]),
                        surface_gap_m=float(gap[clash][0]),
                    )
                )
            row = result.setdefault(str(tag), {})
            for key, sel in [
                ("coincident", mask & (shared == 2)),
                ("joint_pairs", mask & (shared == 1)),
                ("interference", clash),
                ("centerline", independent & (d < 1e-8)),
                ("borderline", independent & (abs(gap) <= 1e-8)),
            ]:
                row[key] = row.get(key, 0) + count * int(sel.sum())
    for key, row in result.items():
        if key == focus:
            for field, n in row.items():
                assert n % 2 == 0, (field, n)
                row[field] = n // 2
    return dict(
        count=len(i),
        pairs=result,
        conflicting_focus_members=sum(n for a, n in reps if a in seen),
        examples=worst[:5],
    )


def braced_groups():
    edges, count, area, mod = data()
    for a, (key, number, section) in enumerate(zip(edges, count, area)):
        if a < 68:
            yield "hoop" if a < 16 else "strut", key, section
        else:
            total = 0
            for i, j, h in orbit(*key):
                if (i, j, h) > (j, i, -h % M):
                    continue
                total += M // 2 if i == j and h == M // 2 else M
                yield "brace", (i, j, h), section
            assert total == number


def main():
    cert = read(HERE / "braced_certificate.json")
    audit = survey(
        [(num(r), num(z)) for r, z in PINS], M, list(braced_groups()), "brace"
    )
    print(audit, flush=True)
    rows = []
    for k, grid in cert["grids"].items():
        g = V(grid["spare_kg"][0]) * 1000
        mass = V(grid["extra_ties_kg"][1])
        rows.append(
            dict(
                k=k,
                spare_kg=grid["spare_kg"][0],
                g_per_pin=(g / 4096).display(10)[0],
                g_per_tie=(g / 60416).display(10)[0],
                g_per_end=(g / 120832).display(10)[0],
                brace_percent=(g / (10 * mass)).display(10)[0],
            )
        )
    save(HERE / "braced_clearance.json", audit)
    table(HERE / "braced_budget.csv", rows)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    main()
