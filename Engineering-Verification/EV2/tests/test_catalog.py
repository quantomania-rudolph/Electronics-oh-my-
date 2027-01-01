import json
from pathlib import Path
import subprocess
import sys
import unittest

from jsonschema import Draft202012Validator

EV2 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EV2))

from catalog import SCHEMA, import_packs, load_pack


class CatalogContractTest(unittest.TestCase):
    def setUp(self):
        self.paths = sorted((EV2 / "examples").glob("*.json"))
        self.blobs = {path.stem: path.read_bytes() for path in self.paths}

    def replace_pack(self, library, mutate):
        pack = json.loads(self.blobs[library])
        mutate(pack)
        return [json.dumps(pack).encode() if name == library else blob
                for name, blob in self.blobs.items()]

    def test_schema_and_user_cli(self):
        Draft202012Validator.check_schema(SCHEMA)
        for command in ("validate", "import"):
            with self.subTest(command=command):
                args = [sys.executable, str(EV2 / "catalog.py"), command]
                result = subprocess.run([*args, *map(str, self.paths)], capture_output=True)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(b"synthetic pack needs opt-in", result.stderr)
                result = subprocess.check_output([*args, "--allow-synthetic", *map(str, self.paths)])
                report = json.loads(result)
                self.assertEqual(len(report["packs"]), 4)
                if command == "import":
                    self.assertEqual(report["packs"]["EX-P-component@1"]["import"]["rejected"], 1)

    def test_rebuild_is_independent_of_pack_and_record_order(self):
        first = import_packs(self.blobs.values(), allow_synthetic=True)
        second = import_packs(reversed(self.blobs.values()), allow_synthetic=True)
        self.assertEqual(first, second)
        permuted = self.replace_pack("vocabulary", lambda pack: pack["concepts"].reverse())
        third = import_packs(permuted, allow_synthetic=True)
        self.assertEqual(first["semantic_sha256"], third["semantic_sha256"])
        self.assertNotEqual(first["packs"]["EX-P-vocabulary@1"]["sha256"],
                            third["packs"]["EX-P-vocabulary@1"]["sha256"])

    def test_rejects_duplicate_keys_and_non_exact_json_numbers(self):
        for payload, error in [(b'{"library":"variant","library":"variant"}', "duplicate JSON key"),
                               (b'{"value":1.5}', "exact strings"), (b'{"value":NaN}', "exact strings")]:
            with self.subTest(payload=payload), self.assertRaisesRegex(ValueError, error):
                load_pack(payload)

    def test_semantic_mismatches_cannot_be_declared_mapped(self):
        # Independent expectations from PR #7: the same literal can belong to a
        # different model column, rating category, or time basis.
        examples = (
            ("wrong variant", "variant", "EX-V-000002@1"),
            ("stress as operating", "rating", "absolute_maximum"),
            ("typical as guaranteed", "rating", "typical"),
            ("transient as continuous", "time_basis", "transient"),
        )
        for label, key, value in examples:
            with self.subTest(label=label):
                packs = self.replace_pack("vocabulary", lambda pack: pack["terms"][0]["context"].update({key: value}))
                if key == "variant":
                    variant_pack = json.loads(self.blobs["variant"])
                    variant = variant_pack["variants"][0].copy()
                    variant.update(pin=value, variant="B", sources=[variant["sources"][0] | {"native_id": "variant-b"}])
                    variant_pack["variants"].append(variant)
                    variant_pack["import"]["trace"].append(
                        {"source": variant["sources"][0], "target": value, "decision": "accepted", "reason": "fixture"}
                    )
                    packs[self.paths.index(EV2 / "examples" / "variant.json")] = json.dumps(variant_pack).encode()
                if label == "typical as guaranteed":
                    vocabulary_index = self.paths.index(EV2 / "examples" / "vocabulary.json")
                    vocabulary = json.loads(packs[vocabulary_index])
                    vocabulary["concepts"][0]["context"]["rating"] = "guaranteed"
                    packs[vocabulary_index] = json.dumps(vocabulary).encode()
                with self.assertRaisesRegex(ValueError, "mapped concept context differs"):
                    import_packs(packs, allow_synthetic=True)

    def test_rejects_missing_reference_trace_and_reversed_bounds(self):
        with self.assertRaisesRegex(ValueError, "unresolved variants"):
            import_packs([self.blobs["vocabulary"]], allow_synthetic=True)
        missing_trace = self.replace_pack("component", lambda pack: pack["import"]["trace"].clear())
        with self.assertRaisesRegex(ValueError, "missing import trace"):
            import_packs(missing_trace, allow_synthetic=True)
        reversed_bounds = self.replace_pack(
            "component", lambda pack: pack["rules"][0]["expression"]["limit"].update(lo="27/5")
        )
        with self.assertRaisesRegex(ValueError, "reversed exact bounds"):
            import_packs(reversed_bounds, allow_synthetic=True)

    def test_unknown_and_ambiguous_terms_survive_import(self):
        def change(pack):
            term = pack["terms"][0]
            term.update(state="ambiguous", candidates=["EX-Q-000001@1", "EX-Q-000002@1"])
            del term["reviewer"]

        self.assertEqual(import_packs(self.replace_pack("vocabulary", change), allow_synthetic=True)
                         ["packs"]["EX-P-vocabulary@1"]["count"], 3)

        def unknown(pack):
            term = pack["terms"][0]
            term.update(state="unknown", candidates=[])
            del term["context"]

        self.assertEqual(import_packs(self.replace_pack("vocabulary", unknown), allow_synthetic=True)
                         ["packs"]["EX-P-vocabulary@1"]["count"], 3)


if __name__ == "__main__":
    unittest.main()
