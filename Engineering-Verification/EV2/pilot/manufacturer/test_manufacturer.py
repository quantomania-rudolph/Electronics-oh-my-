"""Builder regression probes. The independent frozen evidence is unchanged."""
import os
from pathlib import Path
import sys
from unittest import TestCase, main

from import_sources import EV2, ROOT, compile_packs

from index import Catalog
for stage in ("B1", "B2", "B3", "B4", "B5"):
    sys.path.insert(0, str(EV2.parent / "EV1" / stage))
from runtime import compare_bound_intervals

# Software-only exact values. No installed thresholds or load measurements.
ORACLES = {
    400001: ("24", "46", "45"),
    400002: ("12", "29", "28"),
    400003: ("5", "5.6", "5.5"),
    400004: ("3.3", "2.7", "2.8"),
    400005: ("1", "1.06", "1.05"),
    400006: ("24", "31", "30"),
    400007: ("4.1", "4.4", "4.2"),
    400008: ("2.9", "2.4", "2.5"),
    400009: ("4.1", "4.3", "4.2"),
    400010: ("296.15", "334.15", "333.15"),
    400011: ("5", "9.1", "9"),
    400012: ("12", "6.5", "7"),
    400013: ("2592000", "31536001", "31536000"),
    400014: ("14.2", "14.5", "14.4"),
    400015: ("298.15", "324", "323.15"),
    400016: ("2.64", "3.31", "3.3"),
}


class ManufacturerProjections(TestCase):
    def test_reimport_from_exact_source_bytes(self):
        originals = Path(os.environ["EV1_TEST_DRIVE_PDF_DIR"])
        manufacturer = Path(os.environ["EV2_MANUFACTURER_PDF_DIR"])
        artifacts = compile_packs(originals, manufacturer)
        self.assertEqual(artifacts, compile_packs(originals, manufacturer))
        self.assertEqual(artifacts, {path.name: path.read_bytes() for path in (ROOT / "packs").glob("*.json")})

    def test_conditional_numeric_projection_and_missing(self):
        catalog = Catalog(path.read_bytes() for path in sorted((ROOT / "packs").glob("*.json")))
        self.assertEqual(len(catalog.records["rules"]), len(ORACLES))
        for number, points in ORACLES.items():
            rule = catalog.records["rules"][f"EOM-R-{number}@1"]
            self.assertEqual(rule["review"]["state"], "candidate")
            expr = rule["expression"]["limit"]
            bounds = (expr["lo"], expr["hi"]) if "lo" in expr else (
                ("4.0", "4.2") if number == 400007 else ("2.5", "3.0"))
            for value, expected in zip((*points, None), ("PASS", "FAIL", "PASS", "UNKNOWN"), strict=True):
                with self.subTest(number=number, value=value):
                    self.assertEqual(compare_bound_intervals(rule, (value, value) if value else None, bounds)[0], expected)


if __name__ == "__main__":
    main()
