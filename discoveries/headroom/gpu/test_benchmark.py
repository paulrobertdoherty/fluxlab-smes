"""Exercise parity and reporting with small deterministic solver responses."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import benchmark as bench


def screen():
    return dict(drive=16066., peak=14.74, diameter=39.84, cases=[
        dict(n=128, fill=.17, bearing=77., beam=300000., attachments=370000., pack=1e6)])


def full():
    return dict(level=7, feasible=True, mechanical_supported=True, violations=[],
                energy_j=1.3e11, field_energy_j=1.27e11, mesh_cells=7040,
                matrix=[[94.]], major_radial_force_n=8.9e9,
                loads=[dict(inward_n=4.5e9, outward_n=1.3e9, circumferential_n=-1.6e7,
                            net_force_n=[0., 0., 0.], torque_nm=[0., 0., 0.])],
                force_samples=[dict(coil=0, position=[20., 0., 0.], force=[1e6, 0., 0.])])


METRICS = dict(study_pass=True, violations=[], energy_kwh=36677., mass_kg=2e6, wh_kg=17.6,
               compression_over_energy=.43, peak_t=14.74, stray_mt_35m=231., current_margin=.2,
               bearing_mpa=77., field_residual=.025, diameter_m=39.84, virial_residual=.04,
               equilibrium_residual=1e-10, strength_utilization=1., buckling_utilization=1.)


class Parity(unittest.TestCase):
    @patch.object(bench, "evaluate", return_value=METRICS)
    def test_full_checks(self, evaluate):
        q = dict(mode="clp", level=7, config=dict(count=1))
        reference, _ = bench.numbers(q, full())
        for keys, value in [
            (("force_samples", 0, "force", 2), .01),
            (("force_samples", 0, "force", 1), float("nan")),
            (("matrix", 0, 0), 90.),
            (("field_energy_j",), 1.3e11),
            (("loads", 0, "net_force_n", 0), .1),
            (("violations",), ["buckling"]),
            (("mechanical_supported",), False),
            (("force_samples",), []),
        ]:
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                r = full()
                item = r
                for key in keys[:-1]:
                    item = item[key]
                item[keys[-1]] = value
                bench.compare(reference, bench.numbers(q, r)[0])
        evaluate.return_value = dict(METRICS, study_pass=False)
        with self.assertRaises(ValueError):
            bench.numbers(q, full())

    def test_legacy_screen_tolerance_is_not_fp64_tolerance(self):
        base = {"screen": {"peak": 15.}}
        other = {"screen": {"peak": 15.0001}}
        bench.compare(base, other, legacy=True)
        with self.assertRaises(ValueError):
            bench.compare(base, other)
        attachment = {"screen": {"attachments": 1000.}}
        change = {"screen": {"attachments": 1001.5}}
        self.assertEqual(bench.compare(attachment, change, legacy=True), {"legacy_attachments_kg": 1.5})
        with self.assertRaises(ValueError):
            bench.compare(attachment, change)
        with self.assertRaises(ValueError):
            bench.compare(attachment, {"screen": {"attachments": 1003.}}, legacy=True)

    @patch("sys.stderr")
    @patch.object(bench, "backend_id", side_effect=str)
    @patch.object(bench, "Runner")
    def test_report(self, runner, digest, stderr):
        responses = {key: screen() for key in ("cpu", "host", "cuda")}

        def worker(key):
            proc = MagicMock()
            proc.__enter__.return_value.info = {"backend": key}
            proc.__enter__.return_value.run.return_value = responses[key]
            return proc

        runner.side_effect = worker
        with tempfile.TemporaryDirectory() as path:
            out = Path(path) / "results.json"
            args = ["--cases", "512", "--repeats", "2", "--warmups", "1",
                    "--hourly-usd", "2", "--output", str(out)]
            responses["cuda"]["_timing_s"] = {"screen_kernel": .01}
            self.assertEqual(bench.main(args), 0)
            result = json.loads(out.read_text())
            self.assertTrue(result["passed"])
            gpu = result["comparisons"][0]["runs"]["cuda"]
            self.assertEqual(len(gpu["seconds"]), 2)
            self.assertEqual(gpu["stage_median_seconds"]["screen_kernel"], .01)
            self.assertAlmostEqual(gpu["estimated_usd_per_request"], gpu["median_seconds"] * 2 / 3600)
            responses["cuda"]["peak"] += .0001
            self.assertEqual(bench.main(args), 1)
            bad = json.loads(out.read_text())
            self.assertFalse(bad["passed"])
            self.assertIn("fp64_screen", bad["error"])
            responses["cuda"] = {"error": "invalid geometry"}
            self.assertEqual(bench.main(args), 1)
            self.assertIn("invalid geometry", json.loads(out.read_text())["error"])
            runner.side_effect = RuntimeError("No device")
            self.assertEqual(bench.main(args), 1)
            self.assertIn("No device", json.loads(out.read_text())["error"])


if __name__ == "__main__":
    unittest.main()
