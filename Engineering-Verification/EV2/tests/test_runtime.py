"""Scoped runtime tests using the explicit synthetic schema examples."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

EV2 = Path(__file__).resolve().parents[1]
EV1 = EV2.parent / "EV1"
sys.path[:0] = [str(EV2), str(EV1 / "B1")]

from index import Catalog, rebuild, search, semantic_rule
from translation import convert, exact, translate


class DirectoryTest(TestCase):
    def setUp(self):
        self.paths = sorted((EV2 / "examples").glob("*.json"))
        self.blobs = [path.read_bytes() for path in self.paths]
        self.catalog = Catalog(self.blobs, allow_synthetic=True)

    def test_identical_sqlite_rebuild_and_cli_discovery(self):
        with TemporaryDirectory() as directory:
            first = Path(directory) / "first.sqlite"
            second = Path(directory) / "second.sqlite"
            rebuild(first, self.catalog)
            rebuild(second, Catalog(reversed(self.blobs), allow_synthetic=True))
            self.assertEqual(first.read_bytes(), second.read_bytes())
            command = [sys.executable, "-B", str(EV2 / "ev2.py"), "search", str(first)]
            data = subprocess.check_output([*command, "--alias", "TENSION D’ALIMENTATION", "--language", "fr"])
            self.assertEqual([item["pin"] for item in json.loads(data)], ["EX-Q-000001@1"])
            self.assertEqual([item["pin"] for item in search(first, facet=("roles", "supply_input"))],
                             ["EX-R-000001@1"])
            self.assertEqual(search(first, alias="Tension d’alimentation", language="en"), [])
            self.assertEqual(search(first, text='unmatched" OR "voltage'), [])
            self.assertTrue(search(first, text="voltage", kind="concepts"))

    def test_exact_numeric_conversion_including_affine_offset(self):
        self.assertEqual(tuple(map(str, convert("1/3", "2/3", "mV", "V", "absolute"))), ("1/3000", "1/1500"))
        self.assertEqual(tuple(map(str, convert("-20", "0", "degC", "K", "absolute"))), ("5063/20", "5463/20"))
        self.assertEqual(tuple(map(str, convert("-20", "0", "degC", "K", "delta"))), ("-20", "0"))
        for raw in ("1e6", "1/0", "1_000", "0.5\n"):
            with self.subTest(value=raw), self.assertRaises(ValueError):
                exact(raw)
        with self.assertRaises(ValueError):
            convert("0", "1", "degC", "K", "signed")

    def test_dedup_normalizes_slot_names_and_exact_thresholds_only(self):
        rule = self.catalog.records["rules"]["EX-R-000001@1"]
        duplicate = deepcopy(rule)
        duplicate["bindings"]["renamed"] = duplicate["bindings"].pop("measured")
        duplicate["expression"]["demand"] = "renamed"
        duplicate["expression"]["limit"]["lo"] = "4.80"
        self.assertEqual(semantic_rule(rule), semantic_rule(duplicate))
        duplicate["expression"]["limit"]["lo"] = "4.8000000000000000001"
        self.assertNotEqual(semantic_rule(rule), semantic_rule(duplicate))
        duplicate["expression"]["limit"]["lo"] = "24/5"
        duplicate["selector"]["variants"] = ["OTHER-VARIANT@1"]
        self.assertNotEqual(semantic_rule(rule), semantic_rule(duplicate))

    def test_similar_alias_has_no_source_authority(self):
        term = self.catalog.records["terms"]["EX-T-000001@1"]
        observed = dict(scope="port", subject="vin", scenario="normal", token=term["token"].upper(),
                        language=term["language"], source=term["sources"][0], context=term["context"],
                        lo="4000", hi="5000", unit="mV", uncertainty="enclosed", cells=[0, 1])
        result = translate(self.catalog, observed, artifacts={})
        self.assertEqual(result["candidates"], ["EX-Q-000001@1"])
        self.assertEqual(result["state"], "unknown")
        self.assertEqual(result["reason"], "unreviewed_source_token")
