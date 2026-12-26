"""Section and support optimization of staggered hub frames, separate from O1."""

from math import pi
from itertools import product
import numpy as np
from scipy.optimize import minimize
from scipy.stats import qmc

from graded import build, field, response
from wheel import assess, em_price
from common import HERE, table, save


def rib_areas(s, m):
    # Fixed Ti transfer ribs. Bound variable compression by peak over the half
    # section. Charge for twice the cantilever length for local buckling.
    length = np.column_stack([s["w"], s["w"], s["h"], s["h"]]) / 2
    g = np.minimum(s["h"], s["w"])[:, None] / 2
    P = s["ribs"] / m
    A = np.maximum.reduce(
        [
            np.full_like(P, 0.0001),
            P / 552e6,
            4 * P * 1.5 * (2 * length) ** 2 / (pi**2 * 107e9 * g**2),
            np.sqrt(4 * P * 1.5 * (2 * length) ** 2 / (pi * 107e9)),
        ]
    )
    return A, length


def estimate(s, m, hub, share, **opt):
    v = assess(s, m, hub, share, **opt)
    if v is None:
        return dict(issue="force split")
    a, L = rib_areas(s, m)
    mass = m * 4420 * np.sum(a * L)
    p = em_price(s, m)
    reasons = []
    for key, test in [
        ("bearing", v["bearing"] > 99.0),
        ("pressure", v["pressure"] > 99.0),
        ("critical", p["fill"] > 0.948),
        ("virial", v["virial"] >= 0.1195),
        ("depth", max(p["depth"] / s["h"]) >= 0.99),
        ("hub clearance", v["clearance_mm"] < 5.0),
        ("strain", v["stress"] > 1.0),
        ("tangent", v.get("min_MN_m", 1.0) < 0.025),
    ]:
        if test:
            reasons.append(key)
    return dict(
        **v,
        ribs_t=mass / 1000,
        protected=s["energy"] / 3600 / (s["energy"] / 3600 / v["score"] + mass),
        issue="|".join(reasons),
    )


def proposal(n, x, common=False):
    a = (n + 1) // 2
    widths = x[:a]
    height = x[a : 2 * a] if not common else [x[a]] * a
    offset = x[2 * a : 3 * a]
    offset = offset - min(offset)
    gap = x[3 * a : 3 * a + n // 2]
    amp = np.r_[x[3 * a + n // 2 :], 1.0]
    return build(n, widths, height, offset, gap, amp)


def explore(n, count=96):
    a = (n + 1) // 2
    bounds = (
        [(max(0.7, 4.9 / n), min(2.0, 7.65 / n))] * a
        + [(0.28, 0.56)] * a
        + [(0.0, 0.3)] * a
        + [(0.012, 0.42)] * (n // 2)
        + [(0.84, 1.09)] * (a - 1)
    )
    pre = []
    records = {}
    selected = []

    def check(x, tag, common=False):
        d = proposal(n, np.array(x), common)
        s = field(response(d, 8), d["drive"])
        row = estimate(s, 304, 10.0, 0.86, all_modes=None)
        name = f"n{n}_{len(pre):04}"
        pre.append(dict(name=name, stage=tag, n=n, **row))
        records[name] = d
        if "protected" not in row:
            return 1e3
        if not row["issue"]:
            selected.append((row["protected"], name))
        return (
            -row["protected"]
            + 0.12 * max(row["pressure"] - 96.0, 0.0)
            + 0.25 * max(row["bearing"] - 96.0, 0.0)
            + 90 * max(row["virial"] - 0.118, 0.0)
            + max(0.0, min(10.0, row["fill"] - 0.94))
        )

    start = np.r_[
        [min(2.0, 6.45 / n)] * a,
        [0.37 if n >= 5 else 0.425] * a,
        [0.0] * a,
        [0.02] * (n // 2),
        [0.965] + [1.0] * (a - 2),
    ]
    trials = [start] + list(
        qmc.scale(
            qmc.Halton(len(bounds), scramble=True, seed=20261226 + n).random(count),
            *np.array(bounds).T,
        )
    )
    values = [check(x, "initial") for x in trials]
    for idx in {0, int(np.argmin(values))}:
        for common in [True, False]:
            minimize(
                lambda x: check(x, "equal_h" if common else "individual_h", common),
                trials[idx],
                method="Nelder-Mead",
                bounds=bounds,
                options={"maxiter": 120, "xatol": 1e-4, "fatol": 0.001},
            )
    print("shapes", n, len(pre), len(selected), flush=True)
    finalists = []
    shortlist = []
    for _, key in sorted(selected, reverse=True):
        x = records[key]
        if any(
            np.linalg.norm(np.array(list(x.values())) - np.array(list(y.values())))
            < 0.035
            for y in shortlist
        ):
            continue
        shortlist.append(x)
        s = field(response(x, 14), x["drive"])
        for m, hub, share in product(
            [128, 192, 256, 304, 352], [8.0, 10.0, 12.0], [0.65, 0.84, 0.93]
        ):
            v = estimate(s, m, hub, share)
            finalists.append(dict(name=key, n=n, **v))
        if len(shortlist) >= 8:
            break
    best = sorted(
        [x for x in finalists if not x["issue"]], key=lambda row: -row["protected"]
    )
    if best:
        print("best", n, best[0], flush=True)
    return pre, records, finalists


if __name__ == "__main__":
    trials = []
    records = {}
    shortlist = []
    for n in (5, 4, 3, 6):
        x, u, y = explore(n)
        trials.extend(x)
        records.update(u)
        shortlist.extend(y)
        table(HERE / "wheel_explore.csv", trials)
        save(HERE / "wheel_shapes.json", records)
        table(HERE / "wheel_shortlist.csv", shortlist)
