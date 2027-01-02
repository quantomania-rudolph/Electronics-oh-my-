"""Independent expected-census shape and lock controls."""
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest import TestCase

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from census import prepare, reconcile


class ExpectedCensusTest(TestCase):
    def setUp(self):
        self.catalog = SimpleNamespace(summary={"packs": {"pack@1": {"sha256": "a" * 64}}})
        self.subjects = {("component", "buck"), ("design", "test")}
        self.row = {"family": "battery.bms", "scope": "design", "subject": "test", "scenario": "normal", "critical": True}
        self.other = self.row | {"family": "voltage", "scope": "component", "subject": "buck", "critical": False}

    def prepare(self, rows, receipt=None, *, lock="lock", catalog=None):
        return prepare(catalog or self.catalog, lock, "normal", self.subjects, {"version": "ev2.census@1", "rows": rows}, receipt)

    def test_scope_and_independent_receipt(self):
        pin, authorized, _ = self.prepare([self.row, self.other])
        self.assertFalse(authorized)
        self.assertTrue(self.prepare([self.other, self.row], pin)[1])
        changed = SimpleNamespace(summary={"packs": {"pack@1": {"sha256": "b" * 64}}})
        for args in ({"lock": "another"}, {"catalog": changed}):
            with self.assertRaisesRegex(ValueError, "stale"):
                self.prepare([self.row, self.other], pin, **args)
        for invalid in ([self.row, self.row], [self.row | {"scenario": "other"}],
                        [self.row | {"subject": "absent"}], [self.row | {"scope": "port"}]):
            with self.assertRaises(ValueError):
                self.prepare(invalid)

    def test_reviewed_exclusion_requires_exact_reason(self):
        original = self.row | {"exclusion_reason": "Independently reviewed alternate architecture"}
        authored = self.row | {"state": "excluded", "reason": "Different reason", "pins": []}
        diagnostics, critical = reconcile([original], [authored], True)
        self.assertEqual(len(diagnostics["exclusion_unreviewed"]), 1)
        self.assertEqual(critical, [original])
        self.assertEqual(reconcile([original], [authored | {"reason": original["exclusion_reason"]}], True)[1], [])

    def test_semantic_census_reorder_and_stale_binding(self):
        first = {"pin": "rule-a@1", "bindings": {"demand": "input-a"}}
        second = {"pin": "rule-b@1", "bindings": {"demand": "input-b"}}
        alternate = {"pin": "rule-c@1", "bindings": {"demand": "input-c"}}
        record = {"selector": {"scope": "design"}, "bindings": {"demand": {}}}
        self.catalog.records = {"rules": {item["pin"]: record for item in (first, second, alternate)},
                                "dependencies": {}}
        def auth(clauses, receipt=None):
            document = {"version": "ev2.census@2", "rows": [self.row | {"any_of": clauses}]}
            return prepare(self.catalog, "lock", "normal", self.subjects, document, receipt)

        original = [[first, second], [alternate]]
        pin, _, _ = auth(original)
        self.assertTrue(auth([[alternate], [second, first]], pin)[1])
        with self.assertRaisesRegex(ValueError, "stale"):
            auth([[first | {"bindings": {"demand": "different"}}, second], [alternate]], pin)
        for bad in ([[first, first]], [[first], [first]], [[]],
                    [[first | {"bindings": {"demand": None}}]]):
            with self.assertRaises(ValueError):
                auth(bad)
