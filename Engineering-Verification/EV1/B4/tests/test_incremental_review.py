"""Independent B4.2 signed-quotient oracle; arithmetic only, not hardware validation."""

from fractions import Fraction
from random import Random
import unittest

from b4_fixtures import graph, reverse
from propagation import Interval, PropagationCache, propagate, standard_adapter


class IndependentIncrementalReview(unittest.TestCase):
    def test_signed_quotient_corner_oracle_and_full_report_parity(self):
        rng = Random(8492)
        cache = PropagationCache(max_entries=16)
        valid = blocked = 0
        for case in range(150):
            p = tuple(sorted(rng.randint(-20, 20) for _ in range(2)))
            v = tuple(sorted(rng.randint(-20, 20) for _ in range(2)))
            with self.subTest(case=case, p=p, v=v):
                g = graph(reverse(p=p, v=v, signed=True))
                adapters = {"demand_reverse": standard_adapter(
                    g.registry, "demand_reverse", "reverse_pv")}
                cold = propagate(g, "normal", adapters)
                warm = propagate(g, "normal", adapters, cache=cache)
                repeat = propagate(g, "normal", adapters, cache=cache)
                self.assertEqual(cold, warm)
                self.assertEqual(cold, repeat)
                if v[0] <= 0 <= v[1]:
                    blocked += 1
                    self.assertNotIn("i", warm["values"])
                    self.assertEqual(warm["relations"]["r"], "domain_error")
                else:
                    valid += 1
                    # Independent exact corner oracle: no solver helper imported.
                    corners = tuple(Fraction(a, b) for a in p for b in v)
                    self.assertEqual(warm["values"]["i"],
                                     Interval(min(corners), max(corners)))
        self.assertGreater(valid, 0)
        self.assertGreater(blocked, 0)
        self.assertGreater(cache.stats()["hits"], 0)
        self.assertLessEqual(cache.stats()["entries"], 16)
        self.assertGreater(cache.stats()["evictions"], 0)


if __name__ == "__main__":
    unittest.main()
