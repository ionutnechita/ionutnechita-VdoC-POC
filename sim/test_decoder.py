"""python3 -m unittest sim.test_decoder"""
import itertools
import random
import unittest

from . import decoder as D


def wrong(g, err):
    fix, *_ = D.decode(g, D.syndrome(g, err))
    return (sum(g.top[e] for e in err) + sum(g.top[e] for e in fix)) % 2


class TestDecoder(unittest.TestCase):
    def test_graph(self):
        for d in (3, 5, 7):
            g = D.Graph(d, 2)
            self.assertEqual(g.checks, (d * d - 1) // 2)
            self.assertEqual(len(g.ends), 2 * d * d + g.checks)
            self.assertEqual(sum(g.top), 2 * d)
            # o coloana intreaga este o eroare logica: fara sindrom, paritate impara
            col = [r * d + d // 2 for r in range(d)]
            self.assertEqual(D.syndrome(g, col), set())
            self.assertEqual(sum(g.top[e] for e in col) % 2, 1)

    def test_correction_matches_syndrome(self):
        rng = random.Random(1)
        for d, p in ((3, .1), (5, .05), (9, .02), (9, .1)):
            g = D.Graph(d, d)
            for _ in range(200):
                hot = D.syndrome(g, D.sample(g, p, rng))
                self.assertEqual(D.syndrome(g, D.decode(g, hot)[0]), hot)

    def test_corrects_up_to_half_distance(self):
        """Garantia din articol: orice (d-1)/2 erori sunt corectate."""
        g = D.Graph(3, 3)
        self.assertFalse(any(wrong(g, [e]) for e in range(len(g.ends))))
        g = D.Graph(5, 2)
        self.assertFalse(any(wrong(g, list(c)) for c in
                             itertools.combinations(range(len(g.ends)), 2)))
        g, rng = D.Graph(7, 7), random.Random(2)
        self.assertFalse(any(wrong(g, rng.sample(range(len(g.ends)), 3))
                             for _ in range(5000)))

    def test_sample_rate(self):
        g, rng = D.Graph(5, 5), random.Random(3)
        n = sum(len(D.sample(g, 0.02, rng)) for _ in range(4000))
        self.assertAlmostEqual(n / 4000 / len(g.ends), 0.02, delta=0.001)


if __name__ == "__main__":
    unittest.main()
