"""python3 -m unittest sim.test_sim"""
import unittest

from . import transient
from .model import POLICIES, PROFILES, WORKLOADS, Params, Profile, make_workload, scaled, simulate

DT = 0.005


class TestModel(unittest.TestCase):
    def test_profile_cannot_exceed_800(self):
        with self.assertRaises(ValueError):
            Profile(cap_w=801.0)

    def test_cap_and_temperature(self):
        hot = scaled(Params(), dyn_w=2.0)     # siliciu mult peste buget
        for w in WORKLOADS:
            tr = make_workload(w, 30, DT, 1)
            for pol in POLICIES:
                for prof in PROFILES.values():
                    for par in (Params(), hot):
                        r = simulate(pol, prof, tr, DT, par)
                        self.assertLessEqual(r["peak_w"], prof.cap_w + 1e-6)
                        self.assertLess(r["tmax_c"], 95.0)

    def test_work_is_conserved(self):
        tr = make_workload("mixt", 30, DT, 2)
        asked = sum(map(sum, tr)) * DT
        for pol in POLICIES:
            r = simulate(pol, PROFILES["edge"], tr, DT)
            self.assertAlmostEqual(r["work"] + r["left"], asked, places=6)

    def test_deterministic(self):
        tr = make_workload("ai", 5, DT, 3)
        self.assertEqual(simulate(POLICIES[4], PROFILES["auto"], tr, DT, seed=1),
                         simulate(POLICIES[4], PROFILES["auto"], tr, DT, seed=1))

    def test_time_step_converged(self):
        out = [simulate(POLICIES[4], PROFILES["datacenter"],
                        make_workload("mixt", 30, dt, 0), dt)["j_per_work"]
               for dt in (0.005, 0.0025)]
        self.assertLess(abs(out[0] / out[1] - 1), 0.01)


class TestLimiter(unittest.TestCase):
    def test_full_limiter_holds_cap(self):
        for seed in range(100, 130):
            self.assertEqual(transient.run("reactiv+rampa", seed)["bad"], 0)

    def test_no_limiter_violates(self):
        self.assertGreater(transient.run("fara", 0)["bad"], 0)


if __name__ == "__main__":
    unittest.main()
