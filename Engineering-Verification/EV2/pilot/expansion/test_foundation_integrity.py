"""Builder controls for ordered, semantic and numeric admission boundaries."""
import json
from pathlib import Path
import os
import sys
from unittest import TestCase, main

EV2 = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(EV2), str(EV2 / "pilot/expansion")]
from test_expansion import INVENTORY, all_blobs, mechanical_design, repin, approve, locks_for, q
from b3_fixtures import base, derived, leaf, mk, relation, role, template
from b6_fixtures import bundle
import census
from guided import export, plan
from index import Catalog
from projection import subject
from runtime import lineage_pin, record_receipt, run
from verification import run as native

FORCE, RATIO, ON_TIME = (f"EOM-R-{number}@1" for number in (500073, 500075, 500076))
THOMSON = "EOM-R-500066@1"
DIODE = "EOM-D-510003@1"


def reviewed(pins, mutate=None):
    packs = [json.loads(blob) for blob in all_blobs()]
    for pack in packs:
        for record in pack.get("rules", []) + pack.get("dependencies", []):
            if record["pin"] in pins:
                if mutate is not None:
                    mutate(record)
                record["review"] = {"state": "reviewed", "reviewer": "fixture.builder",
                                    "reason": "Software-test receipt only"}
                record["review"]["receipt_sha256"] = record_receipt(record)
    return Catalog(json.dumps(pack).encode() for pack in packs)


def exact_source(env, file):
    root = os.environ.get(env)
    if root is None:
        raise AssertionError(f"{env} is required for exact-source integrity replay")
    return (Path(root) / file).read_bytes()


def overlay_for(catalog, trace, scoped, values):
    bindings, conditions = [], []
    for pin, bound in values.items():
        rec = (catalog.records["rules"] | catalog.records["dependencies"])[pin]
        guard = dict(set.intersection(*(set(slot["conditions"].items()) for slot in rec["bindings"].values())))
        if guard:
            conditions.append(scoped | {"pin": pin, "conditions": guard})
        for name, details in (rec["bindings"] | rec.get("outputs", {})).items():
            concept = catalog.records["concepts"][details["concept"]]
            value = bound[name]
            bindings.append(scoped | {"value": value, "role": details["subject_role"], "concept": concept["pin"],
                             "origin": "reviewed_derived", "lineage_sha256": lineage_pin(trace, value),
                             "context": concept["context"]})
    return {"bindings": bindings, "rule_conditions": conditions}


def request_for(scoped, values, coverage=None):
    request = {"version": "ev2.guided@1", "open_requirements": [],
               "applications": [scoped | {"scenario": "normal", "pin": pin, "bindings": bindings}
                                for pin, bindings in values.items()]}
    if coverage is not None:
        request["coverage"] = coverage
    return request


def claim(record, *, row, column, value, unit, transform):
    return {"source_sha256": record["sources"][0]["sha256"], "row": row, "column": column,
            "original_value": value, "original_unit": unit, "transform": transform,
            "conditions": "Exact cited variant and conditions in the selected rule; test-only approval."}


def options(catalog, design, application, overlay, artifacts=None, expected=None, claims=None, policies=True):
    common = {"overlay": overlay, "artifacts": artifacts, "expected_census": expected, "projection_claims": claims}
    if expected:
        common["census_receipt"] = plan(catalog, design, application, **common)["expected_census_subject"]
    review = plan(catalog, design, application, **common)
    trust = {review["approval_subject"], review["overlay_review_subject"]}
    trust.update(row["review_sha256"] for row in review["review_subjects"].values())
    trust.update(review["projection_review_subjects"].values())
    if policies:
        trust.update(row["review_sha256"] for row in review["cycle_policy_review_subjects"])
    return common | {"trusted_receipts": trust}


