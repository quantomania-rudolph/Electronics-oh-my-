"""Scoped expansion regression checks. No upstream package is executed."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main

from import_modules import INVENTORY, ROOT, generate
from import_knowledge import generate as generate_knowledge
from catalog import import_packs
from index import Catalog
from library import Library, build
from contextlib import closing

EV2 = ROOT.parents[1]
EV1 = EV2.parent / "EV1"
for stage in ("B1", "B2", "B3", "B4", "B5", "B6"):
    sys.path[:0] = [str(EV1 / stage), str(EV1 / stage / "tests")]
from b6_fixtures import repin
from fixtures import approve, locks_for, q, state
from guided import plan
from projection import subject as projection_subject
from runtime import compare_bound_intervals, lineage_pin, overlay_receipt, record_receipt, run
from test_b6 import identity_bundle
from verification import run as run_ev1


def all_blobs():
    return [path.read_bytes() for path in sorted(EV2.glob("pilot/*/packs/*.json"))]


def mechanical_design(force, doc):
    # Deliberately new software-only design derived from an EV1 graph fixture.
    design = identity_bundle()
    registry = design["registry"]
    cid, fact = "load", "hd.dynamic"
    registry["components"][cid].update(part="Electrak-HD", variant="HD24-B017")
    classes = design["component_graph"]["part_classes"]
    classes["Electrak-HD"] = classes.pop("mock.load")
    registry["documents"]["hd.pdf"] = dict(evidence_type="manufacturer", identity="Electrak HD technical specifications",
         revision=doc["revision"], sha256=doc["sha256"], origin=doc["uri"], language="en",
         part="Electrak-HD", variant="HD24-B017", limitations="Axial force only; duty, stroke and mounting remain separate.")
    registry["facts"][fact] = dict(revision=1, document_id="hd.pdf", locator="PDF p19, maximum dynamic load",
         original_text="HDxx-B017 1.7 kN", property="dynamic_axial_force", quantity_id="q.hd.rating",
         part="Electrak-HD", variant="HD24-B017", rating="recommended",
         conditions="Exact actuator and verified dynamic axial load conditions.", scenario_ids=["normal"],
         author="fixture.author")
    registry["quantities"]["q.hd.rating"] = q("N", "0", "1700", key="hd.rating", source={"type": "fact", "id": fact})
    approve(registry, fact)
    registry["components"][cid].update(locks=locks_for(registry, [fact]), states={"normal": state([fact], ["q.hd.rating"])})
    registry["quantities"]["q.in"] = q("N", force, force, key="fixture.force")
    for role in registry["definitions"]["identity"]["roles"].values():
        role["dimension"] = "force"
    graph = design["dependency_graph"]
    graph["values"]["source"]["unit"] = "N"
    graph["values"]["load"].update(unit="N", component_id=cid)
    design["source_pins"]["hd.pdf"] = {"sha256": doc["sha256"], "revision": doc["revision"]}
    repin(design)
    return design


class ExpansionTest(TestCase):
    def setUp(self):
        self.cache = Path(os.environ["EV2_EXPANSION_PDF_DIR"])
        self.ev1 = Path(os.environ["EV1_TEST_DRIVE_PDF_DIR"])

    def test_rebuild_and_pin_poison(self):
        source = generate(self.ev1, self.cache)
        extra = generate_knowledge(Path(os.environ["EV2_EDG_CHECKOUT"]), self.cache / "modern", self.cache)
        self.assertEqual(source | extra, {p.name: p.read_bytes() for p in (ROOT / "packs").glob("*.json")})
        self.assertEqual(source, generate(self.ev1, self.cache))
        with TemporaryDirectory() as temp:
            target = Path(temp)
            for doc in INVENTORY["documents"].values():
                if doc["cache"] == "manufacturer":
                    (target / doc["file"]).symlink_to(self.cache / doc["file"])
            path = target / "ElectrakHD.pdf"
            path.unlink()
            path.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "source pin mismatch"):
                generate(self.ev1, target)

    def test_typed_predicates_and_search(self):
        blobs = all_blobs()
        report = import_packs(blobs)
        catalog = Catalog(blobs)
        self.assertEqual(report, import_packs(reversed(blobs)))
        self.assertEqual(len(catalog.records["rules"]), len(catalog.duplicate_groups))
        for spec in INVENTORY["rules"]:
            rule = catalog.records["rules"][f"EOM-R-{spec['number']}@1"]
            bounds = spec["bounds"]
            self.assertEqual(rule["review"]["state"], "candidate")
            self.assertEqual(compare_bound_intervals(rule, (bounds[1], bounds[1]), bounds)[0], "PASS")
            self.assertEqual(compare_bound_intervals(rule, None, bounds)[0], "UNKNOWN")
        ratio = next(rule for rule in catalog.records["rules"].values()
                     if "LACT12-12V-20: maximum duty fraction" in rule["title"])
        on_time = next(rule for rule in catalog.records["rules"].values()
                       if "one-minute continuous on-time" in rule["title"])
        for powered, window, outcomes in (("61", "244", ("PASS", "FAIL")),
                                           ("60", "200", ("FAIL", "PASS")),
                                           ("60", "240", ("PASS", "PASS"))):
            fraction = f"{powered}/{window}"
            self.assertEqual(compare_bound_intervals(ratio, (fraction, fraction), ("0", "0.25"))[0], outcomes[0])
            self.assertEqual(compare_bound_intervals(on_time, (powered, powered), ("0", "60"))[0], outcomes[1])
        with TemporaryDirectory() as temp:
            one, two = (Path(temp) / name for name in ("one.db", "two.db"))
            build(one, catalog)
            build(two, Catalog(reversed(blobs)))
            self.assertEqual(one.read_bytes(), two.read_bytes())
            with closing(Library(one)) as library:
                for family, text, view in [
                    ("mechanical.linear", "dynamic axial force", "invariant"),
                    ("mechanical.dynamics", "endpoint wrench", "reference"),
                    ("mechanical.fasteners", "linear actuator mounting", "reference"),
                    ("power.budget", "positive rail load", "dependency"),
                    ("battery.charge", "charge channel current", "invariant"),
                    ("conversion.regulator", "configured output voltage", "invariant"),
                    ("communications", "serial rate", "invariant"),
                ]:
                    self.assertTrue(library.find(category=family, view=view, text=text)["items"], family)
                self.assertTrue(library.find(view="variant", text="HD24-B017")["items"])

    def test_guided_mechanical_boundary_with_private_manufacturer_bytes(self):
        blobs = all_blobs()
        pin = next(f'EOM-R-{row["number"]}@1' for row in INVENTORY["rules"] if row["role"] == "dynamic_axial_force")
        catalog = Catalog(blobs)
        original = catalog.records["rules"][pin]
        # Test-only authorization of a cloned pack. The shipped candidate remains untouched.
        reviewed_blobs = []
        for blob in blobs:
            pack = json.loads(blob)
            for item in pack.get("rules", ()):
                if item["pin"] == pin:
                    item["review"] = {"state": "reviewed", "reviewer": "fixture.scope", "reason": "Synthetic replay only"}
                    item["review"]["receipt_sha256"] = record_receipt(item)
            reviewed_blobs.append(json.dumps(pack).encode())
        reviewed = Catalog(reviewed_blobs)
        doc = INVENTORY["documents"]["hd"]
        artifacts = {"hd.pdf": (self.cache / doc["file"]).read_bytes()}
        for force, outcome in (("1700", "PASS"), ("1701", "FAIL"), (None, "UNKNOWN")):
            with self.subTest(force=force):
                design = mechanical_design(force or "1700", doc)
                base = run_ev1(design, artifacts=artifacts)
                slot = original["bindings"]["demand"]
                concept = catalog.records["concepts"][slot["concept"]]
                overlay = {"classifications": [{"scope": "component", "subject": "load",
                                                 "conditions": slot["conditions"]}],
                           "bindings": [{"value": "load", "concept": concept["pin"], "role": slot["subject_role"],
                                         "scope": "component", "subject": "load", "context": concept["context"],
                                         "origin": "reviewed_derived", "lineage_sha256": lineage_pin(base["trace"], "load")}]}
                request = {"version": "ev2.guided@1", "open_requirements": [],
                           "applications": [{"pin": pin, "scope": "component", "subject": "load", "scenario": "normal",
                                             "bindings": {"demand": "load" if force else None}}]}
                approval = plan(reviewed, design, request, artifacts=artifacts, overlay=overlay)["approval_subject"]
                receipts = {approval, record_receipt(reviewed.records["rules"][pin]),
                            overlay_receipt(reviewed, base["lock_sha256"], overlay)}
                claim = {"source_sha256": doc["sha256"], "row": "PDF p19, HDxx-B017",
                         "column": "Maximum dynamic axial load", "original_value": "1.7", "original_unit": "kN",
                         "transform": "kN to N factor 1000; lower endpoint is a demand magnitude domain",
                         "conditions": "Dynamic axial thrust in the declared exact configuration."}
                options = dict(artifacts=artifacts, overlay=overlay, application=request,
                               projection_claims={pin: claim})
                record = reviewed.records["rules"][pin]
                independent = projection_subject(reviewed, record, claim)
                withheld = run(reviewed, design, **options, trusted_receipts=receipts)
                self.assertEqual(withheld["evaluations"][0]["reason"], "numeric_projection_review_unverified")
                for field, value in (("original_unit", "N"), ("conditions", "Static and eccentric load")):
                    poisoned = options | {"projection_claims": {pin: claim | {field: value}}}
                    refused = run(reviewed, design, **poisoned, trusted_receipts=receipts | {independent})
                    self.assertEqual(refused["evaluations"][0]["reason"], "numeric_projection_review_unverified")
                result = run(reviewed, design, **options, trusted_receipts=receipts | {independent})
                self.assertEqual(result["evaluations"][0]["outcome"], outcome, result["evaluations"])
                self.assertEqual(result["status"], "blocked")


if __name__ == "__main__":
    main()
