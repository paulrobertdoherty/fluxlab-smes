"""Batched coil search. All scores here are proposals for CPU verification."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
import gzip
from hashlib import sha256
import json
import multiprocessing
import os
from pathlib import Path
import time

# Set in every spawned worker too. Each CPU process solves one candidate.
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
import scipy

from circles import CAMPAIGN, Circles, expand
from screen import geometry, rank
from common import read, save, table
from graded import response

# x = three widths, common height, three insets, two pack gaps, hub radius
# (all metres), spoke share, outer bias, sector count, frame sizing multiplier.
BOUNDS = np.array([
    (.90, 1.48), (.84, 1.42), (.80, 1.35), (.30, .46),
    (.012, .110), (.012, .130), (.012, .090), (.015, .040), (.015, .040),
    (11., 14.4), (.50, .955), (.32, 1.4), (248., 396.),
])
STEP = np.array([.05, .05, .05, .022, .016, .017, .016, .004, .004, .4, .06, .12, 16.])
# Rounded starting points near the CPU pilot and the 288-sector control.
START = [
    [1.147, 1.026, 1.035, .378, .069, .058, .013, .015, .015, 12.22, .788, .60, 360],
    [1.180, 1.100, 1.040, .358, .028, .032, .022, .019, .020, 12.70, .760, .94, 324],
    [1.165, 1.080, 1.075, .360, .058, .022, .014, .021, .024, 12.48, .684, .48, 284],
    [1.285, 1.190, 1.110, .340, .030, .030, .030, .022, .022, 12.50, .735, 1., 288],
]
# Gain, desired minimum Cartesian eigenvalue (MN/m), free hub gap and
# enlarged pack clearance (m). These targets guide selection only.
TRACKS = {
    "energy": (1.018, .078, .032, .004),
    "clearance": (1.018, .116, .0682, .0071),
    "clearance_1012": (1.012, .116, .0682, .0071),
}
SEED = 20261228


def compare(actual, expected):
    """Independent absolute tolerances in H and T/A for every cell and source."""
    if actual.shape != expected.shape:
        raise ValueError("Influence shapes differ")
    errors = np.max(np.abs(actual - expected), axis=(0, 1, 3, 4))
    if not np.all(errors <= [1e-15, 1e-18, 1e-18]):
        raise ArithmeticError(f"Influence mismatch {errors}")
    return errors.tolist()


def parity(backend, packs, grids):
    host = Circles("host")
    checks = []
    for k in grids:
        expected = host([packs], k)[0]
        half = backend([packs], k)[0]
        row = dict(k=k, host_error=compare(half, expected),
                   sha256=sha256(half.tobytes()).hexdigest())
        if k == 16:
            d = dict(zip("rzwh", np.array(packs).T / 1e6))
            row["scipy_error"] = compare(expand(packs, half)[-1], response(d, k)[-1])
        checks.append(row)
    return checks


def objective(targets, row):
    _, stiffness, hub, gap = targets
    return (row["estimate_kg"]
            + 2e6 * max(0., stiffness - row["min_MN_m"])
            + 3e6 * max(0., hub - row["hub_gap_m"])
            + 3e6 * max(0., gap - row["window_m"]))


def propose(rng, elite, start, gain, scale, count):
    mean = np.mean([p["x"][:13] for p in elite[:8]], axis=0) if elite else start
    population = []
    for i in range(count):
        parent = mean if i % 3 == 0 or not elite else elite[rng.integers(len(elite))]["x"][:13]
        point = parent if not elite and not i else parent + STEP * scale * rng.normal(size=13)
        x = np.clip(point, *BOUNDS.T)
        x[-1] = round(x[-1] / 4) * 4
        population.append([*x.tolist(), gain])
    return population


def evaluate(backend, pool, population, k):
    # Bound the host transfers independently of the population size.
    size = min(128, (64 << 20) // (45 * k * k * 8))
    rows = []
    seconds = 0.
    for start in range(0, len(population), size):
        batch = population[start:start + size]
        packs = [geometry(x) for x in batch]
        t0 = time.perf_counter()
        half = backend(packs, k)
        seconds += time.perf_counter() - t0
        calculate = pool.map if pool else map
        rows.extend(calculate(rank, batch, half))
    return rows, seconds


def optimize(backend, pool, out, smoke):
    rng = np.random.default_rng(SEED)
    records, progress, finalists = [], [], []
    # Re-evaluate the best from each resolution before creating new mutations.
    stages = [(32, 26, 96, .96), (64, 14, 64, .27), (128, 9, 36, .095)]
    if smoke:
        stages = [(16, 2, 8, .25), (32, 1, 4, .08)]
    for track, targets in TRACKS.items():
        starts = START[:1] if smoke else START
        for island, start in enumerate(starts):
            elite = []
            for k, rounds, count, scale in stages:
                old, elite = elite, []
                for gen in range(rounds + bool(old)):
                    if old and gen == 0:
                        batch = [row["x"] for row in old]
                    else:
                        step = scale * .89 ** (gen - bool(old))
                        batch = propose(rng, elite, start, targets[0], step, count)
                    t0 = time.perf_counter()
                    results, seconds = evaluate(backend, pool, batch, k)
                    flags = Counter()
                    for x, row in zip(batch, results):
                        record = dict(id=len(records), track=track, island=island,
                                      k=k, generation=gen, x=x, **row)
                        records.append(record)
                        if "reject" in row:
                            flags[row["reject"]] += 1
                            continue
                        record["objective_kg"] = objective(targets, row)
                        elite.append(record)
                    elite = sorted(elite, key=lambda row: row["objective_kg"])[:16]
                    progress.append(dict(
                        track=track, island=island, k=k, generation=gen,
                        proposals=len(batch), retained=len(batch) - sum(flags.values()),
                        field_seconds=seconds, total_seconds=time.perf_counter() - t0,
                        best_id=elite[0]["id"] if elite else None, **flags,
                    ))
                if not elite:
                    print(track, island, k, "no survivor", flush=True)
                    break
                best = elite[0]
                print(track, island, k, "best", best["id"],
                      round(best["estimate_Wh_kg"], 6), "Wh/kg estimate", flush=True)
            finalists.extend(elite[:3])
            table(out / "progress.csv", progress)
    # Keep all attempts, including rejection reasons, for audit outside Git.
    with gzip.open(out / "proposals.csv.gz", "wt") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(
            key for r in records for key in r)), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    finalists.sort(key=lambda row: (list(TRACKS).index(row["track"]), row["objective_kg"]))
    summary = []
    for k, *_ in stages:
        rows = [p for p in progress if p["k"] == k]
        summary.append(dict(k=k, **{key: sum(p[key] for p in rows) for key in (
            "proposals", "retained", "field_seconds", "total_seconds")}))
    return dict(seed=SEED, stages=stages, targets=TRACKS, summary=summary, finalists=finalists)


def main():
    if not __debug__:
        raise RuntimeError("Assertions required")
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=("cuda", "host"), default="cuda")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--output", type=Path, default=os.getenv("GMN_OUTPUT_DIR"))
    args = ap.parse_args()
    if not args.output or not 1 <= args.workers <= 32:
        ap.error("Supply --output and 1–32 workers")
    args.output.mkdir(parents=True, exist_ok=True)
    complete = args.output / "complete.json"
    if complete.exists():
        raise FileExistsError(complete)
    start = time.perf_counter()
    backend = Circles(args.backend)
    print(backend.name, args.workers, "CPU workers", flush=True)
    grids = [16, 32] if args.smoke else [16, 32, 48, 64, 96, 128]
    reference = read(CAMPAIGN / "wheel_fork.json")
    checks = parity(backend, reference["packs_um"], grids)
    print("Reference parity passed", grids, flush=True)
    # Spawn so CPU workers never inherit a live CUDA context.
    with ProcessPoolExecutor(args.workers, mp_context=multiprocessing.get_context("spawn")) as pool:
        result = optimize(backend, pool, args.output, args.smoke)
    if not result["finalists"]:
        raise RuntimeError("No candidates left")
    for track in TRACKS:
        top = next((r for r in result["finalists"] if r["track"] == track), None)
        if top:
            top["parity"] = parity(backend, geometry(top["x"]), [grids[-1]])
    result.update(device=backend.name, workers=args.workers, control_parity=checks,
                  numpy=np.__version__, scipy=scipy.__version__, smoke=args.smoke,
                  wall_seconds=time.perf_counter() - start)
    save(args.output / "search.json", result)
    status = {key: result[key] for key in ("device", "smoke", "summary", "wall_seconds")}
    if os.getenv("GMN_RESULT_PATH"):
        save(Path(os.environ["GMN_RESULT_PATH"]), status)
    save(complete, status)
    print(json.dumps(status, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
