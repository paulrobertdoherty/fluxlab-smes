"""Numerical study of the additional split between hoop and radial load."""

import numpy as np
from common import HERE, table
from zigzag import uniform, sizes, scan, price


def evaluate(s):
    r, z, h, f = [s[k] for k in ["r", "z", "h", "force"]]
    rows = []
    for m in [104, 128, 144, 160, 176, 192, 208, 224, 240, 256]:
        ah, at = sizes(r, z, m, f, h)
        for hub in [0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0]:
            valid = []
            for q in [0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.9, 0.95]:
                ev = scan(
                    r, z, m, f, ah * 1.012, at * 1.012, np.arange(17), wheel=(hub, q)
                )
                row = dict(
                    m=m,
                    hub=hub,
                    fraction=q,
                    minimum=min(ev),
                    critical=np.argmin(ev),
                    **{f"k{i}": v for i, v in enumerate(ev)},
                )
                rows.append(row)
                if min(ev) > 0:
                    valid.append(q)
            if valid:
                print(
                    m,
                    hub,
                    valid,
                    round(price(m, **s, full=False)["score"], 4),
                    flush=True,
                )
    return rows


if __name__ == "__main__":
    table(HERE / "spoke.csv", evaluate(uniform(drive=[0.989, 1.0, 1.0, 0.989])))
