"""Search coupled winding harmonics and independently verify frozen finalists on CPU."""
import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import ExitStack, closing, contextmanager
from copy import deepcopy
import csv
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import random
import signal
import sqlite3
import sys
import time

from runner import Runner, ROOT, backend_id, evaluate

STUDIES = ROOT / "discoveries/headroom"
BASE = json.loads((STUDIES / "independent_supports/study_512.json").read_text())
REFERENCE = STUDIES / "force_balance/evaluations.csv"
LEVELS = (7, 8, 9, 10)
# Units of one perturbation in the prior one-coordinate sweep.
STEPS = {"a": (.04, .02, .015), "c": (.05, .02, .015), "alpha": (.005, .0025, .005 / 3)}
ORIGINS = ((0.,) * 9, (0., 0., -1.) + (0.,) * 6)  # reference, third radial −15 mm


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def export(path, value):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w") as out:
        json.dump(value, out, indent=2, allow_nan=False)
        out.write("\n")
        out.flush()
        os.fsync(out.fileno())
    tmp.replace(path)


def mutate(rng, elites, slot):
    # Reserve every fourth slot for new lineages around the two reference shapes.
    if not elites or slot % 4 == 3:
        genes = list(ORIGINS[slot % 2] if not elites else rng.choice(ORIGINS))
        sigma = .6
    else:
        a, b = rng.choices(elites, k=2)
        genes = [rng.choice(pair) for pair in zip(a, b)]
        sigma = rng.choice((.15, .35, .6))
    for j in rng.sample(range(9), rng.randint(2, 5)):
        genes[j] = max(-2., min(2., genes[j] + rng.gauss(0, sigma)))
    return tuple(genes)


def design(genes):
    q = deepcopy(BASE)
    contour = q["config"]["contour"]
    for i, (key, steps) in enumerate(STEPS.items()):
        for j, step in enumerate(steps):
            contour[key][j] += step * genes[3*i + j]
    return dict(q, integrate=True, mode="clp", level=10)


def tune(q, screens):
    cases = [r["cases"][0] for r in screens]
    fill = max(c["fill"] for c in cases)
    if (fill >= .948 or max(c["bearing"] for c in cases) > 99.65
            or max(r["diameter"] for r in screens) > 40):
        return None
    c = q["config"]
    c["fill"] = math.ceil((fill + .0006) * 1000) / 1000
    c["current"] = round(screens[0]["drive"] * 1.0001, 3)
    # This excludes the global truss. Use only to allocate full solves.
    return max(c["pack"] for c in cases) + max(c["beam"] + c["attachments"] for c in cases)


class Paused(Exception):
    pass


def metadata(db, name, expected=None):
    row = db.execute("SELECT value FROM meta WHERE name=?", (name,)).fetchone()
    if expected is not None:
        encoded = encode(expected)
        if row is None:
            db.execute("INSERT INTO meta VALUES (?,?)", (name, encoded))
        elif encoded != row[0]:
            raise ValueError(f"Changed campaign {name}. Resume the original run or choose a new --out.")
    return json.loads(row[0]) if row else expected


def lookup(db, candidate, stage, q):
    """Only the coordinator touches the checkpoint database."""
    key = candidate, stage, q["level"]
    # Unchanged catalog and winding parameters live once in the base request in meta.
    compact = dict(q, config={k: q["config"][k] for k in ("contour", "current", "fill")})
    request = encode(compact)
    row = db.execute("SELECT request,result FROM solves WHERE id=? AND stage=? AND level=?", key).fetchone()
    if row:
        if row[0] != request:
            raise ValueError(f"Request mismatch while replaying {key}")
        return key, request, json.loads(row[1])
    return key, request, None


def solve(worker, candidate, stage, q):
    """One native process owns the entire request, including its CLP model."""
    if stage != "screen" or (candidate % 100 == 0 and q["level"] == LEVELS[0]):
        print(f"Candidate {candidate}, {stage}, level {q['level']}", flush=True)
    start = time.monotonic()
    r = worker.run(q)
    if "error" in r:
        result = {"error": r["error"]}
    elif stage == "screen":
        case, = r["cases"]
        if (case["n"] != q["counts"][0] or r["drive"] <= 0 or r["peak"] <= 0
                or any(case[k] < 0 for k in ("bearing", "fill", "pack", "beam", "attachments"))):
            raise ValueError(f"Invalid screen output for candidate {candidate} at level {q['level']}")
        result = r
    else:
        result = evaluate(q, r)
    return result, time.monotonic() - start


def record(db, key, request, result, seconds):
    db.execute("INSERT INTO solves VALUES (?,?,?,?,?,?)", (*key, request, encode(result), seconds))
    return result


@contextmanager
def solver_pool(backend, size):
    # Each process has private pipes and CLP state. Keep them across generations.
    with ExitStack() as stack:
        workers = [stack.enter_context(Runner(backend)) for _ in range(max(1, size))]
        if any(w.info != workers[0].info for w in workers):
            raise RuntimeError("Worker device mismatch")
        yield workers