def pololu_design(source, powered, fraction):
    original = INVENTORY["documents"]["hd"]
    design = mechanical_design("200", original)
    registry, dep = design["registry"], design["dependency_graph"]
    registry["components"]["load"].update(part="Glideforce-LACT12", variant="LACT12-12V-20-2312")
    design["component_graph"]["part_classes"]["Glideforce-LACT12"] = (
        design["component_graph"]["part_classes"].pop("Electrak-HD"))
    registry["documents"]["hd.pdf"].update(
        part="Glideforce-LACT12", variant="LACT12-12V-20-2312", identity="Pololu LACT12-12V-20",
        revision=source["revision"], sha256=source["sha256"], origin=source["uri"])
    design["source_pins"]["hd.pdf"] = {k: source[k] for k in ("sha256", "revision")}
    fact = registry["facts"]["hd.dynamic"]
    fact.update(part="Glideforce-LACT12", variant="LACT12-12V-20-2312",
                locator="Specifications, Dynamic load", original_text="110 lb (50 kg)",
                conditions="Manufacturer axial dynamic load only.")
    registry["quantities"]["q.hd.rating"] = q("N", "0", "489", key="hd.rating",
                                              source={"type": "fact", "id": "hd.dynamic"})
    approve(registry, "hd.dynamic")
    registry["components"]["load"]["locks"] = locks_for(registry, ["hd.dynamic"])
    for name, unit, dimension, value in (
        ("powered", "s", "time", powered), ("fraction", "1", "dimensionless", fraction),
    ):
        registry["quantities"]["q." + name] = q(unit, value, value, key=name)
        registry["components"]["load"]["states"]["normal"]["quantity_ids"].append("q." + name)
        template(registry, "identity." + name, {
            key: {"kind": "absolute", "dimension": dimension, "direction": direction, "required": True}
            for key, direction in (("i", "input"), ("o", "output"))
        })
        leaf(dep, "input." + name, "q." + name, unit, component="load")
        derived(dep, name, unit, component="load")
        relation(dep, "copy." + name, "identity." + name, {"i": "input." + name, "o": name})
        design["adapters"]["identity." + name] = {"kind": "standard", "operation": "identity", "version": 1}
    repin(design)
    return design


