"""python3 -m unittest sim.test_vdoc5"""
import unittest

from . import classic as cl
from . import vdoc5 as v


class TestVdoc5(unittest.TestCase):
    def test_reduces_to_classic(self):
        """Fara tehnologie noua, modelul este cel din capitolul anterior."""
        a = v.classic(v.NOW, n=9)[0] * v.VENICE
        b = cl.best(cl.Mixed(0, 9), "cpu", cl.SET_W)[0] * cl.TILE
        self.assertAlmostEqual(a, b, places=6)

    def test_disc_area(self):
        t = v.Tech()
        for n_ai in (0, 8):
            used = v.tiles(t, n_ai) * v.CPU_CM2 / t.density * t.area + n_ai * v.AI_CM2 / t.density
            self.assertLessEqual(used, t.usable)

    def test_limits(self):
        g = v.classic(v.Tech())
        self.assertLessEqual(g[3], cl.SET_W)
        self.assertLessEqual(g[4], 95.0)
        self.assertLessEqual(g[2], 1.0)


if __name__ == "__main__":
    unittest.main()
