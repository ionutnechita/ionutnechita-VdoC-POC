"""python3 -m unittest sim.test_layers"""
import math
import unittest
from dataclasses import replace

from . import layers as L


class TestLayers(unittest.TestCase):
    def test_vapour_balance(self):
        """In regim stabil: exces = evaporare * timp de schimb / volum."""
        p = replace(L.Leak(), exchange_s=10.0)
        h = L.Humidity(p, 45.0)
        for _ in range(500):
            h.step(0.1, 45.0, 1e-6)
        want = 45 + 100 * 1e-6 * 10 / (10e-6 * 23)
        self.assertAlmostEqual(h.gap, want, delta=0.1)

    def test_no_evaporation_short_time(self):
        """Fara evaporare, scurtul vine la volum critic / debit + dendrite."""
        p = replace(L.Leak(), evap_g_s=0.0)
        for rate, short, _, contact in L.leaks((p, 0, 40, 1e9)):
            self.assertAlmostEqual(short, 300 / rate + 40, delta=1.01)
            self.assertGreater(contact, 0)

    def test_oect_aging_and_monotony(self):
        p = L.Leak()
        d = [L.oect_delay(p, x) for x in (0, 16, 30)]
        self.assertAlmostEqual(d[0], -60 * math.log(0.88))
        self.assertLess(d[0], d[1])
        self.assertLess(d[1], d[2])
        ev = L.leaks((p, 1, 60, 20.0))
        self.assertGreaterEqual(L.in_time(p, ev, True, d[0]), L.in_time(p, ev))

    def test_quantum_published_points(self):
        # Karalekas et al.: 2500 de masuratori -> 88,5 ms
        self.assertAlmostEqual(L.iteration_s("local", 2500), 0.0885)
        self.assertAlmostEqual(L.reaction_us(3.96, 63.0), 72.46)


if __name__ == "__main__":
    unittest.main()
