"""Exercise the agent-facing discovery interface over exact repository packs."""
from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

EV2 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EV2))
from index import Catalog
from library import Library, build, taxonomy


class LibraryTest(TestCase):
    def test_exact_broad_views_and_gaps(self):
        paths = sorted(path for family in ("component", "power") for path in (EV2 / "pilot" / family / "packs").glob("*.json"))
        catalog = Catalog(path.read_bytes() for path in paths)
        with TemporaryDirectory() as directory:
            first, second = (Path(directory) / name for name in ("first.sqlite", "second.sqlite"))
            bind = build(first, catalog)
            self.assertEqual(bind, build(second, Catalog(path.read_bytes() for path in reversed(paths))))
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with closing(Library(first)) as library:
                battery = library.browse("battery pack")["categories"][0]
                self.assertTrue({"battery.charge", "battery.chemistry", "battery.bms", "battery.wiring",
                                 "battery.thermal", "battery.voltage", "battery.discharge", "battery.storage"}
                                <= set(battery["children"]))
                bms = library.browse("BMS")["categories"][0]
                self.assertEqual(bms["executable_coverage"], "missing")
                self.assertEqual(set(bms["parents"]), {"battery", "protection"})
                self.assertEqual(library.browse("CAN")["categories"][0]["executable_coverage"], "missing")
                self.assertIn("signals.digital", library.browse("CAN")["categories"][0]["related_categories"])
                self.assertEqual(library.find(category="battery", exact=True)["items"], [])
                broad = library.find(category="battery", view="invariant", limit=1)
                follow = library.find(category="battery", view="invariant", limit=1, offset=broad["next_offset"])
                self.assertEqual({broad["items"][0]["pin"], follow["items"][0]["pin"]},
                                 {"EOM-R-200009@1", "EOM-R-200010@1"})
                self.assertIsNone(follow["next_offset"])
                self.assertEqual({entry["maturity"] for entry in broad["items"] + follow["items"]}, {"candidate"})
                row, = library.find(related="EOM-R-200010@1")["items"]
                self.assertEqual(row["pin"], "EOM-R-200009@1")
                self.assertIn("expression", library.detail(row["pin"])["record"])
                self.assertIsNone(library.detail("EOM-R-200009")["record"])
                self.assertEqual(library.find(view="dependency")["items"], [])
                results = library.batch([{"category": "battery.charge"}, {"category": "signals.digital"}])["results"]
                self.assertEqual([len(page["items"]) for page in results], [0, 3])
                self.assertEqual(len(library.find(text="regulator operating", view="invariant")["items"]), 1)
                for query in ({"limit": 51}, {"offset": 1001}, {"text": "x" * 257}):
                    with self.assertRaises(ValueError):
                        library.find(**query)
            cli = [sys.executable, "-B", str(EV2 / "library.py")]
            command = subprocess.check_output([*cli, "find", str(first), "--category", "battery", "--limit", "2"])
            self.assertEqual(len(json.loads(command)["items"]), 2)

    def test_compound_scaffold_keeps_values_and_review_unfilled(self):
        paths = sorted(EV2.glob("pilot/*/packs/*.json"))
        catalog = Catalog(path.read_bytes() for path in paths)
        with TemporaryDirectory() as temp:
            database = Path(temp) / "index.sqlite"
            build(database, catalog)
            with closing(Library(database)) as library:
                report = library.discover("battery motor protection", families=["battery.storage"],
                                          selected=["EOM-R-400001@1"], limit=8)
                self.assertLessEqual(len(report["cards"]), 8)
                self.assertEqual(len({item["pin"] for item in report["cards"]}), len(report["cards"]))
                self.assertEqual(report["admission"], "advisory_discovery")
                storage, = [family for family in report["families"] if family["id"] == "battery.storage"]
                self.assertFalse(storage["missing_candidate"])
                self.assertEqual(storage["direct"], 1)
                scaffold, = report["scaffolds"]
                self.assertEqual(scaffold["slots"]["demand"]["unit"], "V")
                self.assertIsNone(scaffold["application"]["bindings"]["demand"])
                self.assertIsNone(scaffold["application"]["subject"])
                self.assertTrue(all(value is None for value in scaffold["receipts"].values()))
                self.assertIn("endpoint", scaffold["slots"]["demand"]["conditions"])
                self.assertIn("uri", report["cards"][0]["source"][0])
                named = library.discover("battery motor", families=["battery", "battery.charge", "battery.storage"],
                                         named=True, per_family=1)
                self.assertEqual(len({card["pin"] for card in named["cards"]}), len(named["cards"]))
                battery, charge, storage = named["families"]
                self.assertEqual(charge["shortlisted"][0]["membership"], "direct")
                self.assertIsNotNone(battery["next_offset"])
                self.assertTrue(storage["shortlisted"])
                self.assertFalse(named["scaffolds"])
                next_page = library.discover("battery motor", families=["battery"], named=True,
                                             per_family=1, family_offset=battery["next_offset"])
                self.assertNotEqual(next_page["cards"][0]["pin"], battery["shortlisted"][0]["pin"])


    def test_invalid_taxonomy_cycle(self):
        data, _ = taxonomy()
        data["categories"]["battery"]["parents"] = ["battery.bms"]
        with TemporaryDirectory() as directory:
            path = Path(directory) / "taxonomy.json"
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "cyclic"):
                taxonomy(path)
