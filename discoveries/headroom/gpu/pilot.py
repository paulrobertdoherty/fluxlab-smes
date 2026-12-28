"""Run the full 512 control before spending time on a small, restartable search."""
import argparse
import json
import math
import os
from pathlib import Path
import sys
import time

import benchmark

HERE = Path(__file__).resolve().parent


def plan(report, backend):
    """Return a one-worker estimate. Four level-10 timings proxy levels 7–10."""
    if not report["passed"] or report["backend"] != backend:
        raise ValueError("No successful parity check for this worker")
    timings = {(r["case"], r["mode"], r["level"]): r["runs"] for r in report["comparisons"]}
    screen = timings["512", "screen", 10]
    full = timings["512", "full", 10]
    # Use two shortlist places because the partial mass can reverse close ranks.
    search = 16 * screen[backend]["median_seconds"] + 2 * full[backend]["median_seconds"]
    cpu = 16 * screen["cpu"]["median_seconds"] + 2 * full["cpu"]["median_seconds"]
    if not all(math.isfinite(x) and x > 0 for x in (search, cpu)):
        raise ValueError("Invalid benchmark times")
    return search, cpu


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True, help="Persistent pilot directory")
    cli.add_argument("--backend", default="cuda", choices=("host", "cuda"))
    cli.add_argument("--hourly-usd", type=float, help="Actual instance price, for estimates only")
    cli.add_argument("--workers", type=int, default=1, help="Workers for full comparison and provisional solves")
    cli.add_argument("--seconds", type=float, default=1800, help="Soft time limit including the benchmark")
    args = cli.parse_args(argv)
    if args.workers < 1:
        cli.error("Need at least one worker")
    if not math.isfinite(args.seconds) or args.seconds <= 0:
        cli.error("Provide finite positive seconds")
    deadline = time.monotonic() + args.seconds
    args.out.mkdir(parents=True, exist_ok=True)
    report = args.out / "parity.json"
    params = ["--backend", args.backend, "--cases", "512", "--levels", "10",
              "--mode", "both", "--workers", str(args.workers), "--output", str(report)]
    if args.hourly_usd is not None:
        params.extend(["--hourly-usd", str(args.hourly_usd)])
    if benchmark.main(params):
        print("Parity failed. Search was not started.", file=sys.stderr)
        return 1
    seconds, cpu = plan(json.loads(report.read_text()), args.backend)
    print(f"Single-worker search estimate {seconds:.1f} s, serial CPU reference {cpu:.1f} s. "
          "Excludes benchmarking, startup, final verification and idle time.", flush=True)
    if args.hourly_usd is not None:
        print(f"Single-worker estimated search cost at supplied rate USD {seconds * args.hourly_usd / 3600:.3f}",
              flush=True)
    left = deadline - time.monotonic()
    if left <= 0:
        print("Time allowance elapsed during validation. Increase --seconds and retry.", file=sys.stderr)
        return 75
    # Replace the launcher so the campaign receives termination signals directly.
    os.execv(sys.executable, [sys.executable, "-B", str(HERE / "campaign.py"),
             "--backend", args.backend, "--out", str(args.out / "run"), "--stage", "search",
             "--workers", str(args.workers), "--seed", "123", "--generations", "1", "--population", "4", "--shortlist", "2",
             "--finalists", "2", "--seconds", str(left)])


if __name__ == "__main__":
    sys.exit(main())
