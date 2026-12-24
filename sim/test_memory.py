"""python3 -m unittest sim.test_memory"""
import unittest
from dataclasses import replace

from . import memory as m
from . import vdoc5 as v5


class TestMemory(unittest.TestCase):
    def test_old_hierarchy_matches_vdoc5(self):
        t = v5.Tech()
        self.assertAlmostEqual(m.classic(t, m.OLD)[0], v5.classic(t)[0], places=6)

    def test_wait_share_reproduces_measurement(self):
        """Modelul reda raportul de timpi din care a fost calibrat."""
        for ratio in (93.9 / 99.4, .79):
            s = m.wait_share(ratio)
            self.assertAlmostEqual(1 / m.bounded(1, s, 1 / m.BW_GAIN), 1 / ratio, places=9)

    def test_more_local_never_hurts(self):
        a, b = (m.classic(v5.Tech(), replace(m.BASE, hit=h)) for h in (.6, .9))
        self.assertGreater(b[0], a[0])
        self.assertLess(b[3], a[3])


if __name__ == "__main__":
    unittest.main()
