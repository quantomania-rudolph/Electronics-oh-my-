"""Regression tests for independent midpoint findings and parser contract."""
from decimal import localcontext
import unittest
import yaml
from fixtures import empty, q, source_registry, approve
from registry import RegistrySnapshot, quantity_evidence_status, validate_registry


class TestCheckpointRegressions(unittest.TestCase):
    def test_yaml_roundtrip(self):
        data = source_registry()
        text = yaml.safe_dump(data)
        self.assertEqual(RegistrySnapshot.from_yaml(text).digest,
                         RegistrySnapshot.from_data(data).digest)

    def test_yaml_duplicate(self):
        with self.assertRaises(ValueError):
            RegistrySnapshot.from_yaml(yaml.safe_dump(empty())+"schema_version: 1\n")

    def test_inverted_bounds_diagnostic(self):
        data = empty()
        data["quantities"]["x"] = q("V", "2", "2")
        data["quantities"]["x"]["upper"] = "1"
        with self.assertRaisesRegex(ValueError, "lower bound exceeds upper bound"):
            validate_registry(data)

    def test_yaml_unsafe_tag(self):
        with self.assertRaises(ValueError):
            RegistrySnapshot.from_yaml("!!python/object/apply:os.system ['echo forbidden']")

    def test_yaml_anchor_alias(self):
        with self.assertRaises(ValueError):
            RegistrySnapshot.from_yaml("a: &a [1]\nb: *a")

    def test_yaml_merge(self):
        with self.assertRaises(ValueError):
            RegistrySnapshot.from_yaml("a: {<<: {b: 1}}")

    def test_yaml_non_string_key(self):
        with self.assertRaises(ValueError):
            RegistrySnapshot.from_yaml("1: foo")

    def test_yaml_multiple_documents(self):
        with self.assertRaises(ValueError):
            RegistrySnapshot.from_yaml("a: 1\n---\na: 2")

    def test_decimal_context_independence(self):
        data = empty()
        data["quantities"]["temperature"] = q("K", "298.15", "298.15",
            original={"unit":"degC","lower":"25","upper":"25"})
        expected = RegistrySnapshot.from_data(data).digest
        with localcontext() as ctx:
            ctx.Emax = 1
            ctx.prec = 2
            self.assertEqual(RegistrySnapshot.from_data(data).digest, expected)

    def test_snapshot_reinitialization_rejected(self):
        snapshot = RegistrySnapshot.from_data(empty())
        old = snapshot.digest
        data = empty()
        data["quantities"]["x"] = q()
        with self.assertRaises(TypeError):
            snapshot.__init__(data)
        self.assertEqual(snapshot.digest, old)

    def test_unknown_condition_does_not_imply_supplier_rating(self):
        from fixtures import add_request
        data = add_request(source_registry())
        data["scenarios"]["normal"]["condition_ids"]=["q.unknown"]
        for fid in data["facts"]:
            approve(data, fid)
        for component in data["components"].values():
            for lock in component["locks"].values():
                for fid in lock["facts"]:
                    lock["facts"][fid] = data["facts"][fid]["admission"]["assertion_digest"]
        snapshot = RegistrySnapshot.from_data(data)
        self.assertEqual(quantity_evidence_status(snapshot, "q.motor.vm"), "unresolved_context")

    def test_model_condition_wrong_scenario(self):
        data = empty()
        data["scenarios"]["run"] = {"label":"Run","mode":"run","condition_ids":[],
                                      "component_ids":[]}
        data["scenarios"]["off"] = {"label":"Off","mode":"off","condition_ids":["q"],
                                      "component_ids":[]}
        data["documents"]["model"] = {"evidence_type":"software_output",
            "identity":"model","revision":"1","sha256":"a"*64,"origin":"fixture",
            "language":"en","limitations":"test only","model_context":
               {"software":"fixture","version":"1","input_sha256":"b"*64,"scenario_id":"run"}}
        data["quantities"]["q"] = q(source={"type":"model","id":"model","rationale":"illustrative"})
        with self.assertRaises(ValueError):
            validate_registry(data)
