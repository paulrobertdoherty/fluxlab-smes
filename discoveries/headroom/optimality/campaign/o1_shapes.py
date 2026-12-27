"""Graded circular O1 search. Analytic loops only select trials for the Rust driver."""

import argparse
from math import ceil, sqrt

import numpy as np
from scipy.optimize import minimize
from scipy.stats import qmc

from common import HERE, TARGET, Runner, base, loop, read, replay, save, show, table
from order import reverse
from round_screen import magnet, local

# Retain stations on the path grid at each tested multiplier. The last
# alternative per size is a lower station count for a spacing comparison.
SETTINGS = {
    3: ((160, 5), (144, 9), (128, 4)),
    4: ((128, 4), (112, 7), (96, 3)),
    5: ((96, 3), (88, 11), (80, 5)),
    6: ((80, 5), (72, 9), (64, 4)),
}


def limits(n):
    # One independent radial width and height per symmetric pair, common
    # current scale, steps and extra air gaps from each end toward z=0.
    g = (n + 1) // 2
    return np.array(
        [(3.32 / n, 5.52 / n), (0.51, 1.09)]
        + [(0.76, 1.24), (0.76, 1.24), (0.70, 1.16), (-0.32, 0.32)] * (g - 1)
        + [(0.012, 1.12)] * (n // 2)
    ).T


def shape(n, setting, flip, x):
    g = (n + 1) // 2
    st, _ = SETTINGS[n][setting]
    factors = np.vstack(
        [np.asarray(x[2 : 4 * g - 2]).reshape(g - 1, 4), [1.0, 1.0, 1.0, 0.0]]
    )
    mirror = np.minimum(np.arange(n), np.arange(n)[::-1])
    w, h, drives, offset = factors[mirror].T
    w = w * x[0]
    h = h * x[1]
    diag = np.hypot(w, h)
    radii = offset + 19.972 - max(offset + diag * 0.5)
    gaps = x[4 * g - 2 :][np.minimum(np.arange(n - 1), np.arange(n - 1)[::-1])]
    pitch = np.sqrt(((diag[1:] + diag[:-1]) * 0.5 + gaps) ** 2 - np.diff(radii) ** 2)
    z = np.r_[0.0, np.cumsum(pitch)]
    z -= z[-1] / 2
    return dict(
        radii=radii.tolist(),
        z=z.tolist(),
        widths=w.tolist(),
        heights=h.tolist(),
        drives=drives.tolist(),
        st=st,
        reversed=[bool((flip >> i) & 1) for i in mirror],
    )


def search():
    candidates = {}
    rows = []
    for n in range(3, 7):
        lo, hi = limits(n)
        count = 2 ** ((n + 1) // 2)
        pool = {}

        def score(x, setting, flip, stage):
            c = shape(n, setting, flip, x)
            vals = [local(c, k) for k in (2, 4)]
            v = vals[0]
            row = dict(
                n=n,
                st=c["st"],
                flip=flip,
                stage=stage,
                trial=len(rows),
                **{f"x{i}": round(float(u), 9) for i, u in enumerate(x)},
                issue=v["error"],
                fill=v["fill"],
                bearing_MPa=v["bearing"],
            )
            rows.append(row)
            if v["error"]:
                return (
                    2.2e6
                    + 30000 * max(0, v["bearing"] - 99.7)
                    + 1e6 * max(0, v["fill"] - 0.949)
                )
            row.update(kg2=vals[0]["kg"], kg4=vals[1]["kg"])
            cost = max(row["kg2"], row["kg4"])
            key = (setting, flip)
            if key not in pool or cost < pool[key][0]:
                pool[key] = (cost, x.copy(), row, c)
            return cost

        g = (n + 1) // 2
        # Include nearly uniform starting sections and off-center trials.
        for i, y in enumerate(qmc.Halton(len(lo), seed=902 + n).random(300)):
            x = lo + (hi - lo) * y
            score(x, (0, 0, 1, 2)[i % 4], (i // 4) % count, "broad")
        for flip in range(count):
            for w, h, gap, grade in [
                (4.1 / n, 0.79, 0.31, 0.91),
                (3.87 / n, 0.89, 0.58, 0.88),
                (4.4 / n, 0.71, 0.16, 0.95),
            ]:
                x = np.array(
                    [w, h] + [1.01, 0.99, grade, 0.006] * (g - 1) + [gap] * (n // 2)
                )
                score(x, 0, flip, "seed")
        top = sorted(pool, key=lambda key: pool[key][0])
        starts = [(k, pool[k][1]) for k in top[:4]]
        extra = next((k for k in top if k[0] > 0), None)
        if extra and extra not in top[:4]:
            starts.append((extra, pool[extra][1]))
        for (setting, flip), start in starts:
            simplex = np.vstack([start, start + 0.035 * np.diag(hi - lo)])
            minimize(
                score,
                start,
                args=(setting, flip, "refine"),
                method="Nelder-Mead",
                bounds=list(zip(lo, hi)),
                options={
                    "initial_simplex": simplex,
                    "maxfev": 300,
                    "fatol": 5.0,
                    "xatol": 0.00005,
                    "adaptive": True,
                },
            )
        for idx, key in enumerate(sorted(pool, key=lambda k: pool[k][0])[:4]):
            cost, x, row, c = pool[key]
            single = local(c, 1)
            tag = f"G{n}{idx}"
            candidates[tag] = dict(
                trial=row["trial"],
                factor=SETTINGS[n][key[0]][1],
                projected_kg=cost,
                coarse_kg=single.get("kg"),
                fill=row["fill"],
                shape=c,
            )
            print(tag, row["st"], key[1], round(cost, 3), flush=True)
        table(HERE / "o1_graded_search.csv", rows)
        save(HERE / "o1_graded_choices.json", candidates)


def request(line):
    c = line["shape"]
    n = len(c["z"])
    amps = magnet(c)[1].reshape(n, 4).sum(1) / 1000
    poses = [
        dict(build=w, height=h, current=amp)
        for w, h, amp in zip(c["widths"], c["heights"], amps)
    ]
    cfg = base(
        family="curve_3d",
        count=n,
        curves=[loop(z, r) for z, r in zip(c["z"], c["radii"])],
        build=poses[0]["build"],
        height=poses[0]["height"],
        poses=poses,
        connection="independent",
        current=max(amps),
        fill=ceil(10000 * line["fill"]) / 10000,
    )
    return reverse(
        dict(
            config=cfg,
            factor=line["factor"],
            stations=c["st"],
            level=10,
            integrate=True,
            mode="full",
            lp_steps=150000,
        ),
        c["reversed"],
    )


def tune(run, tag, line):
    q = request(line)
    cfg = q["config"]
    st = q["stations"]
    energies = []
    row = dict(tag=tag, st=st, issue="")
    for k in (1, 2, 4):
        r = run(dict(q, segments=k * st, mode="energy"))
        if "error" in r:
            row["issue"] = r["error"]
            return row, None
        energies.append(r["kwh"])

    def half(v):
        return (max(v) - min(v)) / (max(v) + min(v))

    row["all_ppm"] = 1e6 * half(energies)
    row["refined_ppm"] = 1e6 * half(energies[1:])
    if row["refined_ppm"] > 199.9:
        row["issue"] = "energy"
        return row, None
    v = energies if row["all_ppm"] < 199.9 else energies[1:]
    scale = sqrt(2 * TARGET / (max(v) + min(v)))
    for p in cfg["poses"]:
        p["current"] = round(scale * p["current"], 5)
    cfg["current"] = max(p["current"] for p in cfg["poses"])
    cfg["fill"] = min(0.95, ceil(10000 * (line["fill"] + 0.001)) / 10000)
    # Actual fine-cell forces can change the attachment choices abruptly.
    # Use the driver for an additional local sizing diagnostic before the LP.
    needs = []
    for k in (1, 2, 4):
        r = run(dict(q, segments=k * st, mode="local", integrate=False))
        if "error" in r:
            row["issue"] = r["error"]
            return row, None
        row[f"bearing{k}"] = r["bearing_mpa"]
        row[f"local_kg{k}"] = r["mass_kg"]
        needs.append(cfg["fill"] * (1 - r["current_margin"]) / 0.85)
    fitted = max(0.05, ceil(10000 * (max(needs) + 0.00025)) / 10000)
    row["fill"] = fitted
    if max(row["bearing2"], row["bearing4"]) > 100 or fitted > 0.95:
        row["issue"] = "bearing or fill"
        return row, None
    cfg["fill"] = fitted
    return row, q


def select(run):
    rows = []
    cases = {}
    for tag, line in read(HERE / "o1_graded_choices.json").items():
        row, q = tune(run, tag, line)
        rows.append(row)
        if q:
            cases[tag] = q
        print(row, flush=True)
        table(HERE / "o1_graded_local.csv", rows)
        save(HERE / "o1_graded_cases.json", cases)


def full(run, items):
    cases = read(HERE / "o1_graded_cases.json")
    for job in items:
        tag, values = job.split(":")
        for trial in values.split(","):
            q = cases[tag]
            mult, _, offset = trial.partition("+")
            name = f"{tag}_x{trial}"
            r = dict(q, segments=int(mult) * q["stations"] + int(offset or 0))
            show(name, r, replay(run, name, r))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("jobs", nargs="+")
    jobs = parser.parse_args().jobs
    if jobs == ["search"]:
        search()
    else:
        with Runner() as run:
            if jobs == ["select"]:
                select(run)
            else:
                full(run, jobs)
