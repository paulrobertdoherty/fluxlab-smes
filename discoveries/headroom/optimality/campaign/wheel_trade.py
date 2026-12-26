"""Budget for a symmetric fork on one diagonal of each axial V."""

import argparse
from math import pi
import numpy as np
from common import HERE, read, table
from wheel_fit import cache, grade
from wheel import em_price, schedule, field
from wheel_search import rib_areas


def fork_cost(s, m, v, lever):
    f = np.zeros(len(s["r"]))
    for i, j, h, N, A, E, L in v["edges"]:
        if N < 0 and h > 0:
            f[i] -= N / 2
            f[j] -= N / 2
    span = 2 * s["r"] * np.sin(pi / m)
    t = np.sqrt(6 * 1.25 * f * lever / (1312e6 * span))
    return t, 1570 * m * span @ t * (2 * lever)


def trade(source, k):
    p = read(HERE / (source + ".json"))["packs_um"]
    c = cache(p, k)
    ratio = grade(c, 224)
    s = field(c, ratio)
    print("ratios", ratio, "k", k, flush=True)
    rows = []
    for m in (
        128,
        152,
        168,
        184,
        200,
        216,
        232,
        240,
        248,
        256,
        272,
        288,
        304,
        320,
        344,
        368,
    ):
        a, L = rib_areas(s, m)
        em = em_price(s, m)
        lowest = None
        for hub in (8.0, 9.0, 10.0, 11.0, 12.0, 13.0):
            for share in (0.62, 0.7, 0.78, 0.86, 0.92, 0.96):
                v = schedule(s, m, hub, share, 1.018, split=True)
                if v is None:
                    continue
                u = max(
                    np.sqrt(A / pi) * (1 + np.sqrt(0.5))
                    for i, j, h, N, A, E, _length in v["edges"]
                    if N < 0
                )
                arm = np.ceil((u + 0.013) * 1000) / 1000
                t, cost = fork_cost(s, m, v, arm)
                ribs = 4420 * m * np.sum(a * L) * 1.018
                kg = (
                    em["conductor"]
                    + em["matrix"]
                    + em["beam"] * 1.024
                    + ribs
                    + sum(v["cost"].values())
                    + cost * 1.01
                )
                row = dict(
                    k=k,
                    m=m,
                    hub=hub,
                    share=share,
                    arm=arm,
                    head_kg=cost,
                    ribs_kg=ribs,
                    max_head_m=max(t),
                    estimated_kg=kg,
                    est_Wh_kg=36674233 / kg,
                    minimum=min(v["ev"]),
                    mode=np.argmin(v["ev"]),
                    gap=v["clear"],
                )
                rows.append(row)
                if min(v["ev"]) < 0.02 or v["clear"] < 0.007:
                    continue
                if lowest is None or kg < lowest["estimated_kg"]:
                    lowest = row
        print(
            m,
            None
            if not lowest
            else [
                round(float(lowest[x]), 4)
                for x in ["hub", "share", "arm", "head_kg", "estimated_kg", "est_Wh_kg"]
            ],
            flush=True,
        )
    table(HERE / f"{source}_trade_{k}.csv", rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("grid", type=int)
    opt = ap.parse_args()
    trade(opt.source, opt.grid)
