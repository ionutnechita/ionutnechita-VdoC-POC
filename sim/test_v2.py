"""python3 -m unittest sim.test_v2"""
import unittest

from . import model, v2

DT = 0.005
PR = model.PROFILES["datacenter"]


class TestV2(unittest.TestCase):
    def test_reduces_to_policy_e(self):
        for w in model.WORKLOADS:
            tr = model.make_workload(w, 30, DT, 0)
            a = model.simulate(model.POLICIES[1], PR, tr, DT)
            b = v2.simulate(v2.Strategy(), PR, tr, DT)
            for key in ("energy_j", "work", "peak_w", "tmax_c"):
                self.assertAlmostEqual(a[key] / b[key], 1, places=3, msg=key)

    def test_work_conserved_and_cap_held(self):
        hot = model.scaled(model.Params(), dyn_w=3.0)
        for name in ("datacenter", "edge"):
            pr = model.PROFILES[name]
            tr = model.make_workload("suprasarcina", 30, DT, 1)
            asked = sum(map(sum, tr)) * DT
            for s in v2.STEPS:
                for p in (model.Params(), hot):
                    r = v2.simulate(s, pr, tr, DT, p)
                    self.assertAlmostEqual(r["work"] + r["left"], asked, places=6)
                    self.assertLessEqual(r["peak_w"], pr.cap_w + 1e-6)

    def test_sustained_within_limits(self):
        for pr in model.PROFILES.values():
            for s in v2.STEPS:
                x, f, v, t, w = v2.sustained(s, pr)
                self.assertGreater(x, 0.0)
                self.assertLessEqual(w, pr.cap_w)
                self.assertLessEqual(t, 95.0)


if __name__ == "__main__":
    unittest.main()
