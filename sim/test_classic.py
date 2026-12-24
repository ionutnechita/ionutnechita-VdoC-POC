"""python3 -m unittest sim.test_classic"""
import unittest

from . import classic as c


class TestClassic(unittest.TestCase):
    def test_calibration(self):
        self.assertAlmostEqual(8 * c.TILE * c.XEON, 3190 / 2 * 1.93)
        w = c.Mixed(0, 8).steady(0, 1.0, 0, 8)[0] / (1 + c.P4.loss)
        self.assertAlmostEqual(w / 600, 1, places=1)

    def test_best_respects_limits_and_grows(self):
        last = 0.0
        for n in (4, 9, 16, 24):
            x, _f, _k, w, t = c.best(c.Mixed(0, n), "cpu", c.SET_W)
            self.assertLessEqual(w, c.SET_W)
            self.assertLessEqual(t, 95.0)
            self.assertGreater(x, last)
            last = x

    def test_amdahl(self):
        self.assertAlmostEqual(c.amdahl(0.0, 20), 1.0)
        self.assertAlmostEqual(c.amdahl(1.0, 20), 20.0)
        self.assertAlmostEqual(c.amdahl(0.5, 1e12), 2.0)

    def test_idle_silicon_costs_power(self):
        a = c.best(c.Mixed(0, 9), "cpu", c.SET_W)[3]
        b = c.Mixed(8, 9).steady(0, 1.0, 0, 9)[0]
        self.assertGreater(b, a)


if __name__ == "__main__":
    unittest.main()
