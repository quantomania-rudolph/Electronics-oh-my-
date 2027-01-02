"""Scoped oversight probes. Run on the pinned builder checkout with private source bytes."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
EV2 = ROOT / "Engineering-Verification/EV2"
sys.path[:0] = [str(EV2), str(EV2 / "pilot/expansion")]

from guided import export, plan
from test_expansion import (INVENTORY, all_blobs, lineage_pin, mechanical_design,
                            overlay_receipt, record_receipt, run, run_ev1, Catalog)


def emit(case, **fields):
    print(json.dumps({"case": case, **fields}, sort_keys=True))


def reviewed(pin, table):
    packs = [json.loads(blob) for blob in all_blobs()]
    for pack in packs:
        for rule in pack.get(table, []):
            if rule["pin"] == pin:
                rule["review"] = {"state": "reviewed", "reviewer": "fixture.oversight",
                                  "reason": "Synthetic test-only receipt"}
                rule["review"]["receipt_sha256"] = record_receipt(rule)
    return Catalog([json.dumps(pack).encode() for pack in packs])


def force_probe(pdf):
    pin = "EOM-R-500066@1"
    doc = INVENTORY["documents"]["hd"]
    source = pdf.read_bytes()
    assert sha256(source).hexdigest() == doc["sha256"]
    artifacts = {"hd.pdf": source}
    catalog = reviewed(pin, "rules")
    record = catalog.records["rules"][pin]
    slot = record["bindings"]["demand"]
    design = mechanical_design("1700", doc)
    upstream = run_ev1(design, artifacts=artifacts)
    assert upstream["trace"]["values"]["load"] == ["1700", "1700"]
    overlay = {
        "classifications": [{"scope": "component", "subject": "load", "conditions": slot["conditions"]}],
        "bindings": [{"value": "load", "concept": slot["concept"], "role": slot["subject_role"],
                      "scope": "component", "subject": "load", "origin": "reviewed_derived",
                      "context": catalog.records["concepts"][slot["concept"]]["context"],
                      "lineage_sha256": lineage_pin(upstream["trace"], "load")}],
    }
    scoped = {"scope": "component", "subject": "load", "scenario": "normal"}
    force = scoped | {"family": "mechanical.force.dynamic", "critical": True}
    duty = scoped | {"family": "mechanical.duty", "critical": True}
    census = {"version": "ev2.census@1", "rows": [force, duty]}
    force_row = force | {"state": "selected", "reason": "Exact dynamic force comparison", "pins": [pin]}
    duty_row = duty | {"state": "unresolved", "reason": "Missing operating cycle data", "pins": []}
    request = {
        "version": "ev2.guided@1", "open_requirements": [], "coverage": [force_row, duty_row],
        "applications": [scoped | {"pin": pin, "bindings": {"demand": "load"}}],
    }
    proposed = plan(catalog, design, request, artifacts=artifacts, overlay=overlay, expected_census=census)
    review_args = {"artifacts": artifacts, "overlay": overlay, "expected_census": census,
                   "census_receipt": proposed["expected_census_subject"]}
    basic_receipts = {record_receipt(record), overlay_receipt(catalog, upstream["lock_sha256"], overlay)}

    def approval(app):
        return basic_receipts | {plan(catalog, design, app, **review_args)["approval_subject"]}

    def run_case(name, app, receipts=None, **overrides):
        options = review_args | overrides
        report = run(catalog, design, application=app,
                     trusted_receipts=approval(app) if receipts is None else receipts, **options)
        item, = report["evaluations"]
        guided = report["guided"]
        emit(name, outcome=item["outcome"], reason=item["reason"], status=report["status"],
             upstream_status=report["upstream"]["status"],
             coverage=guided["coverage_status"],
             missing=[row["family"] for row in guided["census_diagnostics"]["missing"]],
             open_critical=[row["family"] for row in guided["open_critical_families"]],
             approval_verified=guided["approval_verified"])
        return report, item

    gold, item = run_case("force_with_unresolved_duty", request)
    assert item["outcome"] == "PASS" and gold["status"] == "blocked"
    assert gold["upstream"] == upstream
    assert [row["family"] for row in gold["guided"]["open_critical_families"]] == [duty["family"]]
    _, item = run_case("changed_request_stale_receipt",
                       request | {"open_requirements": ["Review mount reaction"]}, approval(request))
    assert item["outcome"] == "UNKNOWN" and item["reason"] == "guided_application_approval_missing_or_stale"
    _, item = run_case("corrupt_source", request, artifacts={"hd.pdf": source + b"corrupt"})
    assert item["outcome"] == "UNKNOWN" and item["reason"] == "record_source_unverified"
    missing = deepcopy(request)
    missing["applications"][0]["bindings"]["demand"] = None
    _, item = run_case("missing_operand", missing)
    assert item["outcome"] == "UNKNOWN"
    omitted = request | {"coverage": [force_row]}
    report, _ = run_case("omitted_critical_duty_fresh_receipt", omitted)
    assert report["status"] == "blocked" and report["guided"]["census_diagnostics"]["missing"] == [duty]
    try:
        export(catalog, design, omitted, trusted_receipts=approval(omitted), **review_args)
    except ValueError as error:
        assert "unreconciled" in str(error)
        emit("export_omission", rejected=str(error))
    else:
        raise AssertionError("export allowed unreconciled census")
    exported = export(catalog, design, request, trusted_receipts=approval(request), **review_args)
    assert run_ev1(exported["design"], artifacts=artifacts) == upstream
    emit("native_export", replay_equal=True, report_sha256=upstream["report_sha256"])
    relabeled = request | {"coverage": [force_row, duty_row | {
        "state": "selected", "reason": "Same force result presented as duty", "pins": [pin]}]}
    report, _ = run_case("unrelated_pass_used_for_duty", relabeled)
    emit("unrelated_pass_duty_row", row=next(row for row in report["guided"]["coverage_inventory"]
                                             if row["family"] == duty["family"]))
    assert not report["guided"]["open_critical_families"], "Behavior changed, re-evaluate finding"
    assert report["guided"]["coverage_status"] == "reconciled_census_scope"


def dependency_probe(source_path):
    from b3_fixtures import base, derived, leaf, mk, relation, role, template
    from b6_fixtures import bundle
    from fixtures import q

    pin = "EOM-D-510003@1"
    catalog = reviewed(pin, "dependencies")
    record = catalog.records["dependencies"][pin]
    source = source_path.read_bytes()
    digest = record["sources"][0]["sha256"]
    assert sha256(source).hexdigest() == digest

    registry = base()
    template(registry, "module.difference", {"a": role("V", "input"), "b": role("V", "input"),
                                              "out": role("V", "output", kind="signed")})
    registry["quantities"].update({"q.vin": q("V", "24", "24", key="vin"),
                                  "q.drop": q("V", "1", "1", key="drop")})
    snapshot, physical, graph = mk(registry)
    for label in ("vin", "drop"):
        leaf(graph, "input." + label, "q." + label)
        derived(graph, label)
        relation(graph, "copy." + label, "identity", {"i": "input." + label, "o": label})
    derived(graph, "vout", kind="signed")
    bound = {"a": "vin", "b": "drop", "out": "vout"}
    relation(graph, "diode", "module.difference", bound)
    graph["required_outputs"]["normal"] = ["vout"]
    design = bundle(snapshot, physical, graph,
                    {"identity": ("identity", None), "module.difference": ("difference", None)})
    scoped = {"scope": "relation", "subject": "diode"}
    request = {"version": "ev2.guided@1", "open_requirements": [],
               "applications": [scoped | {"pin": pin, "scenario": "normal", "bindings": bound}]}
    for case, roles, number in (
        ("dependency_exact_role_map", {"a": "a", "b": "b", "out": "out"}, "23"),
        ("dependency_swapped_role_map", {"a": "b", "b": "a", "out": "out"}, "-23"),
    ):
        design["adapters"]["module.difference"]["roles"] = roles
        native = run_ev1(design)
        assert native["trace"]["values"]["vout"] == [number, number]
        slots = record["bindings"] | record["outputs"]
        overlay = {
            "classifications": [scoped | {"conditions": slots["a"]["conditions"]}],
            "bindings": [scoped | {
                "value": value, "role": slots[name]["subject_role"], "concept": slots[name]["concept"],
                "origin": "reviewed_derived", "lineage_sha256": lineage_pin(native["trace"], value),
                "context": catalog.records["concepts"][slots[name]["concept"]]["context"],
            } for name, value in bound.items()],
        }
        proposed = plan(catalog, design, request, overlay=overlay)
        receipts = {proposed["approval_subject"], proposed["overlay_review_subject"], record_receipt(record)}
        report = run(catalog, design, application=request, overlay=overlay,
                     catalog_artifacts={digest: source}, trusted_receipts=receipts)
        result, = report["evaluations"]
        emit(case, voltage=number, outcome=result["outcome"], reason=result["reason"],
             upstream_status=native["status"], status=report["status"])
        if result["outcome"] != "PASS":
            emit("dependency_binding_details", entries=result["bindings"], outputs=result["outputs"])
        assert result["outcome"] == "PASS", "Behavior changed, re-evaluate finding"
        if case == "dependency_exact_role_map":
            without_source = run(catalog, design, application=request, overlay=overlay, trusted_receipts=receipts)
            missing, = without_source["evaluations"]
            assert missing["reason"] == "record_source_unverified"
            released = export(catalog, design, request, overlay=overlay, trusted_receipts=receipts)
            assert run_ev1(released["design"]) == native
            emit("export_missing_catalog_source", guided_outcome=missing["outcome"],
                 guided_reason=missing["reason"], exported=True, replay_equal=True)


if __name__ == "__main__":
    cache = Path(sys.argv[1])
    force_probe(cache / "ElectrakHD.pdf")
    dependency_probe(cache / "PowerConditioning.py")
