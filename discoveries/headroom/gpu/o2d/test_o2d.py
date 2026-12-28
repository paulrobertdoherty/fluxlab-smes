"""Run here after compiling circles_host.so. Also exercised in the container build."""

import unittest

import numpy as np

from circles import CAMPAIGN, Circles, expand
from search import START, compare, objective, TRACKS
from screen import frame, geometry, grade, rank
from common import read
from graded import field, response
from wheel import em_price


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host = Circles("host")
        cls.x = START[0] + [1.018]
        cls.packs = geometry(cls.x)
        cls.control = read(CAMPAIGN / "wheel_fork.json")["packs_um"]

    def test_pair_layout_and_reflection(self):
        pairs = [self.control, self.packs]
        result = self.host(pairs, 16)
        for packs, half in zip(pairs, result):
            ref = response(dict(zip("rzwh", np.array(packs).T / 1e6)), 16)
            c = expand(packs, half)
            compare(c[-1], ref[-1])
            for key in ("force", "peak", "energy", "gross"):
                np.testing.assert_allclose(field(c, [1.1, 1., .96, 1., 1.1])[key],
                                           field(ref, [1.1, 1., .96, 1., 1.1])[key],
                                           rtol=1e-9, atol=1e-3)

    def test_domain(self):
        for index in [(0, 0), (0, 1), (0, 2), (2, 3)]:
            bad = np.array(self.packs)
            bad[index] += 1
            with self.assertRaises(ValueError):
                self.host([bad], 16)
        for p, k in [([], 16), ([self.packs[:4]], 16), ([self.packs], 24),
                     ([np.array(self.packs, float)], 32), ([self.packs] * 257, 32)]:
            with self.assertRaises(ValueError):
                self.host(p, k)

    def test_parity_fails_closed(self):
        ref = self.host([self.packs], 16)[0]
        for value in (np.nan, 1.):
            other = ref.copy()
            other[-1, -1, -1, -1, -1] = value
            with self.assertRaises(ArithmeticError):
                compare(ref, other)

    def test_balance(self):
        m = frame(self.x)["m"]
        half = self.host([self.packs], 32)[0]
        c = expand(self.packs, half)
        ratio = grade(c, m)
        np.testing.assert_equal(ratio, ratio[::-1])
        demand = em_price(field(c, ratio), m)["required"]
        for j in (0, 1):
            for sign in (-1, 1):
                shifted = ratio.copy()
                shifted[[j, 4 - j]] += .001 * sign
                self.assertGreater(em_price(field(c, shifted), m)["required"], demand)
        row = rank(self.x, half)
        self.assertGreater(row["min_MN_m"], 0)
        self.assertGreater(objective(TRACKS["clearance"], row), row["estimate_kg"])
        self.assertAlmostEqual(row["estimate_Wh_kg"], 21.32123, places=4)

    def test_coarse_positive_can_be_unstable(self):
        x = [1.1710454, 1.021081, 1.0014183, .3801867, .0585558, .0412656, .0125856,
             .015, .0220739, 12.3787717, .7381971, .5529431, 368., 1.018]
        self.assertGreater(rank(x, self.host([geometry(x)], 16)[0])["min_MN_m"], 0)
        self.assertEqual(rank(x, self.host([geometry(x)], 32)[0]), {"reject": "unstable"})


if __name__ == "__main__":
    unittest.main()
