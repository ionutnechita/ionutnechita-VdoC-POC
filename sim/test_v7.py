"""python3 -m unittest sim.test_v7"""
import unittest
from dataclasses import replace

from . import model, run_v7 as r7, v2

DT = 0.005


class TestV7(unittest.TestCase):
    def test_proof_time_from_published_values(self):
        self.assertAlmostEqual(r7.PROOF_S, 3.811, places=3)

    def test_latency_and_work(self):
        """O dovada rapida dureaza cel putin W; una in ritm, exact intervalul ales."""
        idle = [[0.0] * 6] * round(24 / DT)
        for s, n in ((r7.MAX, 1), (r7.ZKED, 3)):
            for paced in (False, True):
                tr, log = r7.add_proofs(idle, DT, n, paced), []
                r = v2.simulate(s, r7.DC, tr, DT, r7.P4, log=log)
                self.assertAlmostEqual(r["work"], 2 * n * r7.PROOF_S, places=6)
                for t in r7.latencies(tr, log, DT):
                    self.assertGreaterEqual(t, r7.PACE_S - DT if paced else r7.PROOF_S)
                    self.assertLess(t, r7.DEADLINE_S)

    def test_cap_held_for_every_order(self):
        hot = model.scaled(r7.P4Q, dyn_w=3.0)
        tr = r7.add_proofs(model.make_workload("suprasarcina", 12, DT, 1), DT, 3, False)
        asked = sum(map(sum, tr)) * DT
        for o in r7.ORDERS.values():
            r = v2.simulate(replace(r7.ZKED, order=o), r7.DC, tr, DT, hot)
            self.assertLessEqual(r["peak_w"], 800 + 1e-6)
            self.assertAlmostEqual(r["work"] + r["left"], asked, places=6)

    def test_order_decides_who_is_cut(self):
        c = {o: v2.Chip(replace(r7.MAX, order=o), r7.DC, r7.P4Q) for o in ("a|z|c", "z|a|c")}
        for o, chip in c.items():
            def cost(fr):
                return chip.total(fr, [1.0] * chip.n, [60.0] * chip.n, [.05] * chip.n, 20.0)[0]
            full = cost([1.0] * chip.n)
            f = v2.limit(chip, [1.0] * chip.n, cost, full - 5)
            self.assertEqual(f[chip.zk[0]] < 1, o == "z|a|c")
            self.assertEqual(f[0] < 1, o == "a|z|c")


if __name__ == "__main__":
    unittest.main()
