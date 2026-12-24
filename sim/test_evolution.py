import csv
import unittest

from . import evolution as V
from .run import OUT
from .run_v6 import DC, NEW, OLD, SET_W, at, job
from . import v2


class Evolution(unittest.TestCase):
    def test_same_model(self):
        """Regimul stabil comun coincide cu v2.sustained cand lucreaza doar AI."""
        for name, s, p, q in V.VERSIONS[2:]:
            old = max(x for x in (v2._sustained(s, at(SET_W), p, q, k, 0.0) for k in range(1, 9)) if x)
            self.assertAlmostEqual(V.most(*V.chip(name))[0], old[0], delta=.02)

    def test_versions(self):
        with open(OUT / "v19_evolutie.csv") as f:
            rows = {r["versiune"]: r for r in csv.DictReader(f)}
        watts = [float(rows[n]["w_la_4"]) for n in ("E", "VdoC-1", "VdoC-2", "VdoC-3", "VdoC-4", "VdoC-5")]
        self.assertEqual(watts, sorted(watts, reverse=True))
        self.assertAlmostEqual(V.watts_for(*V.chip("VdoC-4"), 4.0), watts[4], places=6)

    def test_trace_load(self):
        """Urmele sunt la 40% din capacitatea lui E: fara restante mari."""
        r = job(("conv", NEW[0], 0.4, V.E, OLD, V.Q))
        self.assertLess(r["peak_w"], 800)
        self.assertLess(r["left"], .5)


if __name__ == "__main__":
    unittest.main()
