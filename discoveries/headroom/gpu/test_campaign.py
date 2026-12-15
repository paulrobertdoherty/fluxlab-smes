"""Small deterministic campaign tests. No compiler, GPU or solver invocation."""
from contextlib import closing, redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import campaign as c


class Campaign(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.args = c.options(["--out", str(self.path), "--population", "4",
                               "--shortlist", "2", "--generations", "2", "--finalists", "2"])
        self.calls = []
        self.fail_at = self.reject_cpu_level = None
        self.screens_ok = True
        self.digest = "one"

        def open_worker(backend):
            return Worker(self, backend)

        self.enter_patches(Runner=open_worker, backend_id=lambda b: self.digest + b,
                           evaluate=lambda q, r: r)

    def enter_patches(self, **replacements):
        patcher = patch.multiple(c, **replacements)
        patcher.start()
        self.addCleanup(patcher.stop)

    def execute(self, stop=lambda: False):
        with closing(sqlite3.connect(self.path / "checkpoint.sqlite3", isolation_level=None)) as db:
            with redirect_stdout(io.StringIO()):
                c.execute(self.args, db, stop)

    def read(self, name="summary"):
        return json.loads((self.path / (name + ".json")).read_bytes())

    def test_multiple_changes_and_frozen_setpoints(self):
        self.execute()
        summary = self.read()
        self.assertEqual({k: v["count"] for k, v in summary["calls"].items()},
                         {"screen": 32, "full": 4, "verify": 8})
        selected = self.read("search")["finalists"]
        self.assertEqual(len(selected), 2)
        # The fixture reverses the order for independent CPU solves.
        self.assertEqual(summary["ranking"], [f["id"] for f in reversed(selected)])
        for f in selected:
            q = self.read("study_" + str(f["id"]))
            self.assertEqual(q, f["request"])
            self.assertEqual(q["config"]["current"], 16001.6)
            self.assertEqual(q["config"]["fill"], .178)
            expected = deepcopy(c.BASE)
            expected["config"].update({k: q["config"][k] for k in ("contour", "current", "fill")})
            self.assertEqual(q, dict(expected, integrate=True))
            a = q["config"]["contour"]
            b = c.BASE["config"]["contour"]
            changed = sum(x != y for k in c.STEPS for x, y in zip(a[k], b[k]))
            self.assertGreaterEqual(changed, 2)
            for level in c.LEVELS:
                self.assertIn(("cpu", dict(q, level=level)), self.calls)
        self.assertEqual(len(summary["ranking"]), 2)
        self.assertTrue(all(f["improved_all_levels"] for f in summary["finalists"]))

    def test_resume_in_screen_full_and_verify(self):
        for boundary in (3, 17, 38):
            with self.assertRaises(c.Paused):
                self.execute(lambda: len(self.calls) == boundary)
        self.assertFalse((self.path / "summary.json").exists())
        self.execute()
        self.assertEqual(len(self.calls), 44)
        first = self.read()
        self.execute()
        self.assertEqual(len(self.calls), 44)
        self.assertEqual(first, self.read())
        actual = self.calls
        self.calls = []
        self.args.out = self.path = self.path / "fresh"
        self.path.mkdir()
        self.execute()
        self.assertEqual(self.calls, actual)
        self.assertEqual(first["finalists"], self.read()["finalists"])

    def test_worker_failure_aborts_and_retries_only_uncommitted_call(self):
        self.fail_at = 17
        with self.assertRaisesRegex(RuntimeError, "device lost"):
            self.execute()
        self.execute()
        self.assertEqual(self.calls[16], self.calls[17])
        self.assertEqual(len(self.calls), 45)

    def test_reject_incompatible_resume(self):
        with self.assertRaises(c.Paused):
            self.execute(lambda: True)
        self.args.seed += 1
        with self.assertRaisesRegex(ValueError, "settings"):
            self.execute()
        self.args.seed -= 1
        self.digest = "two"
        with self.assertRaisesRegex(ValueError, "settings"):
            self.execute()

    def test_cpu_verification_decides_ranking_and_can_run_separately(self):
        self.args.stage = "search"
        self.execute()
        self.assertFalse((self.path / "summary.json").exists())
        self.assertTrue(all(b == "cuda" for b, q in self.calls))
        self.calls.clear()
        self.args.stage = "verify"
        self.reject_cpu_level = 9
        self.execute()
        self.assertEqual([b for b, q in self.calls], ["cpu"] * 8)
        self.assertFalse(self.read()["ranking"])
        self.assertFalse(any(f["verified"] for f in self.read()["finalists"]))

    def test_no_pass_no_promotion(self):
        self.screens_ok = False
        self.execute()
        self.assertTrue(all(q["mode"] == "screen" for b, q in self.calls))
        self.assertEqual(self.read()["ranking"], [])

    def test_incomplete_search_cannot_be_verified(self):
        with self.assertRaises(c.Paused):
            self.execute(lambda: len(self.calls) == 20)
        self.args.stage = "verify"
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.execute()
        self.assertEqual(len(self.calls), 20)

    def test_bad_screen_is_never_cached(self):
        with patch.object(Worker, "run", return_value={"cases": [{"n": 0}]}):
            with self.assertRaisesRegex(ValueError, "Invalid screen"):
                self.execute()
        self.execute()
        self.assertEqual(len(self.calls), 44)


class Worker:
    def __init__(self, test, backend):
        self.test, self.backend = test, backend
        self.info = "fake " + backend

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def run(self, q):
        self.test.calls.append((self.backend, deepcopy(q)))
        if len(self.test.calls) == self.test.fail_at:
            raise RuntimeError("device lost")
        level = q["level"]
        if q["mode"] == "screen":
            case = dict(n=128, bearing=80 if self.test.screens_ok else 100,
                        fill=.1772 if level == 9 else .16, pack=1000, beam=200, attachments=100)
            return dict(drive=16000. + level - 7, cases=[case], peak=14., diameter=39.8)
        score = sum(q["config"]["contour"]["a"]) + sum(q["config"]["contour"]["c"])
        return dict(study_pass=level != self.test.reject_cpu_level,
                    wh_kg=18. + score * (.01 if self.backend == "cpu" else -.01),
                    compression_over_energy=.3)


if __name__ == "__main__":
    unittest.main()
