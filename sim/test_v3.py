"""python3 -m unittest sim.test_v3"""
import unittest
from dataclasses import replace

from . import cost, model, traces, v2


class TestV3(unittest.TestCase):
    def test_trace_mean_and_shape(self):
        for n in traces.NAMES:
            w = traces.load(n, 8.0)
            self.assertAlmostEqual(sum(w) / len(w), 1.0)
            tr = traces.demand(n, 60, 60, 0.005, 0.4)
            self.assertEqual(len(tr), 12000)
            self.assertGreaterEqual(min(map(min, tr)), 0.0)

    def test_trace_work_conserved_under_cap(self):
        pr = model.PROFILES["datacenter"]
        for n in traces.NAMES:
            tr = traces.demand(n, 350, 30, 0.005, 0.6)
            asked = sum(map(sum, tr)) * 0.005
            for s in (v2.Strategy(), v2.V3):
                r = v2.simulate(s, pr, tr, 0.005)
                self.assertAlmostEqual(r["work"] + r["left"], asked, places=6)
                self.assertLessEqual(r["peak_w"], 800 + 1e-6)

    def test_cost_limits(self):
        c = cost.CostParams()
        self.assertEqual(cost.die_yield(replace(c, d0=0.0), 8.0), 1.0)
        # exemplu calculat separat: (1 + 0.15/3)^-3
        self.assertAlmostEqual(cost.die_yield(c, 1.5), 0.863838, places=5)
        self.assertGreater(cost.die_cost(c, 8.0), 4 * cost.die_cost(c, 2.0))
        self.assertAlmostEqual(cost.assembly_yield(c, 8, 0), 0.99 ** 10)
        self.assertAlmostEqual(cost.assembly_yield(c, 8, 8), 0.99 ** 2)
        self.assertGreater(cost.assembly_yield(c, 8, 1), cost.assembly_yield(c, 8, 0))
        self.assertAlmostEqual(cost.energy_usd(c, 1000.0, 1.0), 8760 * 1.3 * 0.2)


if __name__ == "__main__":
    unittest.main()
