"""Builder smoke replay using the existing six EV1 models and test-only receipts."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from source_replay import (CASES, DEMAND, DEVICES, EV1, EV2, LIMIT, ROWS, PropagationCache,
                           build, lineage_pin, observation, observation_pin, overlay_receipt, run, run_ev1,
                           Catalog, derived, pack, record_receipt, relation, source)
from guided import export, plan


def fixture(name, rails):
    design, artifacts, _, _ = build(name, rails)
    owner = rails[0][2][0][0]
    row, part, variant, property_id = DEVICES[owner]
    rating = owner + ".rating"
    locator = design["registry"]["facts"][rating]["locator"]
    cells, values = zip(*ROWS[row][3])
    catalog, observed, rule = observation(row, part, variant, locator, property_id, "recommended", "continuous",
                                          "V", list(values), list(cells), demand=True)
    observed["subject"] = owner
    upstream = run_ev1(design, artifacts=artifacts)
    demand = "r0.l0.allocated"
    overlay = {"bindings": [
        dict(scope="component", subject=owner, context=observed["context"], role="input_limit", value=rating,
             concept=LIMIT, origin="source_fact", property=property_id, observation=observed),
        dict(scope="component", subject=owner, context=dict(observed["context"], rating="model_derived"),
             role="input_demand", value=demand, concept=DEMAND, origin="reviewed_derived",
             lineage_sha256=lineage_pin(upstream["trace"], demand)),
    ]}
    request = {"version": "ev2.guided@1", "open_requirements": [], "applications": [{
        "pin": rule["pin"], "scope": "component", "subject": owner, "scenario": design["scenario"],
        "bindings": {"demand": demand, "limit": rating},
    }]}
    trusted = {rule["review"]["receipt_sha256"],
               observation_pin(catalog.records["terms"]["TEST-TERM@1"], observed),
               overlay_receipt(catalog, upstream["lock_sha256"], overlay)}
    return catalog, design, artifacts, overlay, request, trusted


def prepare_demo(path, data, census=None, census_receipt=None):
    catalog, design, artifacts, overlay, request, trusted = data
    path.mkdir(parents=True, exist_ok=True)
    pack_args = []
    for pin, pack in sorted(catalog.packs.items()):
        pack_path = path / f"{pin}.json"
        pack_path.write_text(json.dumps(pack), encoding="utf-8")
        pack_args += ["--pack", str(pack_path)]
    source_args = []
    for key, blob in sorted(artifacts.items()):
        source = path / key
        source.write_bytes(blob)
        source_args += ["--source", f"{key}={source}"]
    return_code = path / "trust.json"
    for name, payload in (("design", design), ("overlay", overlay), ("application", request)):
        (path / f"{name}.json").write_text(json.dumps(payload), encoding="utf-8")
    options = [*pack_args, *source_args, "--overlay", str(path / "overlay.json")]
    if census is not None:
        census_path = path / "census.json"
        census_path.write_text(json.dumps(census), encoding="utf-8")
        options += ["--census", str(census_path), "--census-receipt", census_receipt]
    command = [sys.executable, "-B", str(EV2 / "ev2.py")]
    inputs = [str(path / "design.json"), str(path / "application.json"), *options]
    review = subprocess.run([*command, "guided-plan", *inputs], capture_output=True, check=True)
    # Fixture-only simulated independent approval. On real designs the operator
    # provisions trust after independent review, including exact local pack bytes.
    trusted = trusted | {json.loads(review.stdout)["approval_subject"]}
    return_code.write_text(json.dumps(sorted(trusted)), encoding="utf-8")
    inputs += ["--trust", str(return_code)]
    return command, inputs, source_args


def dependency_extension():
    catalog, design, artifacts, overlay, _, _ = fixture("actuator", CASES["actuator"])
    owner = CASES["actuator"][0][2][0][0]
    graph = design["dependency_graph"]
    producer, original, copied = "guided.copy", "r0.l0.allocated", "guided.copied"
    derived(graph, copied, component=owner)
    relation(graph, producer, "identity", {"i": original, "o": copied})
    graph["required_outputs"]["normal"].append(copied)
    test_slot = {"concept": DEMAND, "scope": "component", "origin": "reviewed_derived"}
    locator = design["registry"]["facts"][owner + ".rating"]["locator"]
    dependency = {
        "pin": "TEST-GUIDED-DEPENDENCY@1", "title": "Test identity extension", "rationale": "Verify explicit B3 input and output",
        "sources": [source(DEVICES[owner][0], locator, "guided-extension-fixture")],
        "selector": {"scope": "relation", "classes": ["identity"]}, "definition": "identity@1", "operator": "identity",
        "bindings": {"i": test_slot | {"subject_role": "input"}}, "outputs": {"o": test_slot | {"subject_role": "output"}},
        "review": {"state": "reviewed", "reviewer": "test oracle", "reason": "Test-only identity declaration"},
    }
    dependency["review"]["receipt_sha256"] = record_receipt(dependency)
    catalog = Catalog([*(json.dumps(item).encode() for item in catalog.packs.values()),
                       pack("dependency", dependencies=[dependency])])
    base = run_ev1(design, artifacts=artifacts)
    assert base["trace"]["values"][copied] == ["24", "24"]
    context = overlay["bindings"][1]["context"]
    overlay = {"bindings": [
        dict(test_slot, subject=owner, role=role, context=context, value=value,
             lineage_sha256=lineage_pin(base["trace"], value))
        for role, value in (("input", original), ("output", copied))
    ]}
    request = {"version": "ev2.guided@1", "open_requirements": [], "applications": [{
        "pin": dependency["pin"], "scope": "relation", "subject": producer, "scenario": design["scenario"],
        "bindings": {"i": original, "o": copied},
    }]}
    for crossed in (False, True):
        if crossed:
            request["applications"][0]["bindings"] = {"i": copied, "o": original}
        receipts = {dependency["review"]["receipt_sha256"], overlay_receipt(catalog, base["lock_sha256"], overlay),
                    plan(catalog, design, request, artifacts=artifacts, overlay=overlay)["approval_subject"]}
        result = run(catalog, design, artifacts=artifacts, overlay=overlay, application=request, trusted_receipts=receipts)
        evaluation, = result["evaluations"]
        assert evaluation["outcome"] == ("UNKNOWN" if crossed else "PASS"), evaluation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", type=Path)
    args = parser.parse_args()
    if not os.environ.get("EV1_TEST_DRIVE_PDF_DIR"):
        parser.error("set EV1_TEST_DRIVE_PDF_DIR to the private PDF cache")
    results = {}
    for name, rails in CASES.items():
        cache = PropagationCache()
        outcomes = {}
        for label in ("gold", "poison", "missing"):
            modified = deepcopy(rails)
            if label == "poison":
                src, _, loads = modified[0]
                modified[0] = src, "100", loads
            data = fixture(name, modified)
            catalog, design, artifacts, overlay, request, trusted = data
            if label == "missing":
                request["applications"][0]["bindings"]["limit"] = None
                request["open_requirements"] = ["Acquire the exact input operating limit"]
            report = plan(catalog, design, request, artifacts=artifacts, overlay=overlay)
            trusted.add(report["approval_subject"])
            options = dict(artifacts=artifacts, overlay=overlay, application=request, trusted_receipts=trusted)
            result = run(catalog, design, **options)
            assert result == run(catalog, design, cache=cache, **options)
            assert len(result["evaluations"]) == 1 and result["guided"]["approval_verified"]
            outcome = result["evaluations"][0]["outcome"]
            assert outcome == {"gold": "PASS", "poison": "FAIL", "missing": "UNKNOWN"}[label], result["evaluations"]
            assert result["status"] == "blocked"
            outcomes[label] = outcome
            if label == "gold":
                no_application = trusted - {report["approval_subject"]}
                withheld = run(catalog, design, **(options | {"trusted_receipts": no_application}))
                assert withheld["evaluations"][0]["outcome"] == "UNKNOWN"
                stale = deepcopy(request)
                stale["open_requirements"] = ["Review revised context and sources"]
                stale_result = run(catalog, design, **(options | {"application": stale}))
                assert not stale_result["guided"]["approval_verified"]
                assert stale_result["evaluations"][0]["outcome"] == "UNKNOWN"
                if name == "actuator":
                    original = export(catalog, design, request, artifacts=artifacts,
                                      overlay=overlay, trusted_receipts=trusted)
                    assert original["design"] == design
                    damaged = dict(artifacts)
                    source = next(iter(damaged))
                    for changed in (damaged | {source: damaged[source] + b"corrupted"},
                                    {key: blob for key, blob in damaged.items() if key != source}):
                        try:
                            export(catalog, design, request, artifacts=changed, overlay=overlay,
                                   trusted_receipts=trusted)
                        except ValueError as error:
                            assert "source bytes verified" in str(error)
                        else:
                            raise AssertionError("invalid sources authorized reviewed export")
                    selected = request["applications"][0]
                    with_inventory = deepcopy(request)
                    with_inventory["coverage"] = [
                        dict(family="input_voltage", scope=selected["scope"], subject=selected["subject"],
                             scenario=selected["scenario"], critical=True, state="selected", reason="Reviewed fixture control",
                             pins=[selected["pin"]]),
                        dict(family="battery_bms", scope=selected["scope"], subject=selected["subject"],
                             scenario=selected["scenario"], critical=True, state="unresolved", reason="No installed BMS shown",
                             pins=[]),
                    ]
                    altered = run(catalog, design, **(options | {"application": with_inventory}))
                    assert not altered["guided"]["approval_verified"]
                    prepared = plan(catalog, design, with_inventory, artifacts=artifacts, overlay=overlay)
                    disclosed = run(catalog, design, **(options | {"application": with_inventory,
                                    "trusted_receipts": trusted | {prepared["approval_subject"]}}))
                    assert disclosed["evaluations"][0]["outcome"] == "PASS" and disclosed["status"] == "blocked"
                    assert [row["family"] for row in disclosed["guided"]["open_critical_families"]] == ["battery_bms"]
                    expected = {"version": "ev2.census@1", "rows": [
                        {key: row[key] for key in ("family", "scope", "subject", "scenario", "critical")}
                        for row in with_inventory["coverage"]
                    ]}
                    independent = plan(catalog, design, with_inventory, artifacts=artifacts, overlay=overlay,
                                       expected_census=expected)["expected_census_subject"]
                    census_args = {"expected_census": expected, "census_receipt": independent}
                    for mutation in ("matched", "deleted", "demoted", "relabeled", "excluded", "reordered"):
                        changed = deepcopy(with_inventory)
                        if mutation == "deleted":
                            changed["coverage"].pop()
                        elif mutation == "demoted":
                            changed["coverage"][1]["critical"] = False
                        elif mutation == "relabeled":
                            changed["coverage"][1]["family"] = "invented"
                        elif mutation == "excluded":
                            changed["coverage"][1].update(state="excluded", reason="Unapproved exclusion")
                        elif mutation == "reordered":
                            changed["coverage"].reverse()
                        fresh = plan(catalog, design, changed, artifacts=artifacts, overlay=overlay, **census_args)
                        tested = run(catalog, design, **(options | census_args | {
                            "application": changed, "trusted_receipts": trusted | {fresh["approval_subject"]}}))
                        guide = tested["guided"]
                        assert guide["approval_verified"] and guide["census_verified"]
                        assert guide["semantic_coverage_status"] == "unassessed"
                        assert [row["family"] for row in guide["open_critical_families"]] == ["battery_bms", "input_voltage"]
                        if mutation == "matched":
                            matched = tested
                        elif mutation == "reordered":
                            assert matched == tested
                        else:
                            expected_key = {"deleted": "missing", "demoted": "criticality_mismatch",
                                            "relabeled": "unexpected", "excluded": "exclusion_unreviewed"}[mutation]
                            assert guide["coverage_status"] == "mismatch" and guide["census_diagnostics"][expected_key]
                            assert tested["status"] == "blocked"
                    assert disclosed["guided"]["coverage_status"] == "unassessed"
                    untrusted_census = run(catalog, design, **(options | {
                        "application": with_inventory, "expected_census": expected,
                        "trusted_receipts": trusted | {prepared["approval_subject"], independent}}))
                    assert untrusted_census["guided"]["coverage_status"] == "unassessed"
                    for corrupt_row in (with_inventory["coverage"][1],
                                        with_inventory["coverage"][1] | {"scenario": "other"},
                                        with_inventory["coverage"][1] | {"scope": "port", "subject": "absent"}):
                        invalid = deepcopy(with_inventory)
                        invalid["coverage"].append(corrupt_row)
                        try:
                            plan(catalog, design, invalid, artifacts=artifacts, overlay=overlay, **census_args)
                        except ValueError:
                            pass
                        else:
                            raise AssertionError("invalid submitted census key accepted")
                    with TemporaryDirectory() as directory:
                        demo = args.demo if args.demo is not None else Path(directory)
                        cli, inputs, sources = prepare_demo(demo, data)
                        if args.demo is None:
                            cli_packs = Catalog(path.read_bytes() for path in sorted(demo.glob("TEST-P-*.json")))
                            census_pin = plan(cli_packs, design, with_inventory, artifacts=artifacts, overlay=overlay,
                                              expected_census=expected)["expected_census_subject"]
                            cli, inputs, sources = prepare_demo(
                                demo, (catalog, design, artifacts, overlay, with_inventory, trusted),
                                expected, census_pin)
                            cli_result = subprocess.run([*cli, "guided-run", *inputs], capture_output=True)
                            assert cli_result.returncode == 1, cli_result.stderr
                            state = json.loads(cli_result.stdout)["guided"]
                            assert state["coverage_status"] == "reconciled_census_scope"
                            assert state["semantic_coverage_status"] == "unassessed"
                            assert [row["family"] for row in state["open_critical_families"]] == ["battery_bms", "input_voltage"]
                            cli, inputs, sources = prepare_demo(demo, data)
                        execution = subprocess.run([*cli, "guided-run", *inputs], capture_output=True)
                        assert execution.returncode == 1, execution.stderr
                        assert json.loads(execution.stdout)["evaluations"][0]["outcome"] == "PASS"
                        exported = subprocess.check_output([*cli, "guided-export", *inputs, "--design-only"])
                        export_path = demo / "exported.design.json"
                        export_path.write_bytes(exported)
                        native = subprocess.run([sys.executable, "-B", str(EV1 / "B6/cli.py"), "run",
                                                 str(export_path), *sources], capture_output=True)
                        assert native.returncode == 1, native.stderr
                        assert json.loads(native.stdout) == result["upstream"]
        results[name] = outcomes
    dependency_extension()
    print(json.dumps({"designs": results, "dependency_extension": {"declared": "PASS", "crossed": "UNKNOWN"}},
                     sort_keys=True))


if __name__ == "__main__":
    main()
