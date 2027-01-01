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
