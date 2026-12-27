"""Variable-pitch O1 contours. Screen, refine the shortlist, then solve exactly as O1."""

import argparse
import math
from collections import Counter

import numpy as np
from scipy.stats import qmc

from common import HERE, LEVELS, Runner, read, replay, save, show, table
from paths import config
from wrap_refine import tune


def proposals():
    # Across the requested box, then near the best previous 4 x 8 contours.
    for n in (3, 4, 5):
        for k in range(6, 13):
            wide = qmc.Halton(13, seed=9010 + 17 * n + k).random(9)
            for x in wide:
                yield (
                    n,
                    k,
                    (3.68 + 1.0 * x[0]) / n,
                    0.57 + 0.27 * x[1],
                    1.36 + 0.64 * x[2],
                    0.86 + 0.32 * x[3],
                    x[4:],
                    1.0,
                )
    for i, x in enumerate(qmc.Halton(13, seed=333).random(144)):
        yield (
            4,
            8,
            0.975 + 0.16 * x[0],
            0.625 + 0.13 * x[1],
            1.565 + 0.235 * x[2],
            0.945 + 0.12 * x[3],
            x[4:],
            (0.17, 0.4, 0.7)[i % 3],
        )


def geometry(args):
    n, k, w, h, d, aspect, y, f = args
    a, b, alpha = np.split(f * (2 * y - 1), 3)
    c, _ = config("wrap", n, k, w, h, d, d * aspect)
    contour = c["contour"]
    contour["a"][1:] = (a * [0.048, 0.032, 0.012]).tolist()
    contour["c"][1:] = (b * [0.052, 0.036, 0.012]).tolist()
    contour["alpha"] = (alpha * [0.24, 0.12, 0.06] / k).tolist()
    # |sin(j theta)| <= j |sin(theta)|. Hence rho is decreasing on [0,pi],
    # and phi increases throughout each turn.
    assert d > sum(j * j * abs(v) for j, v in enumerate(contour["a"][1:], 2))
    assert k * sum(j * abs(v) for j, v in enumerate(contour["alpha"], 1)) < 1
    c["major_radius"] = 19.946 - sum(contour["a"]) - math.hypot(w, h) / 2
    return c


def counts(n, k):
    limit = 512 // n
    return sorted(
        {limit, limit // k * k, limit // (4 * k) * 4 * k, 480 // n, 448 // n, 400 // n}
    )


def evaluate(run, tag, c, levels):
    n, k = c["count"], c["pitch_number"]
    stations = counts(n, k)
    results = []
    line = dict(name=tag, n=n, k=k, levels=len(levels))
    if 12 * n * k > 512:
        return [dict(line, issue="station cap")]
    for level in levels:
        result = run(dict(mode="screen", config=c, counts=stations, level=level))
        if "error" in result:
            return [dict(line, issue=result["error"])]
        results.append(result)
    inv = [1 / r["drive"] ** 2 for r in results]
    rows = []
    for j, st in enumerate(stations):
        values = [r["cases"][j] for r in results]
        assert all(v["n"] == st for v in values)
        fill = max(v["fill"] for v in values)
        bearing = max(v["bearing"] for v in values)
        kg = max(v["pack"] for v in values) + max(
            v["beam"] + v["attachments"] + v["projected"] for v in values
        )
        issue = " | ".join(
            k
            for k, flag in [("fill", fill > 0.948), ("bearing", bearing > 99.85)]
            if flag
        )
        rows.append(
            dict(
                line,
                st=st,
                fill=fill,
                bearing=bearing,
                estimate_kg=kg,
                screen_ppm=1e6 * (max(inv) - min(inv)) / (max(inv) + min(inv)),
                issue=issue,
            )
        )
    return rows


def cutoff(rows, n):
    ranked = sorted((r for r in rows if not r["issue"]), key=lambda r: r["estimate_kg"])
    seen = set()
    for r in ranked:
        if r["name"] in seen:
            continue
        seen.add(r["name"])
        yield r
        if len(seen) == n:
            return


def main(run):
    configs = {f"H{i:04}": geometry(args) for i, args in enumerate(proposals())}
    save(HERE / "o1_contour_parameters.json", configs)
    broad = []
    for i, (tag, c) in enumerate(configs.items()):
        broad.extend(evaluate(run, tag, c, [7]))
        if i % 20 == 0:
            print("broad", i, Counter(r["issue"] for r in broad), flush=True)
            table(HERE / "o1_contour_broad.csv", broad)
    table(HERE / "o1_contour_broad.csv", broad)
    tags = [r["name"] for r in cutoff(broad, 24)]
    for n in (3, 4, 5):
        extra = cutoff([r for r in broad if r["n"] == n], 3)
        tags.extend(r["name"] for r in extra if r["name"] not in tags)
    fine = []
    for tag in tags:
        fine.extend(evaluate(run, tag, configs[tag], LEVELS))
        table(HERE / "o1_contour_fine.csv", fine)
        print("fine", tag, flush=True)
    selected = {}
    tried = []
    for row in cutoff(fine, 24):
        tag = row["name"]
        row = row.copy()
        q = tune(run, row, configs[tag])
        if q:
            q.update(stations=row["st"], lp_steps=150000)
            selected[tag] = q
        tried.append(row)
        print("matched", row, flush=True)
        table(HERE / "o1_contour_tuned.csv", tried)
        save(HERE / "o1_contour_cases.json", selected)
        if len(selected) == 4:
            break


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("jobs", nargs="*")
    args = p.parse_args()
    with Runner() as run:
        if not args.jobs:
            main(run)
        else:
            cases = read(HERE / "o1_contour_cases.json")
            for job in args.jobs:
                name, levels = job.split(":")
                for level in map(int, levels.split(",")):
                    q = dict(cases[name], level=level)
                    show(name, q, replay(run, name, q))
