"""Scoped integration collision and public discovery controls."""
from copy import deepcopy
import unittest

from integrate import A, B, EV2, compile_inventory, dependency_key, load, merge_taxonomy, requests, unique


class Integration(unittest.TestCase):
    def test_integrated_shape_and_reference_separation(self):
        catalog, audit = compile_inventory()
        self.assertEqual(audit["original"], {"rules": 118, "dependencies": 4})
        self.assertEqual(audit["integrated"], {"rules": 119, "dependencies": 10})
        self.assertEqual(audit["additions"]["reference_only"], 51)
        self.assertEqual(len(requests()["requests"]), 10)
        for path in (A / "taxonomy-extension.json", B / "taxonomy-proposal.json"):
            proposal = load(path)
            for section, entries in proposal.items():
                for key, value in entries.items():
                    self.assertEqual(load(EV2 / "taxonomy.json")[section][key], value)

    def test_renamed_dependency_does_not_evade_collision(self):
        catalog, _ = compile_inventory()
        entry = deepcopy(catalog.records["dependencies"]["EOM-D-620001@1"])
        entry["pin"] = "EOM-D-999999@1"
        entry["definition"] = "renamed-definition@1"
        for count, slot in enumerate(entry["bindings"].values()):
            new = f"EOM-Q-99999{count}@1"
            catalog.records["concepts"][new] = catalog.records["concepts"][slot["concept"]]
            slot["concept"] = new
        catalog.records["dependencies"][entry["pin"]] = entry
        with self.assertRaisesRegex(ValueError, "Equivalent normalized dependencies"):
            unique(catalog, "dependencies", dependency_key)

    def test_taxonomy_refuses_same_view_and_cross_view_collisions(self):
        taxonomy = load(EV2 / "taxonomy.json")
        with self.assertRaisesRegex(ValueError, "Taxonomy artifact_classification collision"):
            merge_taxonomy(taxonomy, [load(A / "taxonomy-extension.json")])
        with self.assertRaisesRegex(ValueError, "Cross-view classification collision"):
            merge_taxonomy(taxonomy, [{"artifact_classification": {"EOM-R-620001@1": ["power.rail"]}}])


if __name__ == "__main__":
    unittest.main()
