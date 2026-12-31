"""Check semantic identity on explicit catalog entries and abstention on aliases."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Engineering-Verification/EV2/tests"))
from source_replay import Catalog, EV2
from index import rebuild, search


class VocabularyAudit(TestCase):
    def test_identity_distinctness_and_unreviewed_alias(self):
        example = Catalog((path.read_bytes() for path in (EV2 / "examples").glob("*.json")),
                          allow_synthetic=True)
        pilot = Catalog(path.read_bytes() for path in (EV2 / "pilot").glob("*/packs/*.json"))
        with TemporaryDirectory() as scratch:
            database = Path(scratch) / "vocabulary.sqlite"
            rebuild(database, example)
            exact, = search(database, alias="Tension d’alimentation", language="fr", kind="concepts")
            normalized, = search(database, alias="TENSION D’ALIMENTATION", language="fr", kind="concepts")
            self.assertEqual(exact["pin"], normalized["pin"])
            self.assertEqual(exact["semantic_role"], "supply_voltage_limit")
            self.assertEqual(search(database, alias="Tension d’alimentation", language="en"), [])
        concepts = pilot.records["concepts"]
        roles = {entry["semantic_role"]: entry for entry in concepts.values()}
        pairs = (
            ("rail_forward_source_voltage", "rail_sink_operating_voltage_envelope"),
            ("rail_reverse_source_voltage", "rail_forward_source_voltage"),
            ("fuse_trip_current_rating", "fuse_hold_current_rating"),
            ("component_dc_dissipated_power_magnitude",
             "component_dc_dissipation_rating_at_local_conditions"),
        )
        for first, second in pairs:
            with self.subTest(first=first, second=second):
                self.assertEqual(roles[first]["unit"], roles[second]["unit"])
                self.assertNotEqual(roles[first]["pin"], roles[second]["pin"])


if __name__ == "__main__":
    main()
