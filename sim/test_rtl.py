"""python3 -m unittest sim.test_rtl    (partile cu circuitul cer Icarus Verilog)"""
import tempfile
import unittest

from . import rtl


class TestRtl(unittest.TestCase):
    def test_windows(self):
        top, bad = rtl.windows([700.0] * 10 + [900.0] * 10)
        self.assertAlmostEqual(top, 900.0)
        self.assertEqual(bad, 5)               # mediile 820, 840, ..., 900

    @unittest.skipUnless(rtl.have("iverilog", "vvp"), "fara Icarus Verilog")
    def test_circuit(self):
        with tempfile.TemporaryDirectory() as d:
            exe = rtl.build(d)
            _, top, bad, _, cyc, _, mean = rtl.case(exe, (0,), gain=1.1, noise=5.0)
            self.assertEqual(bad, 0)
            self.assertLess(top, 800)
            self.assertLessEqual(cyc, 50)
            got = rtl.scene(exe)
            self.assertTrue(all(g[1] + g[2] <= g[0] for g in got))
            self.assertTrue(all(b[0] - a[0] <= 20 for a, b in zip(got, got[1:])))
            self.assertLessEqual(got[-1][0], 300)
            self.assertGreater(got[399][2], 700)   # CPU a primit bugetul AI


if __name__ == "__main__":
    unittest.main()
