"""Scoped pilot tests over emitted packs; values in this module are synthetic."""
from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from import_power import MANIFEST, ROOT, read_pinned

EV2 = ROOT.parents[1]
for entry in [EV2, *(EV2.parent / "EV1" / f"B{stage}" for stage in range(1, 6))]:
    sys.path.insert(0, str(entry))

from catalog import import_packs
from checks import _check, _compare
from propagation import Interval

# Independent application examples, with explicit labels, per stable rule ID.
# Each row contains demand, limit, poisoned demand, and boundary demand.
# Boundary uses the original limit. Only the strict priority check fails equality.
ORACLES = {
    1: (("11.8", "12.2"), ("11.5", "12.5"), ("11.8", "12.51"), ("11.5", "12.5")),
    2: (("0.7", "1.1"), ("0", "1.25"), ("0.7", "1.3"), ("0", "1.25")),
    3: (("24", "25"), ("20", "26"), ("24", "27"), ("20", "26")),
    4: (("13.1", "13.6"), ("10", "14"), ("8.9", "13.6"), ("10", "14")),
    5: (("12.1", "12.2"), ("11", "13"), ("10.9", "12.2"), ("11", "13")),
    6: (("0.4", "0.9"), ("0", "1"), ("0.4", "1.001"), ("0", "1")),
    7: (("4.8", "4.8"), ("5", "5"), ("5.01", "5.01"), ("5", "5")),
    8: (("5.1", "5.1"), ("5", "5"), ("4.99", "4.99"), ("5", "5")),
    9: (("8.2", "10.8"), ("8", "11"), ("7.99", "10.8"), ("8", "11")),
    10: (("0.25", "1.75"), ("0", "2"), ("0.25", "2.05"), ("0", "2")),
    11: (("2.1", "2.6"), ("2", "3"), ("1.99", "2.6"), ("2", "3")),
    12: (("0.9", "1.08"), ("0.8", "1.2"), ("0.799", "1.08"), ("0.8", "1.2")),
    13: (("0", "59.9"), ("0", "60"), ("0", "60.001"), ("0", "60")),
    14: (("4.90", "5.10"), ("4.75", "5.25"), ("4.90", "5.251"), ("4.75", "5.25")),
    15: (("0.10", "0.20"), ("0.25", "0.25"), ("0.10", "0.251"), ("0.25", "0.25")),
}


def source_predicate(number, left, right):
    """Audited reductions, kept separate from the importer and EV1 arithmetic."""
    dmin, dmax = map(Fraction, left)
    rmin, rmax = map(Fraction, right)
    if number == 7:
        return dmax <= rmin
    if number == 8:
        return dmin > rmax
    if number == 15:
        return max(abs(dmin), abs(dmax)) / rmin <= 1
    # EDG Scala WITHIN on two finite non-empty RangeValues.
    return rmin <= dmin <= dmax <= rmax


class PowerPilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.component = ROOT / "packs/component.json"
        cls.vocabulary = ROOT / "packs/vocabulary.json"
        cls.rules = json.loads(cls.component.read_bytes())["rules"]

    def test_import_and_inventory(self):
        report = import_packs([self.component.read_bytes(), self.vocabulary.read_bytes()])
        counts = report["packs"]["EOM-P-200001@1"]["import"]
        self.assertEqual(counts, {"accepted": 15, "duplicate": 0, "quarantined": 0, "rejected": 14})
        self.assertEqual(len(self.rules), len(ORACLES))
        self.assertEqual({rule["review"]["state"] for rule in self.rules}, {"candidate"})
        signatures = {(tuple(rule["selector"]["classes"]), rule["bindings"]["demand"]["concept"],
                       rule["bindings"]["limit"]["concept"], rule["expression"]["op"]) for rule in self.rules}
        self.assertEqual(len(signatures), len(self.rules))

    def test_fitcalc_table_locators_and_predicate(self):
        traces = json.loads(self.component.read_bytes())["import"]["trace"]
        sources = {entry["source"]["native_id"]: entry["source"] for entry in traces}
        for name, line in (("V/Vmax", 118), ("P/Pmax", 120)):
            with self.subTest(ratio=name):
                source = sources[f"Rules.CheckAt.{name}"]
                self.assertEqual(source["locator"], f"line {line}")
                self.assertTrue(source["uri"].endswith(f"#L{line}"))
        rule = next(rule for rule in self.rules if rule["pin"] == "EOM-R-200015@1")
        self.assertEqual(rule["sources"][1]["locator"], "lines 225–230")
        self.assertTrue(rule["sources"][1]["uri"].endswith("#L225"))

    def test_exact_comparator_and_source_differential_for_every_rule(self):
        for rule in self.rules:
            number = int(rule["pin"].split("-")[-1].split("@")[0]) - 200000
            good, limit, poison, boundary = ORACLES[number]
            expr = rule["expression"]
            cases = (("gold", good, "PASS"), ("poison", poison, "FAIL"),
                     ("boundary", boundary, "FAIL" if number == 8 else "PASS"))
            for kind, demand, expected in cases:
                with self.subTest(rule=number, case=kind):
                    self.assertEqual(rule["cases"][kind], [f"power:{number:06}:{kind}"])
                    actual, _ = _compare(Interval(*demand), Interval(*limit), expr["op"],
                                         expr["equality"], expr["overlap"])
                    self.assertEqual(actual, expected)
                    self.assertEqual(source_predicate(number, demand, limit), expected == "PASS")

    def test_missing_inputs_and_reverse_applicability(self):
        # Check EV1's missing-binding/unknown-guard behavior; no EV2 runtime binder
        # is present in the frozen foundation commit. No evidence is fabricated.
        stub = SimpleNamespace(registry=SimpleNamespace(data={}))
        propagation = {"values": {}, "provenance": {}, "issues": {"values": {}}}
        for rule in self.rules:
            number = int(rule["pin"].split("-")[-1].split("@")[0]) - 200000
            self.assertEqual(rule["cases"]["missing"], [f"power:{number:06}:missing"])
            with self.subTest(rule=number):
                self.assertEqual(rule["missing"], "unknown")
                for demand, limits in ((None, ["limit"]), ("demand", [])):
                    value = _check(stub, propagation, {"scenario": "dc", "demand": demand, "limits": limits}, {})
                    self.assertEqual((value["status"], value["diagnostic"]), ("UNKNOWN", "MISSING_BINDING"))
                if 3 <= number <= 6:
                    for binding in rule["bindings"].values():
                        self.assertEqual(binding["conditions"]["reverse_link"],
                                         "one_declared_reverse_source_and_qualified_absorber")
                    guarded = {"scenario": "dc", "demand": "demand", "limits": ["limit"],
                               "guard": {"value": "reverse", "equals": 1}}
                    value = _check(stub, propagation, guarded, {})
                    self.assertEqual((value["status"], value["diagnostic"]), ("UNKNOWN", "APPLICABILITY_UNKNOWN"))

    def test_source_read_rejects_changed_or_extra_bytes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            relative = next(iter(MANIFEST["edg"]["files"]))
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            for size in (MANIFEST["edg"]["files"][relative]["size"], MANIFEST["edg"]["files"][relative]["size"] + 1):
                path.write_bytes(b"x" * size)
                with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                    read_pinned(root, "edg")

    def test_reimport_is_byte_identical_to_committed_artifacts(self):
        edg = Path(os.environ["EV2_POWER_EDG"])
        fit = Path(os.environ["EV2_POWER_FITCALC"])
        with TemporaryDirectory() as directory:
            target = Path(directory)
            command = [sys.executable, str(ROOT / "import_power.py"), "--edg", str(edg),
                       "--fitcalc", str(fit), "--out", str(target)]
            subprocess.run(command, check=True)
            first = {path.name: (target / path.name).read_bytes() for path in (self.component, self.vocabulary)}
            subprocess.run(command, check=True)
            for path in (self.component, self.vocabulary):
                self.assertEqual((target / path.name).read_bytes(), first[path.name])
                self.assertEqual(path.read_bytes(), first[path.name])
            self.assertEqual(import_packs(first.values()), import_packs(reversed(list(first.values()))))


if __name__ == "__main__":
    unittest.main()
