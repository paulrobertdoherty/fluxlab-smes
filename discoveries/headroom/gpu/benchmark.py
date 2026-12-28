"""Gate accelerator results against FluxLab and time synchronous study requests."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
import math
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

from runner import ROOT, Runner, backend_id, evaluate

STUDIES = ROOT / "discoveries/headroom"
CASES = {
    "512": STUDIES / "independent_supports/study_512.json",
    "480": STUDIES / "independent_supports/study_480.json",
    "radial": STUDIES / "force_balance/study_radial3_minus.json",
}
# Relative and absolute allowances. Near cancellation, compare in N or N m.
# The original screen uses SIMD float, and CLP can choose different optimal
# bars before the final buckling allowance. Neither sets the FP64 field gate.
LIMITS = {
    "legacy_screen": (2e-4, 1e-8),
    # The legacy float field can switch discrete tripod choices. Apply this
    # allowance only to the partial attachment estimate, never to FP64 parity.
    "legacy_attachments_kg": (2e-3, 1e-8),
    "fp64_screen": (1e-8, 1e-10),
    "electromagnetic": (1e-8, 1e-10),
    "matrix_h": (1e-8, 1e-10),
    "position_m": (0., 1e-11),
    "force_n": (1e-8, 1e-3),
    "torque_nm": (1e-8, .02),
    "structure": (1e-3, 1e-9),
    "exact": (0., 0.),
}


def numbers(q, r):
    """Extract named values so a parity failure identifies its location."""
    if "error" in r:
        raise ValueError(r["error"])
    groups = {}

    def add(group, key, value):
        if type(value) not in (float, int) or not math.isfinite(value):
            raise ValueError(f"{key} is missing or nonfinite: {value!r}")
        groups.setdefault(group, {})[key] = value

    def vector(group, key, values, length=3):
        if len(values) != length:
            raise ValueError(f"Wrong length of {key}")
        for i, value in enumerate(values):
            add(group, f"{key}[{i}]", value)

    if q["mode"] == "screen":
        case, = r["cases"]
        if case["n"] != q["counts"][0]:
            raise ValueError("Wrong support count")
        for key in ("drive", "peak", "diameter"):
            add("screen", key, r[key])
        for key in ("fill", "bearing", "beam", "attachments", "pack"):
            add("screen", key, case[key])
        return groups, groups["screen"]

    if r["level"] != q["level"] or not r["feasible"] or not r["mechanical_supported"] or r["violations"]:
        raise ValueError(f"Invalid full solve at level {r['level']}: {r['violations']}")
    metrics = evaluate(q, r)
    if not metrics["study_pass"] or metrics["violations"]:
        raise ValueError(f"Study constraints failed: {metrics}")
    for key in ("energy_kwh", "field_residual", "peak_t", "stray_mt_35m", "current_margin"):
        add("electromagnetic", key, metrics[key])
    for key in ("energy_j", "field_energy_j"):
        if not r[key] > 0:
            raise ValueError(f"Invalid {key}")
        add("electromagnetic", key, r[key])
    for key in ("mass_kg", "wh_kg", "compression_over_energy", "diameter_m", "bearing_mpa", "virial_residual",
                "strength_utilization", "buckling_utilization"):
        add("structure", key, metrics[key])
    # Check the absolute equilibrium limit on each run instead of asking
    # two near-zero LP residuals to have a small relative difference.
    if not 0 <= metrics["equilibrium_residual"] <= 1e-6:
        raise ValueError("Equilibrium verification failed")
    count = q["config"]["count"]
    if len(r["matrix"]) != count or len(r["loads"]) != count or not r["force_samples"]:
        raise ValueError("Missing inductance, bundle loads, or force samples")
    add("exact", "mesh_cells", r["mesh_cells"])
    add("force_n", "major_radial_force_n", r["major_radial_force_n"])
    for i, row in enumerate(r["matrix"]):
        vector("matrix_h", f"matrix[{i}]", row, count)
        load = r["loads"][i]
        for key in ("inward_n", "outward_n", "circumferential_n"):
            add("force_n", f"loads[{i}].{key}", load[key])
        vector("force_n", f"loads[{i}].net_force_n", load["net_force_n"])
        vector("torque_nm", f"loads[{i}].torque_nm", load["torque_nm"])
    for i, s in enumerate(r["force_samples"]):
        add("exact", f"sample[{i}].coil", s["coil"])
        vector("position_m", f"sample[{i}].position", s["position"])
        vector("force_n", f"sample[{i}].force", s["force"])
    return groups, metrics


def compare(reference, observed, legacy=False):
    """Return largest absolute difference per group. Raise on the first mismatch."""
    if reference.keys() != observed.keys():
        raise ValueError("Inconsistent output groups")
    differences = {}
    for group, expected in reference.items():
        name = ("legacy_screen" if legacy else "fp64_screen") if group == "screen" else group
        actual = observed[group]
        if expected.keys() != actual.keys():
            raise ValueError(f"Inconsistent {name} sample set")
        for key, baseline in expected.items():
            check = "legacy_attachments_kg" if name == "legacy_screen" and key == "attachments" else name
            rel, absolute = LIMITS[check]
            if not math.isclose(actual[key], baseline, rel_tol=rel, abs_tol=absolute):
                raise ValueError(f"{check} mismatch at {key}: expected {baseline}, got {actual[key]}")
            differences[check] = max(differences.get(check, 0.), abs(actual[key] - baseline))
    return differences


def measure(q, backend, worker, references, args):
    times, maxima, stages = [], {}, {}
    for i in range(-args.warmups, args.repeats):
        start = perf_counter()
        result = worker.run(q)
        elapsed = perf_counter() - start
        values, metrics = numbers(q, result)
        for key, value in result.get("_timing_s", {}).items():
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"Invalid time for {key}")
            if i >= 0:
                stages.setdefault(key, []).append(value)
        del result
        if i >= 0:
            times.append(elapsed)
        references.setdefault(backend, values)
        for other, ref in references.items():
            if ref is values:
                continue
            delta = compare(ref, values, legacy=other == "cpu")
            for name, error in delta.items():
                key = f"{other}/{name}"
                maxima[key] = max(maxima.get(key, 0.), error)
    seconds = median(times)
    run = {"median_seconds": seconds, "seconds": times,
           "requests_per_hour": 3600 / seconds, "last": metrics,
           "max_abs_difference": maxima}
    if stages:
        run["stage_median_seconds"] = {k: median(v) for k, v in stages.items()}
    return run


def throughput(q, first, backend, count, references, serial_seconds):
    """Time one concurrent wave of the same full request, then gate every result."""
    with ExitStack() as stack:
        workers = [first] + [stack.enter_context(Runner(backend)) for _ in range(count - 1)]
        if any(w.info != first.info for w in workers):
            raise RuntimeError("Worker device mismatch")
        with ThreadPoolExecutor(max_workers=count) as executor:
            start = perf_counter()
            rows = list(executor.map(lambda worker: worker.run(q), workers))
            elapsed = perf_counter() - start
    maxima = {}
    for row in rows:
        values, _ = numbers(q, row)
        for name, reference in references.items():
            for group, delta in compare(reference, values).items():
                key = f"{name}/{group}"
                maxima[key] = max(maxima.get(key, 0.), delta)
    return dict(workers=count, wall_seconds=elapsed, requests_per_hour=3600 * count / elapsed,
                speedup_vs_single=count * serial_seconds / elapsed, max_abs_difference=maxima)


def benchmark(args, report):
    modes = ["screen", "full"] if args.mode == "both" else [args.mode]
    backends = ["cpu"]
    if args.backend == "cuda" and "screen" in modes:
        backends.append("host")
    backends.append(args.backend)
    with ExitStack() as stack:
        workers = {}
        for backend in backends:
            worker = stack.enter_context(Runner(backend))
            workers[backend] = worker
            report["workers"][backend] = {"info": worker.info, "digest": backend_id(backend)}
        for case in args.cases:
            for level in args.levels:
                for mode in modes:
                    q = json.loads(CASES[case].read_text())
                    q.update(level=level, mode="screen" if mode == "screen" else "clp", integrate=True)
                    row = {"case": case, "level": level, "mode": mode, "runs": {}}
                    report["comparisons"].append(row)
                    references = {}
                    for backend, worker in workers.items():
                        if backend == "host" and mode == "full" and args.backend == "cuda":
                            continue
                        print(case, level, mode, backend, file=sys.stderr, flush=True)
                        report["active"] = {"case": case, "level": level, "mode": mode, "backend": backend}
                        run = measure(q, backend, worker, references, args)
                        seconds = run["median_seconds"]
                        if mode == "full" and args.workers > 1:
                            report["active"]["workers"] = args.workers
                            print(f"Checking {args.workers} concurrent {backend} solves", file=sys.stderr, flush=True)
                            run["parallel"] = throughput(q, worker, backend, args.workers, references, seconds)
                        del report["active"]
                        row["runs"][backend] = run
                        run["speedup_vs_cpu"] = row["runs"]["cpu"]["median_seconds"] / seconds
                        if backend == args.backend and args.hourly_usd is not None:
                            run["estimated_usd_per_request"] = args.hourly_usd * seconds / 3600
    report["passed"] = True


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--backend", choices=("host", "cuda"), default="cuda")
    cli.add_argument("--mode", choices=("screen", "full", "both"), default="screen")
    cli.add_argument("--cases", nargs="+", choices=CASES, default=list(CASES))
    cli.add_argument("--levels", nargs="+", type=int, choices=range(7, 11), default=[7])
    cli.add_argument("--workers", type=int, default=1,
                     help="Additionally benchmark a concurrent batch per backend for full solves")
    cli.add_argument("--warmups", type=int, default=0)
    cli.add_argument("--repeats", type=int, default=1)
    cli.add_argument("--hourly-usd", type=float, help="Hourly price for the target worker's entire instance")
    cli.add_argument("--output", type=Path, help="JSON report, defaults to stdout")
    args = cli.parse_args(argv)
    if args.workers < 1 or (args.workers > 1 and args.mode == "screen"):
        cli.error("Need positive workers and full comparisons for parallel timing")
    if args.warmups < 0 or args.repeats < 1:
        cli.error("Need nonnegative warmups and positive repeats")
    if args.hourly_usd is not None and not (math.isfinite(args.hourly_usd) and args.hourly_usd > 0):
        cli.error("Expected a finite positive hourly price")
    report = {"passed": False, "backend": args.backend, "hourly_usd": args.hourly_usd,
              "warmups": args.warmups, "repeats": args.repeats, "workers": {},
              "comparisons": [], "limits_relative_absolute": LIMITS}
    try:
        benchmark(args, report)
    except (ValueError, KeyError, TypeError, RuntimeError, OSError, AssertionError) as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        print(report["error"], file=sys.stderr)
    data = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.parent.mkdir(exist_ok=True, parents=True)
        args.output.write_text(data)
    else:
        sys.stdout.write(data)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
