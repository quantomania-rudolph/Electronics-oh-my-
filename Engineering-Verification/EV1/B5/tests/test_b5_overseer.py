"""Overseer exhaustive small-domain predicate oracle; not a hardware study."""
from fractions import Fraction
from itertools import combinations_with_replacement, product
import unittest

from checks import _compare
from propagation import Interval


class OverseerPredicateOracle(unittest.TestCase):
    def test_small_domain_exact_predicate_grid(self):
        # Independent point-membership truth table. Endpoints are integers;
        # half-integer interior points witness nonempty open intersections.
        # All predicates are linear in each argument, so extrema occur at
        # endpoints and this grid witnesses both truth and falsehood in each
        # modeled closed interval. It does not validate real electrical models.
        intervals = tuple(combinations_with_replacement(range(-2, 3), 2))
        counts = dict(PASS=0, FAIL=0, UNKNOWN=0)

        def grid(lo, hi):
            return [Fraction(i, 2) for i in range(2 * lo, 2 * hi + 1)]

        for demand, rating, mode, strict, conservative in product(
                intervals, intervals, ('within', 'at_most', 'at_least'), (False, True), (False, True)):
            acceptable = []
            for x in grid(*demand):
                if mode == 'within':
                    acceptable.append(rating[0] < x < rating[1] if strict else rating[0] <= x <= rating[1])
                else:
                    for y in grid(*rating):
                        if mode == 'at_most':
                            acceptable.append(x < y if strict else x <= y)
                        else:
                            acceptable.append(x > y if strict else x >= y)
            expected = ('PASS' if all(acceptable) else 'FAIL' if not any(acceptable) or conservative else 'UNKNOWN')
            observed, diag = _compare(Interval(*demand), Interval(*rating), mode,
                                      'strict' if strict else 'inclusive',
                                      'conservative_fail' if conservative else 'unknown')
            self.assertEqual(observed, expected, (demand, rating, mode, strict, conservative, diag))
            counts[expected] += 1
        self.assertEqual(sum(counts.values()), 2700)
        self.assertGreater(counts['PASS'], 0)
        self.assertGreater(counts['FAIL'], 0)
        self.assertGreater(counts['UNKNOWN'], 0)
