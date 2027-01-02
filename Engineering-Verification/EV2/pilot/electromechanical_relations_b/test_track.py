"""Track B cold replay of source import, discovery and exact EV1 operators."""
from contextlib import closing
from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from import_track import DATA, EV2, HERE, compile_packs, pin, projection
from index import Catalog
from library import Library, build
from guided import plan
from runtime import compare_bound_intervals, lineage_pin, record_receipt, run

EV1 = EV2.parent / "EV1"
for stage in ("B1", "B2", "B3", "B4", "B5", "B6"):
    sys.path[:0] = [str(EV1 / stage), str(EV1 / stage / "tests")]

from b6_fixtures import bundle, repin
from fixtures import approve, locks_for, state
from test_b6 import identity_bundle
from verification import run as run_ev1
from b4_fixtures import base, derived, graph, leaf, mk, q, relation, role, template
from propagation import propagate, standard_adapter

PACKS = HERE / "packs"
PRIVATE = Path(os.environ.get("EV2_TRACK_B_PRIVATE", "/tmp/ev2-track-b-private"))

# Declared software controls, not vendor ratings. Endpoints are hand-derived.
CASES = {
    "power_vi": ({"v": ("20", "24"), "i": ("-3", "-2")}, {"p": ("-72", "-40")},
                 {"i": ("0", "0")}, {"p": ("0", "0")}),
    "reverse_pv": ({"p": ("24", "36"), "v": ("12", "24")}, {"i": ("1", "3")},
                   {"v": ("0", "12")}, None),
    "converter": ({"pin": ("20", "30"), "eta": ("0.75", "0.8")},
                  {"pout": ("15", "24"), "loss": ("4", "7.5")}, {"eta": ("0.75", "1.01")}, None),
    "thermal_add": ({"ambient": ("290", "300"), "rise": ("5", "10")},
                    {"hot": ("295", "310")}, {"rise": ("-310", "-305")}, None),
}


def actual(record, concepts, values):
    name = record["definition"].split("@")[0]
    registry = base()
    roles = {}
    for slots, direction in ((record["bindings"], "input"), (record["outputs"], "output")):
        for key, slot in slots.items():
            concept = concepts[slot["concept"]]
            unit, kind = concept["unit"], concept["context"]["kind"]
            roles[key] = role(unit, direction, kind=kind)
            if direction == "input":
                source = None
                if values[key] == (None, None):
                    request_id = "req." + key
                    registry["information_requests"][request_id] = dict(
                        question="Missing fixture operand", owner="fixture.author", severity="critical",
                        status="open", quantity_ids=["q." + key], blocked_ids=["load"],
                        dedupe_key="fixture." + key, component_id="load")
                    source = {"type": "request", "id": request_id}
                registry["quantities"]["q." + key] = q(unit, *values[key], kind=kind, key=key, source=source)
    template(registry, name, roles)
    snapshot, physical, dependencies = mk(registry)
    for key in record["bindings"]:
        data = concepts[record["bindings"][key]["concept"]]
        leaf(dependencies, key, "q." + key, data["unit"], data["context"]["kind"])
    for key in record["outputs"]:
        data = concepts[record["outputs"][key]["concept"]]
        derived(dependencies, key, data["unit"], data["context"]["kind"])
    relation(dependencies, "authored", name, {key: key for key in roles})
    dependencies["required_outputs"]["normal"] = sorted(record["outputs"])
    dependency = graph((snapshot, physical, dependencies))
    adapter = standard_adapter(snapshot, name, record["operator"])
    return propagate(dependency, "normal", {name: adapter})


