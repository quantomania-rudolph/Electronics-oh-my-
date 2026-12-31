"""Execute the frozen source-native numeric vectors against candidate rules."""
from collections import Counter
from pathlib import Path
import sys
from unittest import TestCase, main

from numeric_oracle import CASES, STRICT_LOWER, UPPER, WITHIN

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Engineering-Verification/EV2/tests"))
from source_replay import Catalog, EV2
from runtime import compare_bound_intervals


class SourceNumericAudit(TestCase):
    def test_frozen_source_native_projections(self):
        catalog = Catalog(path.read_bytes() for path in (EV2 / "pilot").glob("*/packs/*.json"))
        rules = catalog.records["rules"]
        counts = Counter()
        self.assertCountEqual(rules.keys(), (*WITHIN, *UPPER, *STRICT_LOWER))
        for family, pins in (("within", WITHIN), ("upper", UPPER), ("strict_lower", STRICT_LOWER)):
            for pin in pins:
                for label, (demand, limit, expected) in zip(
                    ("gold", "poison", "boundary", "missing"), CASES[family], strict=True
                ):
                    with self.subTest(pin=pin, label=label):
                        actual, reason = compare_bound_intervals(rules[pin], demand, limit)
                        counts[expected, actual] += 1
                        self.assertEqual(actual, expected, reason)
        print(dict(sorted(counts.items())))


if __name__ == "__main__":
    main()
