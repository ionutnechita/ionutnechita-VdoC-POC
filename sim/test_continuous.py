import unittest

from . import continuous as co
from . import lifetime, v2, vdoc5
from .run_v6 import MAX, P4Q


class Continuous(unittest.TestCase):
    def test_profile_has_no_time_limit(self):
        self.assertEqual((co.CONT.nominal_w, co.CONT.boost_w, co.CONT.cap_w), (740.0,) * 3)

    def test_steady_state_matches_vdoc4(self):
        self.assertAlmostEqual(co.max_state((8, 30.0, 740.0))[0],
                               v2.sustained(MAX, co.CONT, P4Q)[0], delta=0.01)

    def test_disc_matches_memory_chapter(self):
        perf, _, w, _ = co.disc_state((vdoc5.tiles(co.T), 30.0, 740.0))
        self.assertAlmostEqual(perf, 3.24, delta=0.02)
        self.assertLessEqual(w, 740.0)

    def test_heavier_wear_ages_faster(self):
        cool, hot = ({k: (float(k), (t, .75, .8, 1.0)) for k in range(1, 5)} for t in (50.0, 80.0))
        a, b = (co.age(("x", 15.0, s, 100))[10][0] for s in (cool, hot))
        self.assertGreater(a, b)

    def test_lifetime_default_path_unchanged(self):
        r = lifetime.run("E", 50, 10, 15.0)
        self.assertEqual(r[0][:2], (100.0, 100.0))


if __name__ == "__main__":
    unittest.main()
