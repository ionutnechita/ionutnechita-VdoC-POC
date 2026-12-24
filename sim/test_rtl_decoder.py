"""python3 -m unittest sim.test_rtl_decoder    (cere Verilator si un compilator C++)"""
import tempfile
import unittest

from . import decoder as D
from . import rtl_compact as C
from . import rtl_decoder as X
from . import rtl_memory as M


class TestRtlDecoder(unittest.TestCase):
    def test_growth_trace(self):
        g, full = D.Graph(3, 3), []
        D.decode(g, D.syndrome(g, [4]), full)      # qubitul din mijloc
        self.assertIn(4, full)

    @unittest.skipUnless(X.have("verilator", "g++", "make"), "fara Verilator")
    def test_circuit(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe, g = X.build(tmp, 3, 3), D.Graph(3, 3)
            hots = [{v for v in range(12) if s >> v & 1} for s in range(4096)]
            for h, (n, fix, full) in zip(hots, X.drive(exe, g, hots)):
                ref = []
                D.decode(g, h, ref)
                self.assertEqual(D.syndrome(g, fix), h)
                self.assertEqual(full, set(ref))
                self.assertLess(n, 200)
            left, grown, hw, *_ = X.compare((exe, 3, 3, [[e] for e in range(len(g.ends))]))
            self.assertEqual((left, grown, hw), (0, 0, 0))

    @unittest.skipUnless(X.have("verilator", "g++", "make"), "fara Verilator")
    def test_compact(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = C.build(tmp, 5, 10)
            left, grown, *_ = X.compare((exe, 5, 10, ("random", .02, 1000, 1)))
            self.assertEqual((left, grown), (0, 0))
            singles = [[e] for e in range(len(D.Graph(5, 10).ends))]
            self.assertEqual(X.compare((exe, 5, 10, singles))[:3], (0, 0, 0))

    @unittest.skipUnless(X.have("verilator", "g++", "make"), "fara Verilator")
    def test_small_memory(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            exe = M.build(a, 5)
            self.assertEqual(X.compare((exe, 5, 10, ("random", .02, 1000, 2)))[:2], (0, 0))
            tiny = M.count((M.build(b, 5, dict(LQ=4, LE=3, LS=4)), 5, .02, 300, 1))
            self.assertTrue(any(c < 0 for c in tiny))  # listele scurte se umplu, fara corectii gresite
            self.assertTrue(any(c > 0 for c in tiny))
        self.assertLess(M.bits(25), 500_000)


if __name__ == "__main__":
    unittest.main()
