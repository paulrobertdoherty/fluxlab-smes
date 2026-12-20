"""Check that a missing accelerator, disagreement or expired budget stops the pilot."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pilot


class Pilot(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name)
        self.args = ["--out", folder.name]
        self.report = {"passed": True, "backend": "cuda", "comparisons": [
            {"case": "512", "mode": name, "level": 10, "runs": {
                "cpu": {"median_seconds": cpu}, "cuda": {"median_seconds": gpu}}}
            for name, cpu, gpu in (("screen", 2., .5), ("full", 40., 10.))]}
        (self.out / "parity.json").write_text(json.dumps(self.report))

    @patch("pilot.os.execv")
    @patch("pilot.benchmark.main", return_value=1)
    def test_fail_closed_even_with_old_success(self, check, launch):
        self.assertEqual(pilot.main(self.args), 1)
        launch.assert_not_called()

    @patch("pilot.os.execv")
    @patch("pilot.benchmark.main", return_value=0)
    def test_expired(self, check, launch):
        with patch("pilot.time.monotonic", side_effect=[0., 1900.]):
            self.assertEqual(pilot.main(self.args), 75)
        launch.assert_not_called()

    @patch("pilot.os.execv")
    @patch("pilot.benchmark.main", return_value=0)
    def test_search_only_after_both_controls(self, check, launch):
        self.assertEqual(pilot.plan(self.report, "cuda"), (28., 112.))
        with self.assertRaises(ValueError):
            pilot.plan(self.report, "host")
        with patch("pilot.time.monotonic", side_effect=[2., 64.]):
            pilot.main(self.args + ["--seconds", "100"])
        command = launch.call_args.args[1]
        self.assertIn("both", check.call_args.args[0])
        self.assertIn("search", command)
        self.assertIn(str(self.out / "run"), command)
        self.assertEqual(command[-1], "38.0")