def batch(db, stop, workers, stage, jobs):
    """Bound in-flight trusses, checkpoint completions, return in submission order."""
    results = []
    todo = []
    for candidate, q in jobs:
        key, request, cached = lookup(db, candidate, stage, q)
        if cached is None:
            todo.append((len(results), key, request, q))
        results.append(cached)

    if not todo:
        return results
    idle = workers.copy()
    pending = {}
    todo.reverse()
    failure = None
    with ThreadPoolExecutor(max_workers=len(workers)) as executor:
        while pending or (todo and failure is None):
            while todo and idle and failure is None and not stop():
                slot, key, request, q = todo.pop()
                worker = idle.pop()
                future = executor.submit(solve, worker, key[0], stage, q)
                pending[future] = (worker, slot, key, request)
            if not pending:
                raise Paused
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                worker, slot, key, request = pending.pop(future)
                idle.append(worker)
                # Drain other running solves on a failure, preserving successful
                # siblings for the next invocation. Never submit new work.
                error = future.exception()
                if error is not None:
                    failure = failure or error
                else:
                    results[slot] = record(db, key, request, *future.result())
        if failure is not None:
            raise failure
    return results


def search(args, db, stop, workers):
    rng = random.Random(args.seed)
    elites, feasible = [], []
    screened, partial = 0, []
    for generation in range(args.generations):
        pool = []
        for slot in range(args.population):
            candidate = generation * args.population + slot
            genes = mutate(rng, elites, slot)
            q = design(genes)
            screens = []
            for level in LEVELS:
                req = dict(q, mode="screen", level=level, integrate=False)
                key, request, r = lookup(db, candidate, "screen", req)
                if r is None:
                    if stop():
                        raise Paused
                    r = record(db, key, request, *solve(workers[0], candidate, "screen", req))
                if "error" in r:
                    break
                screens.append(r)
            else:
                estimate = tune(q, screens)
                if estimate is not None:
                    pool.append((estimate, candidate, genes, q))
        screened += len(pool)
        pool.sort()
        partial = sorted(partial + [(m, i) for m, i, _, _ in pool[:10]])[:10]
        shortlist = pool[:args.shortlist]
        results = batch(db, stop, workers, "full", [(i, q) for _, i, _, q in shortlist])
        for (_, candidate, genes, q), m in zip(shortlist, results):
            if m.get("study_pass"):
                feasible.append((candidate, genes, q, m))
        # Preserve both low compression and high specific energy as parent choices.
        feasible.sort(key=lambda x: (-x[3]["wh_kg"], x[0]))
        low = sorted(feasible, key=lambda x: x[3]["compression_over_energy"])
        elites = [x[1] for x in feasible[:4] + low[:4]]
        if not elites:
            elites = [x[2] for x in pool[:8]]
        print(f"Generation {generation+1}/{args.generations}, {len(pool)} passed screening, "
              f"{len(feasible)} provisional full passes so far", flush=True)

    return dict(screen_passes=screened, full_passes=len(feasible),
                lowest_screen_estimates=[dict(id=i, partial_kg=m) for m, i in partial],
                finalists=[dict(id=i, request=q, provisional_level10=m)
                           for i, _, q, m in feasible[:args.finalists]])


def references():
    with REFERENCE.open() as src:
        return {(r["design"], int(r["level"])): r for r in csv.DictReader(src)
                if r["design"] in ("base512", "base480")}


def verify(db, stop, workers, selection):
    controls = references()
    jobs = [(f["id"], dict(f["request"], level=level))
            for f in selection["finalists"] for level in LEVELS]
    results = iter(batch(db, stop, workers, "verify", jobs))
    finalists = []
    for chosen in selection["finalists"]:
        candidate = chosen["id"]
        checks = {}
        for level in LEVELS:
            m = next(results)
            if m.get("study_pass"):
                for name in ("base512", "base480"):
                    ref = controls[name, level]
                    m["delta_" + name] = {k: m[k] - float(ref[k]) for k in ("wh_kg", "compression_over_energy")}
            checks[str(level)] = m
        valid = all(m.get("study_pass", False) for m in checks.values())
        improved = valid and all(m["delta_base512"]["wh_kg"] > 0
                                 and m["delta_base512"]["compression_over_energy"] < 0
                                 for m in checks.values())
        finalists.append(dict(id=candidate, cpu=checks, verified=valid, improved_all_levels=improved))
        print(f"CPU candidate {candidate}, verified={valid}, improved_all_levels={improved}", flush=True)

    passed = sorted((f for f in finalists if f["verified"]),
                    key=lambda f: (-f["cpu"]["10"]["wh_kg"], f["id"]))
    return dict(verification_backend="cpu", finalists=finalists, ranking=[f["id"] for f in passed])


