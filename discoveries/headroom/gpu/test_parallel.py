"""Check addition order, overlapping truss solves and deterministic recovery."""
from contextlib import closing, redirect_stdout
import ctypes as ct
import io
import json
import math
from pathlib import Path
import sqlite3
import tempfile
from threading import Barrier, Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import benchmark
import campaign
import test_benchmark
import test_campaign
import test_kernels


class ScreenOrder(unittest.TestCase):
    def test_midpoint_uses_cuda_lane_order(self):
        # Distinct parallel line sources, with a partially filled third warp.
        # At the first midpoint the only field component is along z.
        geom, terms = [], []
        for i in range(37):
            y = i / 16
            geom.extend([0, y, 0, 2, 0, 0])
            x = 2 / math.sqrt(12.)
            inv = 1 / math.sqrt((x*x + y*y) + .25)
            terms.extend([-y * (inv * inv * inv)] * 2)
        lanes = [0.] * 32
        serial = 0.
        for j, term in enumerate(terms):
            lanes[j % 32] += term
            serial += term
        for shift in (16, 8, 4, 2, 1):
            for lane in range(shift):
                lanes[lane] += lanes[lane + shift]
        self.assertNotEqual(lanes[0], serial)
        with tempfile.TemporaryDirectory() as path:
            lib = test_kernels.library(path, "host", 90)
            out = test_kernels.array([0.] * (37 * 9))
            status = lib.gpu_screen(37, test_kernels.array(geom), .5, out, ct.byref(ct.c_double()))
            self.assertEqual(status, 0)
            self.assertEqual(out[8], lanes[0])


class Parallel(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_same_search_and_verification_for_one_or_three_workers(self):
        fixture = SimpleNamespace(calls=[], fail_at=None, reject_cpu_level=None, screens_ok=True)

        def run(workers):
            out = self.root / str(workers)
            out.mkdir()
            args = campaign.options(["--out", str(out), "--workers", str(workers),
                                     "--population", "6", "--shortlist", "3", "--finalists", "2"])
            with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
                campaign.execute(args, db, lambda: False)
            results = json.loads((out / "summary.json").read_text())
            return (out / "search.json").read_bytes(), results["finalists"], results["ranking"]

        with patch.object(campaign, "Runner", lambda b: test_campaign.Worker(fixture, b)), \
                patch.object(campaign, "backend_id", str), \
                patch.object(campaign, "evaluate", lambda q, r: r), redirect_stdout(io.StringIO()):
            self.assertEqual(run(1), run(3))

    def exercise(self, fail):
        # Both workers must enter before either can return. The coordinator
        # drains the other job on failure or stop, then resumes with one worker.
        barrier = Barrier(2, timeout=5)
        stopped = Event()
        jobs = [(i, campaign.BASE) for i in range(4)]
        calls = []

        def solve(worker, candidate, stage, q):
            calls.append(candidate)
            if worker != "resume":
                barrier.wait()
                stopped.set()
                if fail and candidate == 0:
                    raise RuntimeError("worker lost")
            return {"id": candidate}, .5

        with closing(sqlite3.connect(":memory:", isolation_level=None)) as db, \
                patch.object(campaign, "solve", solve):
            db.execute("CREATE TABLE solves(id, stage, level, request, result, seconds,"
                       "PRIMARY KEY(id,stage,level))")
            with self.assertRaises(RuntimeError if fail else campaign.Paused):
                campaign.batch(db, stopped.is_set, ["a", "b"], "full", jobs)
            self.assertEqual(sorted(calls), [0, 1])
            calls.clear()
            results = campaign.batch(db, lambda: False, ["resume"], "full", jobs)
            self.assertEqual(calls, [0, 2, 3] if fail else [2, 3])
            self.assertEqual([m["id"] for m in results], list(range(4)))

    def test_pause_drains_and_resumes(self):
        self.exercise(False)

    def test_failure_keeps_successful_sibling(self):
        self.exercise(True)

    @patch.object(benchmark, "evaluate", return_value=test_benchmark.METRICS)
    def test_parallel_comparison_rejects_bad_sibling(self, evaluate):
        q = dict(mode="clp", level=7, config=dict(count=1))
        ref = benchmark.numbers(q, test_benchmark.full())[0]
        with patch.object(benchmark, "Runner") as make:
            first = make.return_value.__enter__.return_value
            first.run.side_effect = [test_benchmark.full(), dict(test_benchmark.full(), mesh_cells=0)]
            with self.assertRaisesRegex(ValueError, "mesh_cells"):
                benchmark.throughput(q, first, "cuda", 2, {"cpu": ref}, 10.)


if __name__ == "__main__":
    unittest.main()
