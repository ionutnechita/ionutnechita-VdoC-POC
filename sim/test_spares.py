import unittest

from . import continuous as co
from . import lifetime, spares


class Spares(unittest.TestCase):
    def test_eight_tiles_match_current_max(self):
        a = spares.state((8, "active", 8, 30.0, 740.0))[0]
        self.assertAlmostEqual(a, co.max_state((8, 30.0, 740.0))[0], places=6)

    def test_cold_spare_does_not_wear(self):
        cond = spares.state((10, "rece", 10, 30.0, 740.0))[1]
        self.assertEqual([z[3] for z in cond], [1.0] * 8 + [0.0] * 2)
        self.assertEqual(lifetime.em_rate(*cond[-1]), 0.0)

    def test_rotation_shares_the_same_work(self):
        cond = spares.state((10, "rotatie", 10, 30.0, 740.0))[1]
        self.assertAlmostEqual(sum(z[3] for z in cond), 8.0)

    def test_power_stays_under_limit(self):
        for mode in spares.MODES:
            self.assertLessEqual(spares.state((10, mode, 10, 30.0, 740.0))[2], 740.0)

    def test_everything_fits_on_the_disc(self):
        self.assertLess(spares.area(10), 0.8 * spares.DISC_CM2)


if __name__ == "__main__":
    unittest.main()