def execute(args, db, stop):
    db.execute("PRAGMA synchronous=FULL")
    db.execute("CREATE TABLE IF NOT EXISTS meta(name TEXT PRIMARY KEY, value TEXT NOT NULL)")
    db.execute("""CREATE TABLE IF NOT EXISTS solves(
        id INTEGER, stage TEXT, level INTEGER, request TEXT, result TEXT, seconds REAL,
        PRIMARY KEY (id,stage,level))""")
    settings = metadata(db, "settings")
    if args.stage == "verify" and not settings:
        raise ValueError("No completed search in --out")
    metadata(db, "inputs", dict(base=BASE, sha256={
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (Path(__file__), Path(__file__).with_name("runner.py"), REFERENCE)}))
    if args.stage != "verify":
        settings = metadata(db, "settings", dict(
            backend=args.backend, backend_id=backend_id(args.backend), seed=args.seed,
            python=list(sys.version_info[:2]), generations=args.generations, population=args.population,
            shortlist=args.shortlist, finalists=args.finalists))
    selection = metadata(db, "selection")
    if selection is None:
        if args.stage == "verify":
            raise ValueError("Search incomplete. Resume the search first.")
        with solver_pool(args.backend, min(args.workers, args.shortlist)) as workers:
            metadata(db, "device", workers[0].info)
            selection = search(args, db, stop, workers)
        metadata(db, "selection", selection)
    for f in selection["finalists"]:
        export(args.out / f"study_{f['id']}.json", f["request"])
    export(args.out / "search.json", dict(settings=settings, device=metadata(db, "device"), **selection))

    result = None
    if args.stage != "search" and selection["finalists"]:
        metadata(db, "cpu", backend_id("cpu"))
        count = len(selection["finalists"]) * len(LEVELS)
        with solver_pool("cpu", min(args.workers, count)) as workers:
            result = verify(db, stop, workers, selection)
    if args.stage != "search" or not selection["finalists"]:
        summary = dict(settings=settings, device=metadata(db, "device"), screen_passes=selection["screen_passes"],
                       full_passes=selection["full_passes"], cpu_id=metadata(db, "cpu"),
                       calls={stage: dict(count=n, seconds=t) for stage, n, t in db.execute(
                           "SELECT stage,count(*),sum(seconds) FROM solves GROUP BY stage")})
        if result:
            summary.update(result)
        else:
            summary.update(finalists=[], ranking=[])
        export(args.out / "summary.json", summary)
    print(f"Completed {args.stage} in {args.out}", flush=True)


def options(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="Dedicated local checkpoint directory")
    parser.add_argument("--stage", choices=("all", "search", "verify"), default="all")
    parser.add_argument("--backend", choices=("cpu", "host", "cuda"), default="cuda")
    parser.add_argument("--seed", type=int, default=123)
    parser.add_argument("--generations", type=int, default=2)
    parser.add_argument("--population", type=int, default=16)
    parser.add_argument("--shortlist", type=int, default=3, help="Full level-10 evaluations per generation")
    parser.add_argument("--finalists", type=int, default=1, help="Number sent for CPU levels 7–10")
    parser.add_argument("--workers", type=int, default=1,
                        help="Concurrent structural solves across candidates or CPU verification meshes")
    parser.add_argument("--seconds", type=float, help="Soft limit per invocation, checked between solves")
    args = parser.parse_args(argv)
    if args.workers < 1:
        parser.error("Need at least one worker")
    if args.generations < 1 or args.population < 1 or not 0 <= args.shortlist <= args.population:
        parser.error("Need positive generations and population, with 0 <= shortlist <= population")
    if not 0 <= args.finalists <= args.generations * args.shortlist:
        parser.error("Need 0 <= finalists <= generations * shortlist")
    if args.seconds is not None and (not math.isfinite(args.seconds) or args.seconds <= 0):
        parser.error("Need a positive finite --seconds")
    return args


def main():
    args = options()
    deadline = time.monotonic() + (args.seconds or math.inf)
    interrupted = False

    def pause(*_):
        nonlocal interrupted
        interrupted = True

    signal.signal(signal.SIGTERM, pause)
    signal.signal(signal.SIGINT, pause)
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        checkpoint_path = args.out / "checkpoint.sqlite3"
        if args.stage == "verify" and not checkpoint_path.exists():
            raise ValueError("Missing checkpoint.sqlite3 in --out")
        if not checkpoint_path.exists() and any(p.name != ".lock" for p in args.out.iterdir()):
            raise ValueError("Use an empty --out directory for a new campaign")
        with closing(sqlite3.connect(checkpoint_path, isolation_level=None)) as db:
            try:
                execute(args, db, lambda: interrupted or time.monotonic() >= deadline)
            except Paused:
                print("Paused between solves. Repeat the command to resume.", file=sys.stderr)
                return 75
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError, sqlite3.Error) as error:
        sys.exit(f"Campaign stopped: {error}")