class FoundationIntegrity(TestCase):
    def test_native_asymmetry_and_fresh_review(self):
        artifact = exact_source("EV2_EDG_CHECKOUT", "edg/circuits/PowerConditioning.py")
        catalog = reviewed({DIODE})
        source = catalog.records["dependencies"][DIODE]["sources"][0]["sha256"]
        scoped = {"scope": "relation", "subject": "diode"}
        bound = {"a": "vin", "b": "drop", "out": "vout"}
        values = {DIODE: bound}
        application = request_for(scoped, values)
        for a, b, gold, swapped in (("24", "1", "23", "-23"), ("13", "4", "9", "-9")):
            registry = base()
            template(registry, "module.difference", {"a": role("V", "input"), "b": role("V", "input"),
                                                      "out": role("V", "output", kind="signed")})
            registry["quantities"].update({"q.vin": q("V", a, a), "q.drop": q("V", b, b)})
            snapshot, graph, dep = mk(registry)
            for name in ("vin", "drop"):
                leaf(dep, "input." + name, "q." + name)
                derived(dep, name)
                relation(dep, "copy." + name, "identity", {"i": "input." + name, "o": name})
            derived(dep, "vout", kind="signed")
            relation(dep, "diode", "module.difference", bound)
            dep["required_outputs"]["normal"] = ["vout"]
            design = bundle(snapshot, graph, dep,
                            {"identity": ("identity", None), "module.difference": ("difference", None)})
            for role_map, expected, outcome in (
                (None, gold, "PASS"), ({"a": "a", "b": "b", "out": "out"}, gold, "PASS"),
                ({"a": "b", "b": "a", "out": "out"}, swapped, "UNKNOWN"),
            ):
                if role_map is not None:
                    design["adapters"]["module.difference"]["roles"] = role_map
                upstream = native(design)
                self.assertEqual(upstream["trace"]["values"]["vout"], [expected] * 2)
                overlay = overlay_for(catalog, upstream["trace"], scoped, values)
                kw = options(catalog, design, application, overlay)
                result = run(catalog, design, application=application, catalog_artifacts={source: artifact}, **kw)
                self.assertEqual(result["upstream"], upstream)
                result, = result["evaluations"]
                self.assertEqual(result["outcome"], outcome)
                if outcome == "UNKNOWN":
                    self.assertEqual(result["reason"], "wrong_relation_operand_mapping")
                released = export(catalog, design, application, **kw)
                self.assertEqual(released["export_kind"], "native_structural")
                self.assertEqual(native(released["design"]), upstream)

    def test_numeric_mutation_with_fresh_application_and_record_receipts(self):
        doc = INVENTORY["documents"]["hd"]
        artifacts = {"hd.pdf": exact_source("EV2_EXPANSION_PDF_DIR", "ElectrakHD.pdf")}
        design = mechanical_design("1800", doc)
        scoped = {"scope": "component", "subject": "load"}
        values = {THOMSON: {"demand": "load"}}
        app = request_for(scoped, values)
        original = reviewed({THOMSON})
        evidence = claim(original.records["rules"][THOMSON], row="p19 HDxx-B017", column="Dynamic load",
                         value="1.7", unit="kN", transform="Multiply upper endpoint by 1000 to N")
        independent = subject(original, original.records["rules"][THOMSON], evidence)
        trace = native(design, artifacts=artifacts)["trace"]
        for catalog, expected in ((original, "FAIL"), (
                reviewed({THOMSON}, lambda record: record["expression"]["limit"].update(hi="17000")), "UNKNOWN")):
            overlay = overlay_for(catalog, trace, scoped, values)
            kw = options(catalog, design, app, overlay, artifacts, claims={THOMSON: evidence})
            planned = plan(catalog, design, app, overlay=overlay, artifacts=artifacts,
                           projection_claims={THOMSON: evidence})
            kw["trusted_receipts"].discard(planned["projection_review_subjects"][THOMSON])
            kw["trusted_receipts"].add(independent)
            result, = run(catalog, design, application=app, **kw)["evaluations"]
            self.assertEqual(result["outcome"], expected)
            if expected == "UNKNOWN":
                self.assertEqual(result["reason"], "numeric_projection_review_unverified")

    def test_duty_conjunction_wrong_family_and_exact_binding(self):
        blob = exact_source("EV2_EXPANSION_PDF_DIR", "pololu-2312.html")
        artifacts = {"hd.pdf": blob}
        catalog = reviewed({FORCE, RATIO, ON_TIME})
        source = catalog.records["rules"][RATIO]["sources"][0]
        scoped = {"scope": "component", "subject": "load"}
        base_row = scoped | {"scenario": "normal", "critical": True}
        force = base_row | {"family": "force"}
        duty = base_row | {"family": "duty"}
        values = {FORCE: {"demand": "load"}, RATIO: {"demand": "fraction"}, ON_TIME: {"demand": "powered"}}
        identity = {pin: {"pin": pin, "bindings": bind} for pin, bind in values.items()}
        expected = {"version": "ev2.census@2", "rows": [
            force | {"any_of": [[identity[FORCE]]]},
            duty | {"any_of": [[identity[RATIO], identity[ON_TIME]]]},
        ]}
        claims = {pin: claim(catalog.records["rules"][pin], row="Pololu 2312 specifications",
                             column=label, value=value, unit=unit, transform=transform)
                  for pin, label, value, unit, transform in (
                      (FORCE, "Dynamic load", "110", "lbf", "Conservative floor in N"),
                      (RATIO, "Duty cycle", "25", "%", "Divide by 100"),
                      (ON_TIME, "Duty cycle example", "1", "min", "Named policy cap, multiply by 60"),
                  )}
        for powered, fraction, links, policy, state in (
            ("60", "0.25", [RATIO, ON_TIME], True, "discharged"),
            ("61", "0.25", [RATIO, ON_TIME], True, "evidence_not_passing"),
            ("60", "0.30", [RATIO, ON_TIME], True, "evidence_not_passing"),
            ("60", "0.25", [RATIO, ON_TIME], False, "evidence_not_passing"),
            ("60", "0.25", [RATIO], True, "incomplete_evidence"),
            ("60", "0.25", [FORCE], True, "unapproved_evidence"),
        ):
            with self.subTest(powered=powered, fraction=fraction, links=links, policy=policy):
                design = pololu_design(source, powered, fraction)
                trace = native(design, artifacts=artifacts)["trace"]
                chosen = {pin: values[pin] for pin in set(links) | {FORCE}}
                overlay = overlay_for(catalog, trace, scoped, chosen)
                rows = [row | {"state": "selected", "reason": "Builder regression", "pins": pins}
                        for row, pins in ((force, [FORCE]), (duty, links))]
                app = request_for(scoped, chosen, rows)
                kw = options(catalog, design, app, overlay, artifacts, expected, claims, policy)
                report = run(catalog, design, application=app, **kw)
                guide = report["guided"]
                self.assertEqual(guide["coverage_status"], "reconciled_census_scope")
                self.assertEqual({row["family"]: row["state"] for row in guide["family_evidence"]},
                                 {"force": "discharged", "duty": state})
                self.assertEqual([row["family"] for row in guide["open_critical_families"]],
                                 [] if state == "discharged" else ["duty"])
                if not policy:
                    item = next(item for item in report["evaluations"] if item["pin"] == ON_TIME)
                    self.assertEqual(item["reason"], "named_cycle_policy_unverified")
                self.assertEqual(report["status"], "blocked")
        force_rows = [expected["rows"][0], force | {"family": "axial_load", "any_of": [[identity[FORCE]]]}]
        submitted = [row | {"state": "selected", "pins": [FORCE]} for row in force_rows]
        pass_map = {(FORCE, "component", "load"): "PASS"}
        for demand, outcome in (("load", "discharged"), ("wrong", "unapproved_evidence")):
            states = census.evidence_states(force_rows, submitted, True,
                     {(FORCE, "component", "load"): {"demand": demand}}, pass_map, semantic=True)
            self.assertEqual([row["state"] for row in states], [outcome, outcome])


if __name__ == "__main__":
    main()
