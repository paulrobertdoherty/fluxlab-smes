"""Compare phase-shifted spiral bundles using the independent station study runner."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import itertools
import json
import math
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent / "independent_supports"
WORK = HERE.parents[2] / "target" / "bundle_sweep"
RUNNER = WORK.parent / "support" / "study"
MESHES = (7, 8, 9, 10)
PITCHES = {3: (8, 9, 10), 4: (6, 7, 8, 9, 10), 5: (5, 6, 7, 8),
           6: (4, 5, 6, 7), 7: (4, 5, 6), 8: (3, 4, 5)}


def config(m, p, radius, width, height):
    c = json.loads((REFERENCE / "winding_480.json").read_text())
    c.update(count=m, pitch_number=p, build=width, height=height,
             major_radius=round(19.92 - radius - .011 - math.hypot(width, height) / 2, 5))
    c["contour"]["a"][0] = c["contour"]["c"][0] = radius
    return c


def grid():
    # Width times bundle count controls total nominal contact width.
    for m, pitches in PITCHES.items():
        for p, r, total, h in itertools.product(
                pitches, (1.15, 1.3, 1.5), (4.2, 4.8, 5.4), (.35, .50, .65)):
            yield m, p, r, round(total / m, 4), h


def stations(m, p):
    limit = 512 // m
    return sorted({12 * p, 480 // m, 432 // m, limit, limit // p * p,
                   limit // (4*p) * 4*p, (limit // p - 1) * p})


def run(req):
    result = subprocess.run([RUNNER], input=json.dumps(req).encode(),
                            stdout=subprocess.PIPE, check=True)
    return json.loads(result.stdout)


def screen(task):
    key, shape, level, counts = task
    m, p, r, w, h = shape
    c = config(*shape)
    result = run(dict(config=c, level=level, mode="screen", counts=counts))
    base = dict(key=key, level=level, bundles=m, wraps=p, radius_m=r, width_m=w,
                height_m=h, major_radius_m=c["major_radius"])
    if "error" in result:
        return [dict(base, error=result["error"])]
    assert [s["n"] for s in result["cases"]] == counts
    return [dict(base, stations_per_bundle=s["n"], current_a=result["drive"],
                 peak_t=result["peak"], bearing_mpa=s["bearing"], fill=s["fill"],
                 pack_kg=s["pack"], beam_kg=s["beam"], attachments_kg=s["attachments"],
                 error="") for s in result["cases"]]


def write_csv(path, rows):
    fields = list(dict.fromkeys(k for row in rows for k in row))
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def batch(tasks, name, workers):
    tasks = list(tasks)
    rows = []
    with ThreadPoolExecutor(workers) as pool, (WORK / (name + ".jsonl")).open("w") as log:
        for i, group in enumerate(pool.map(screen, tasks), 1):
            rows.extend(group)
            print(json.dumps(group), file=log, flush=True)
            if i % 50 == 0 or i == len(tasks):
                print(name, i, "/", len(tasks), flush=True)
    return rows


def coarse(workers):
    tasks = ((i, s, 7, stations(*s[:2])) for i, s in enumerate(grid()))
    batch(tasks, "coarse", workers)


def read_log(name):
    with (WORK / (name + ".jsonl")).open() as stream:
        return [row for line in stream for row in json.loads(line)]


def rank(rows, meshes=MESHES):
    groups = {}
    for row in rows:
        if row["error"]:
            continue
        key = row["key"], row["stations_per_bundle"]
        group = groups.setdefault(key, {})
        assert row["level"] not in group
        group[row["level"]] = row
    candidates = []
    for (key, n), group in groups.items():
        if set(meshes) != set(group):
            continue
        r = group[7]
        fill = max(a["fill"] for a in group.values())
        stress = max(a["bearing_mpa"] for a in group.values())
        if fill > .948 or stress > 99.65:
            continue
        kg = max(a["pack_kg"] for a in group.values()) + max(
            a["beam_kg"] + a["attachments_kg"] for a in group.values())
        candidates.append(dict(key=key, bundles=r["bundles"], wraps=r["wraps"],
                               radius_m=r["radius_m"], width_m=r["width_m"], height_m=r["height_m"],
                               n=n, total=n*r["bundles"], partial_kg=kg,
                               max_bearing=stress, tuned_fill=math.ceil((fill+.0006)*1000)/1000,
                               screen_current_a=r["current_a"]))
    return sorted(candidates, key=lambda a: a["partial_kg"])


def shortlist(coarse_rows, per_pair=4):
    best = {}
    for row in rank(coarse_rows, (7,)):
        group = best.setdefault((row["bundles"], row["wraps"]), set())
        if len(group) < per_pair:
            group.add(row["key"])
    return sorted(k for keys in best.values() for k in keys)


def refine(workers):
    rows = read_log("coarse")
    shapes = list(grid())
    assert {r["key"] for r in rows} == set(range(len(shapes)))
    tasks = ((i, shapes[i], level, stations(*shapes[i][:2]))
             for i in shortlist(rows) for level in (8, 9, 10))
    rows.extend(batch(tasks, "refine", workers))
    write_csv(WORK / "rank.csv", rank(rows))


def solve(job):
    name, q, level = job
    q = dict(q, level=level)
    path = WORK / f"{name}_{level}.json"
    result = run(q)
    if "error" in result:
        print(name, level, result, flush=True)
    else:
        print(name, level, round(result["wh_kg"], 4), round(result["mass_kg"]/1000, 2),
              round(result["energy_kwh"], 3), round(result["current_margin"], 4),
              result["violations"], flush=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(request=q, result=result), separators=(",", ":")))
    tmp.replace(path)


def dispatch(jobs, workers):
    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(solve, jobs))


def local_grid():
    # Extend the radius range and refine the dimensions around the better screens.
    for m, pitches, radii, widths, heights in (
        (3, (9, 10), (1.20, 1.35, 1.50), (1.45, 1.55), (.54, .59, .64)),
        (4, (7, 8, 9), (1.35, 1.5, 1.7, 1.9), (1.10, 1.16, 1.22), (.53, .58, .63)),
        (5, (6, 7, 8), (1.5, 1.7, 1.9), (.88, .94, 1.00), (.54, .60)),
        (6, (5, 6, 7), (1.7, 1.9), (.76, .82), (.57, .63))):
        for p, r, w, h in itertools.product(pitches, radii, widths, heights):
            yield m, p, r, w, h


def local(workers):
    shapes = dict(enumerate(local_grid(), 1000))

    def tasks(keys, meshes):
        for i in keys:
            m, p = shapes[i][:2]
            counts = sorted({512 // m, 480 // m, (512 // (m*p)) * p, (512 // m) - 2})
            for level in meshes:
                yield i, shapes[i], level, counts

    rows = batch(tasks(shapes, [7]), "local", workers)
    rows.extend(batch(tasks(shortlist(rows, 5), (8, 9, 10)), "local_refine", workers))
    write_csv(WORK / "local_rank.csv", rank(rows))


def focused_grid():
    # Vary section aspect ratio near 4 x 8. Include matched 10-wrap controls.
    for r, w, h in itertools.product((1.4, 1.5, 1.6), (1.04, 1.08, 1.12), (.66, .70, .74)):
        yield 4, 8, r, w, h
    for w, h in ((1.05, .65), (1.1, .63)):
        yield 4, 10, 1.5, w, h
    for r, w, h in itertools.product((1.2, 1.3, 1.4), (1.40, 1.46), (.68, .73)):
        yield 3, 10, r, w, h
    for p in (7, 9, 10):
        yield 4, p, 1.5, 1.04, .74


def focused(workers):
    tasks = ((i, s, level, [120, 126, 128] if s[0] == 4 else [160, 166, 170])
             for i, s in enumerate(focused_grid(), 2000) for level in MESHES)
    rows = batch(tasks, "focused", workers)
    write_csv(WORK / "focused_rank.csv", rank(rows))


def all_shapes():
    shapes = dict(enumerate(grid()))
    shapes.update(enumerate(local_grid(), 1000))
    shapes.update(enumerate(focused_grid(), 2000))
    return shapes


def screening_table():
    rows = [r for name in ("coarse", "refine", "local", "local_refine", "focused")
            for r in read_log(name)]
    groups = {}
    for r in rows:
        item = (r["key"], r.get("stations_per_bundle"))
        groups.setdefault(item, []).append(r)
    summary = []
    for (_, n), group in groups.items():
        r = group[0]
        first = {k: r[k] for k in ("key", "bundles", "wraps", "radius_m", "width_m",
                                    "height_m", "major_radius_m")}
        levels = tuple(v["level"] for v in group)
        assert levels in ((7,), MESHES)
        first.update(stations_per_bundle=n, meshes=len(levels), error=r["error"])
        if not r["error"]:
            scores = rank(group, levels)
            first.update(screen_pass=bool(scores),
                         max_bearing_mpa=round(max(t["bearing_mpa"] for t in group), 4),
                         max_fill=round(max(t["fill"] for t in group), 6),
                         partial_kg=round(scores[0]["partial_kg"], 3) if scores else "")
        summary.append(first)
    write_csv(HERE / "screening.csv", summary)


def manifest():
    shapes = all_shapes()
    with (HERE / "inputs.csv").open() as f:
        for row in csv.DictReader(f):
            name, key = row["design"], int(row["key"])
            c = config(*shapes[key])
            assert (c["count"], c["pitch_number"]) == (int(row["bundles"]), int(row["wraps"]))
            c.update(current=float(row["current_a"]), fill=float(row["fill"]))
            n = int(row["stations_per_bundle"])
            for level in map(int, row["levels"].split()):
                yield name, dict(mode="clp", config=c, counts=[n], level=level, integrate=True), level


def analyze():
    # Reuse the prior study's geometry, force sample, mass and pass/fail audit.
    sys.path.insert(0, str(HERE.parent / "force_balance"))
    from results import summarize
    rows = []
    with (HERE.parent / "force_balance" / "evaluations.csv").open() as stream:
        for r in csv.DictReader(stream):
            if r["design"] in ("base480", "base512"):
                size = r["design"][4:]
                c = json.loads((REFERENCE / f"winding_{size}.json").read_text())
                rows.append(dict(bundles=c["count"], wraps=c["pitch_number"], **r))
    assert len(rows) == 8
    for name, q, level in manifest():
        raw = json.loads((WORK / f"{name}_{level}.json").read_text())
        assert raw["request"] == q, (name, level)
        r = summarize(name, level, q, raw["result"])
        c = q["config"]
        assert math.isclose(r["wh_kg"], r["energy_kwh"] * 1000 / r["mass_kg"])
        rows.append(dict(bundles=c["count"], wraps=c["pitch_number"], **r))
        print(name, level, round(r["wh_kg"], 4), round(r["bearing_mpa"], 2),
              round(r["current_margin"]*100, 2), r["failed_checks"])
    write_csv(HERE / "evaluations.csv", rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("screen", "solve", "analyze"))
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    if args.action == "screen":
        coarse(args.workers)
        refine(args.workers)
        local(args.workers)
        focused(args.workers)
        screening_table()
    elif args.action == "solve":
        dispatch(manifest(), args.workers)
    else:
        analyze()


if __name__ == "__main__":
    main()
