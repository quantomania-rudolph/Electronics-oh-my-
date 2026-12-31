"""Replay frozen manufacturer contexts using test-only semantic receipts."""
import json
from pathlib import Path
import sys
from unittest import TestCase, main

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Engineering-Verification/EV2/tests"))
from source_replay import citation_bytes, observation, observation_pin, translate


def case(row, part, variant, token, rating, basis, lo, hi, cells, conditions=None):
    locator = f"Independent PDF row {row}, {token}"
    unit = "%" if rating == "typical" else "V"
    catalog, original, _ = observation(
        row, part, variant, locator, token, rating, basis, unit, (lo, hi), cells,
        conditions=conditions,
    )
    term = catalog.records["terms"]["TEST-TERM@1"]
    artifacts = {original["source"]["sha256"]: citation_bytes(row)}
    trust = {observation_pin(term, original)}
    return catalog, original, artifacts, trust


class ManufacturerContextAudit(TestCase):
    def test_frozen_manufacturer_contexts(self):
        ddr = case(6, "DDR-30", "DDR-30G-5", "VOLTAGE RANGE", "recommended",
                   "continuous", "9", "36", [0, 1])
        typical = case(7, "DDR-30", "DDR-30G-5", "EFFICIENCY (Typ.)", "typical",
                       "not_applicable", "85", "85", [0])
        stress = case(3, "STSPIN820", "STSPIN820", "VS", "absolute_maximum",
                      "not_applicable", "-0.3", "48", [0, 1])
        stspin = case(2, "STSPIN820", "STSPIN820", "VS", "recommended",
                      "continuous", "7", "45", [0, 1])
        transient = case(5, "MC33926", "MC33926", "VPWR(T)", "guaranteed",
                         "transient", "40", "40", [1], {"duration": "less_than_500_ms"})
        motor = case(4, "MC33926", "MC33926", "VPWR(SS)", "recommended",
                     "continuous", "5", "28", [0, 1])
        clamp = case(9, "TPS2660", "TPS26602", "V(OVC)", "guaranteed",
                     "not_applicable", "36", "40", [1, 3], {"vin": "above_42_V"})
        bus = case(10, "TCAN1051", "TCAN1051HGV", "VCC", "recommended",
                   "continuous", "4.5", "5.5", [1, 2])
        io = case(11, "TCAN1051", "TCAN1051HGV", "VIO", "recommended",
                  "continuous", "2.8", "5.5", [0, 1])
        trials = (
            ("ddr-variant", ddr, {"lo": "18", "hi": "75", "cells": [2, 3]}, {}, "-"),
            ("ddr-typical", typical, {}, {"rating": "guaranteed"}, "-"),
            ("stspin-stress", stress, {}, {"rating": "recommended"}, "-"),
            ("mc-transient", transient, {}, {"time_basis": "continuous"}, "-"),
            ("ddr-g-gold", ddr, {}, {}, "+"),
            ("stspin-gold", stspin, {}, {}, "+"),
            ("mc-gold", motor, {}, {}, "+"),
            ("tps-clamp", clamp, {}, {}, "+"),
            ("tps-wrong-variant", clamp, {}, {"variant": "AUDIT-WRONG@1"}, "-"),
            ("tps-context-missing", clamp, {}, {"conditions": None}, "?"),
            ("tcan-bus", bus, {}, {}, "+"),
            ("tcan-io", io, {}, {}, "+"),
            ("tcan-wrong-port", io, {"token": "VCC"}, {}, "-"),
        )
        rows = []
        for label, (catalog, original, artifacts, trust), changes, context, expected in trials:
            with self.subTest(label=label):
                candidate = original | changes | {"context": original["context"] | context}
                if context.get("conditions", False) is None:
                    del candidate["context"]["conditions"]
                result = translate(catalog, candidate, artifacts=artifacts, trusted_observations=trust)
                actual = "+" if result["state"] == "mapped" else "?"
                rows.append(dict(label=label, expected=expected, actual=actual, reason=result["reason"]))
                if expected == "+":
                    self.assertEqual(actual, "+")
                    self.assertEqual(result["concept"], "TEST-LIMIT@1")
                    self.assertEqual(result["context"], original["context"])
                    self.assertEqual(result["subject"], original["subject"])
                else:
                    self.assertEqual(actual, "?")
        print(json.dumps(rows, sort_keys=True))


if __name__ == "__main__":
    main()