class TrackB(unittest.TestCase):
    def test_source_regeneration_and_numeric_mutations(self):
        once, taxonomy = compile_packs(PRIVATE)
        twice, _ = compile_packs(PRIVATE)
        self.assertEqual(once, twice)
        self.assertEqual(once, {path.name: path.read_bytes() for path in PACKS.glob("*.json")})
        self.assertEqual(taxonomy, json.loads((HERE / "taxonomy-proposal.json").read_bytes()))
        spec = deepcopy(DATA["fuse"])
        for field, wrong in (("expected_current", "10000"), ("voltage", "48")):
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, "numeric projection"):
                    projection(PRIVATE / "mini297.pdf", spec | {field: wrong})
        with TemporaryDirectory() as tmp:
            staged = Path(tmp)
            for original in PRIVATE.iterdir():
                if original.is_file():
                    (staged / original.name).write_bytes(original.read_bytes())
            with (staged / "mini297.pdf").open("ab") as handle:
                handle.write(b"x")
            with self.assertRaisesRegex(ValueError, "Source bytes do not match: mini"):
                compile_packs(staged)

    def test_all_dependencies_use_ev1_operator_and_domains(self):
        catalog = Catalog(path.read_bytes() for path in PACKS.glob("*.json"))
        concepts = catalog.records["concepts"]
        for record in catalog.records["dependencies"].values():
            operation = record["operator"]
            inputs, expected, poison, expected_poison = CASES[operation]
            for variant, values, bounds in (("gold", inputs, expected),
                                             ("boundary-or-invalid", inputs | poison, expected_poison)):
                with self.subTest(operation=operation, variant=variant):
                    report = actual(record, concepts, values)
                    if bounds is None:
                        self.assertEqual(report["relations"]["authored"], "domain_error")
                        self.assertEqual(set(report["missing_outputs"]), record["outputs"].keys())
                    else:
                        self.assertEqual(report["relations"]["authored"], "computed")
                        for key, expected_pair in bounds.items():
                            output = report["values"][key]
                            self.assertEqual((output.lo, output.hi), tuple(map(Fraction, expected_pair)))
            missing = {**inputs, next(iter(inputs)): (None, None)}
            report = actual(record, concepts, missing)
            self.assertNotEqual(report["relations"]["authored"], "computed")
            self.assertEqual(set(report["missing_outputs"]), record["outputs"].keys())

    def test_native_b6_chain_preserves_explicit_mechanical_boundary(self):
        # Separate the modeled mechanical force from the independently supplied
        # electrical input power. No implicit motor conversion is asserted.
        registry = base()
        template(registry, "force_enclosure", {"force": role("N", "input"),
                 "ratio": role("1", "input"), "out": role("N", "output")})
        template(registry, "track-b.converter", {"pin": role("W", "input"),
                 "eta": role("1", "input"), "pout": role("W", "output"),
                 "loss": role("W", "output")})
        template(registry, "track-b.reverse_pv", {"p": role("W", "input"),
                 "v": role("V", "input"), "i": role("A", "output")})
        inputs = {"load_force": ("N", "100"), "gain": ("1", "2"),
                  "converter_pin": ("W", "60"), "efficiency": ("1", "0.8"),
                  "selected_output_voltage": ("V", "24")}
        for key, (unit, value) in inputs.items():
            registry["quantities"]["q." + key] = q(unit, value, value, key=key)
        snapshot, physical, dependencies = mk(registry)
        for key, (unit, _) in inputs.items():
            leaf(dependencies, key, "q." + key, unit)
        for key, unit in {"force_demand": "N", "pout": "W", "loss": "W", "draw": "A"}.items():
            derived(dependencies, key, unit)
        relation(dependencies, "force_path", "force_enclosure",
                 {"force": "load_force", "ratio": "gain", "out": "force_demand"})
        relation(dependencies, "power_path", "track-b.converter",
                 {"pin": "converter_pin", "eta": "efficiency", "pout": "pout", "loss": "loss"})
        relation(dependencies, "current_path", "track-b.reverse_pv",
                 {"p": "pout", "v": "selected_output_voltage", "i": "draw"})
        dependencies["required_outputs"]["normal"] = ["force_demand", "pout", "loss", "draw"]
        design = bundle(snapshot, physical, dependencies, {
            "force_enclosure": ("fulcrum", None), "track-b.converter": ("converter", None),
            "track-b.reverse_pv": ("reverse_pv", None),
        })
        with TemporaryDirectory() as temp:
            path = Path(temp) / "design.json"
            path.write_text(json.dumps(design))
            result = subprocess.run([sys.executable, "-B", str(EV1 / "B6/cli.py"), "run", str(path)],
                                    capture_output=True)
        self.assertIn(result.returncode, (0, 1), result.stderr.decode())
        report = json.loads(result.stdout)
        self.assertEqual(report["qualification"], "not_evaluated")
        values = report["trace"]["values"]
        for key, expected in {"force_demand": "200", "pout": "48", "loss": "12", "draw": "2"}.items():
            self.assertEqual(list(map(Fraction, values[key])), [Fraction(expected)] * 2)
        self.assertEqual(report["trace"]["provenance"]["pout"]["inputs"]["pin"], "converter_pin")
        self.assertEqual(report["trace"]["provenance"]["draw"]["inputs"]["p"], "pout")

    def test_interrupting_projection_and_catalog_cli(self):
        catalog = Catalog(path.read_bytes() for path in PACKS.glob("*.json"))
        rule = catalog.records["rules"][pin("R", 1)]
        limit = rule["expression"]["limit"]
        bounds = (limit["lo"], limit["hi"])
        for demand, verdict in (("999", "PASS"), ("1000", "PASS"), ("1001", "FAIL"),
                                ("-1", "FAIL"), (None, "UNKNOWN")):
            self.assertEqual(compare_bound_intervals(rule, (demand, demand) if demand is not None else None,
                                                     bounds)[0], verdict)
        output = subprocess.check_output([sys.executable, "-B", str(EV2 / "catalog.py"),
                                          "validate", *map(str, sorted(PACKS.glob("*.json")))])
        self.assertTrue(json.loads(output)["valid"])

    def test_guided_interrupting_requires_both_exact_originals(self):
        reviewed = []
        for path in PACKS.glob("*.json"):
            document = json.loads(path.read_bytes())
            for candidate in document.get("rules", []):
                candidate["review"] = {"state": "reviewed", "reviewer": "fixture.reviewer",
                                       "reason": "Synthetic trust used to test the guided path"}
                candidate["review"]["receipt_sha256"] = record_receipt(candidate)
            reviewed.append(json.dumps(document).encode())
        catalog = Catalog(reviewed)
        rule = catalog.records["rules"][pin("R", 1)]
        slot = rule["bindings"]["demand"]
        context = catalog.records["concepts"][slot["concept"]]["context"]
        identity = catalog.records["variants"][pin("V", 1)]
        doc = DATA["sources"]["mini"]
        pdf = (PRIVATE / doc["path"]).read_bytes()
        sku = DATA["sources"]["mini-sku"]
        product = (PRIVATE / sku["path"]).read_bytes()
        artifacts = {"mini.pdf": pdf}
        for demand, evidence, binding, projected, verdict in (
            ("1000", {sku["sha256"]: product}, "load", True, "PASS"),
            ("1001", {sku["sha256"]: product}, "load", True, "FAIL"),
            ("1000", {}, "load", True, "UNKNOWN"),
            ("1000", {sku["sha256"]: product}, "load", False, "UNKNOWN"),
            ("1000", {sku["sha256"]: product}, None, True, "UNKNOWN"),
        ):
            with self.subTest(demand=demand, evidence=bool(evidence), binding=binding):
                design = identity_bundle()
                registry = design["registry"]
                part, variant = identity["part"], identity["variant"]
                registry["components"]["load"].update(part=part, variant=variant)
                classes = design["component_graph"]["part_classes"]
                classes[part] = classes.pop("mock.load")
                registry["documents"]["mini.pdf"] = dict(
                    evidence_type="manufacturer", identity="Littelfuse MINI 297", revision=doc["revision"],
                    sha256=doc["sha256"], origin=doc["uri"], language="en", part=part, variant=variant,
                    limitations="Applicable interrupting point only, not an installed fuse decision.")
                registry["facts"]["interrupt"] = dict(
                    revision=1, document_id="mini.pdf", locator="PDF p1, Interrupting Rating",
                    original_text="1000 A at 32 V DC", property="interrupting",
                    quantity_id="q.interrupt", part=part, variant=variant, rating="guaranteed",
                    conditions="Synthetic application assumes the printed test basis",
                    scenario_ids=["normal"], author="fixture.author")
                registry["quantities"]["q.interrupt"] = q(
                    "A", "1000", "1000", key="interrupt", source={"type": "fact", "id": "interrupt"})
                approve(registry, "interrupt")
                registry["components"]["load"].update(
                    locks=locks_for(registry, ["interrupt"]), states={"normal": state(["interrupt"], ["q.interrupt"])})
                registry["quantities"]["q.in"] = q("A", demand, demand, key="fixture.fault")
                for role_spec in registry["definitions"]["identity"]["roles"].values():
                    role_spec["dimension"] = "current"
                values = design["dependency_graph"]["values"]
                values["source"]["unit"] = "A"
                values["load"].update(unit="A", component_id="load")
                design["source_pins"]["mini.pdf"] = {key: doc[key] for key in ("revision", "sha256")}
                repin(design)
                raw = run_ev1(design, artifacts=artifacts)
                overlay = {
                    "classifications": [{"scope": "component", "subject": "load", "conditions": slot["conditions"]}],
                    "bindings": [{"scope": "component", "subject": "load", "value": "load",
                                  "role": slot["subject_role"], "context": context, "concept": slot["concept"],
                                  "origin": "reviewed_derived", "lineage_sha256": lineage_pin(raw["trace"], "load")}],
                }
                application = {"version": "ev2.guided@1", "open_requirements": [],
                               "applications": [{"pin": rule["pin"], "scope": "component", "subject": "load",
                                                 "scenario": "normal", "bindings": {"demand": binding}}]}
                claims = {rule["pin"]: {
                    "source_sha256": doc["sha256"], "row": "PDF p1 Interrupting Rating",
                    "column": "Value at 32 V DC", "original_value": "1000", "original_unit": "A",
                    "transform": "Identity in A; nonnegative magnitude. Use only the 32 V DC test basis.",
                    "conditions": "Exact 0297010.WXNV with test-only fixture conditions and review.",
                }}
                proposed = plan(catalog, design, application, artifacts=artifacts, overlay=overlay,
                                projection_claims=claims)
                trust = {proposed["approval_subject"], proposed["overlay_review_subject"], record_receipt(rule)}
                if projected:
                    trust.add(proposed["projection_review_subjects"][rule["pin"]])
                result = run(catalog, design, artifacts=artifacts, catalog_artifacts=evidence,
                             overlay=overlay, application=application, trusted_receipts=trust,
                             projection_claims=claims)
                if not projected:
                    self.assertEqual(result["evaluations"][0]["reason"], "numeric_projection_review_unverified")
                self.assertEqual(result["upstream"], raw)
                self.assertEqual(result["evaluations"][0]["outcome"], verdict, result["evaluations"])
                self.assertEqual(result["status"], "blocked")

    def test_combined_catalog_and_proposed_retrieval(self):
        baseline = sorted(EV2.glob("pilot/*/packs/*.json"))
        paths = [path for path in baseline if path.parent != PACKS]
        originals = [path.read_bytes() for path in paths]
        additions = [path.read_bytes() for path in sorted(PACKS.glob("*.json"))]
        before = Catalog(originals)
        after = Catalog(originals + additions)
        self.assertEqual(len(before.records["rules"]), 118)
        self.assertEqual(len(after.records["rules"]), 119)
        self.assertEqual(len(after.records["dependencies"]) - len(before.records["dependencies"]), 4)
        for key, record in before.records["rules"].items():
            self.assertEqual(after.records["rules"][key], record)
        self.assertEqual(after.summary["semantic_sha256"],
                         Catalog(reversed(originals + additions)).summary["semantic_sha256"])
        taxonomy = json.loads((EV2 / "taxonomy.json").read_bytes())
        proposal = json.loads((HERE / "taxonomy-proposal.json").read_bytes())
        for field, rows in proposal.items():
            taxonomy.setdefault(field, {}).update(rows)
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            config = path / "taxonomy.json"
            config.write_text(json.dumps(taxonomy))
            build(path / "index.db", after, config)
            with closing(Library(path / "index.db")) as library:
                for view, category, keyword, identifier in (
                    ("invariant", "protection.fuse", "interrupting", pin("R", 1)),
                    ("reference", "electromechanical", "armature current", pin("T", 1)),
                    ("dependency", "power.rail", "signed DC drive", pin("D", 1)),
                ):
                    hits = library.find(view=view, category=category, text=keyword)["items"]
                    self.assertIn(identifier, {card["pin"] for card in hits})


if __name__ == "__main__":
    unittest.main()
