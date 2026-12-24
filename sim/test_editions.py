import unittest

from . import editions as ed
from .run_v3 import SECONDS, STARTS
from .run_v6 import NEW


class Editions(unittest.TestCase):
    def test_windows_are_fresh(self):
        old = [*STARTS, *NEW]
        self.assertTrue(all(abs(a - b) >= SECONDS for a in ed.FRESH for b in old))

    def test_ten_tiles_save_energy_over_baseline(self):
        a, b = (ed.job(("conv", ed.FRESH[0], .4, i))["j_per_work"] for i in (0, 3))
        self.assertLess(b, 0.8 * a)

    def test_price_order(self):
        eco, m8, m10 = (ed.usd(i) for i in (1, 2, 3))
        self.assertTrue(eco < m8 < m10)


if __name__ == "__main__":
    unittest.main()
