"""python3 -m unittest sim.test_cost5"""
import unittest
from dataclasses import replace

from . import cost, cost5


class TestCost5(unittest.TestCase):
    def test_parts_add_up(self):
        k = cost5.chip(cost5.C5(), 31)
        self.assertAlmostEqual(sum(v for n, v in k.items() if n != "total"), k["total"])

    def test_perfect_process_is_sum_of_parts(self):
        """Fara defecte ramane doar materialul: placheta impartita la cipuri si operatiile."""
        c = replace(cost5.C5(), d0=0., dram_d0=0., layer_yield=1., bond_yield=1.)
        one = cost.die_cost(cost.CostParams(wafer_usd=c.a14 + 4 * c.dram, d0=0.), cost5.CPU_CM2)
        rest = 2 * cost.die_cost(cost.CostParams(wafer_usd=c.n5, d0=0.), 1.5) + 12 * 20 + 1800
        self.assertAlmostEqual(cost5.chip(c, 10)["total"], 10 * (one + 40) + rest)

    def test_losses_cost_money(self):
        c = cost5.C5()
        for k in ("layer_yield", "bond_yield"):
            worse = replace(c, **{k: getattr(c, k) - .03})
            self.assertGreater(cost5.chip(worse, 20)["total"], cost5.chip(c, 20)["total"])


if __name__ == "__main__":
    unittest.main()
