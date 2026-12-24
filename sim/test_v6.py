"""python3 -m unittest sim.test_v6"""
import unittest
from dataclasses import replace

from . import cost, model, run_v6 as r6, transient, v2


class TestV6(unittest.TestCase):
    def test_decoder_power_not_throttled_and_cap_held(self):
        """Limitarea taie AI-ul; consumul stratului 3 ramane in total."""
        hot = replace(model.scaled(model.Params(), dyn_w=3.0), quantum_w=r6.QPU_W, mol_w=1.0)
        tr = model.make_workload("suprasarcina", 20, 0.005, 1)
        asked = sum(map(sum, tr)) * 0.005
        for s in (r6.ECO, r6.MAX):
            r = v2.simulate(s, r6.DC, tr, 0.005, hot)
            self.assertLessEqual(r["peak_w"], 800 + 1e-6)
            self.assertAlmostEqual(r["work"] + r["left"], asked, places=6)
            c = v2.Chip(s, r6.DC, hot)
            self.assertGreaterEqual(c.overhead([0.0] * c.n), r6.QPU_W)

    def test_limiter_with_exempt_domain(self):
        for seed in range(5):
            r = transient.run("reactiv+rampa", seed, exempt_w=21.0)
            self.assertEqual(r["bad"], 0)

    def test_budget_adds_up(self):
        x = v2.sustained(r6.MAX, r6.at(r6.SET_W), r6.P4Q)
        parts, total = r6.breakdown(r6.MAX, r6.P4Q, x)
        self.assertAlmostEqual(sum(w for _, w in parts), x[4], places=1)
        self.assertLessEqual(total, r6.SET_W + 0.1)
        self.assertEqual(dict(parts)["3"], 19.0)

    def test_ratio_at_lower_continuous_power(self):
        for w, want in ((500.0, 1.50), (650.0, 1.65), (r6.SET_W, 1.82)):
            e, x = (v2.sustained(s, r6.at(w), p)[0] for s, p in ((r6.E, r6.OLD), (r6.MAX, r6.P4Q)))
            self.assertAlmostEqual(x / e, want, delta=0.01)

    def test_editions_and_price(self):
        self.assertEqual((r6.ECO.m, r6.MAX.m, v2.V3.m, r6.E.m), (4, 8, 8, 4))
        self.assertAlmostEqual(r6.price(r6.ECO), r6.price(r6.E))
        self.assertAlmostEqual(r6.price(r6.MAX),
                               3 * cost.chip_cost(cost.CostParams(), 8, 1, True))


if __name__ == "__main__":
    unittest.main()
