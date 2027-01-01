"""Scoped replay of the six upstream designs and four pinned source ambiguity probes."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main

EV2 = Path(__file__).resolve().parents[1]
EV1 = EV2.parent / "EV1"
DRIVE = EV2.parents[1] / "evidence" / "ev1" / "test-drive"
sys.path[:0] = [str(EV2), str(DRIVE)]
for stage in ("B1", "B2", "B3", "B4", "B5", "B6"):
    # Match drive_six's fixture/module priority.
    sys.path[:0] = [str(EV1 / stage), str(EV1 / stage / "tests")]

from b3_fixtures import derived, relation
from drive_six import CASES, DEVICES, build
from index import Catalog
from propagation import PropagationCache
from runtime import lineage_pin, overlay_receipt, record_receipt, run
from test_source_check import CACHE, MANIFEST, ROWS, check
from translation import observation_pin, translate
from verification import run as run_ev1

LIMIT = "TEST-LIMIT@1"
VARIANT = "TEST-VARIANT@1"
DEMAND = "TEST-DEMAND@1"


def source(row_id, locator, suffix):
    doc = MANIFEST[ROWS[row_id][0]]
    return {"uri": doc["source_url"], "revision": doc["revision"], "sha256": doc["sha256"],
            "locator": locator, "native_id": suffix, "method": "manual",
            "license": "Manufacturer copyrighted. Reference only."}


def citation_bytes(row_id):
    return (CACHE / MANIFEST[ROWS[row_id][0]]["archive_path"]).read_bytes()


def pack(library, **tables):
    trace = [{"source": entry["sources"][0], "decision": "accepted", "target": entry["pin"],
              "reason": "Scoped test case provenance"} for entries in tables.values() for entry in entries]
    return json.dumps(dict(schema_version="ev2.catalog@1", pack=f"TEST-P-{library}@1", library=library,
                           purpose="catalog", **{"import": {"adapter": "TEST-PROBE@1", "revision": "1", "trace": trace}},
                           **tables)).encode()


def observation(row_id, part, variant, locator, token, rating, time_basis, unit, bounds, cells,
                *, demand=False, conditions=None, dependency=None):
    """Test-only structured interpretation of rows already inventoried in PR #7."""
    evidence = source(row_id, locator, "observation")
    context = {"kind": "absolute", "rating": rating, "time_basis": time_basis, "variant": VARIANT}
    if conditions:
        context["conditions"] = conditions
    concept = dict(pin=LIMIT, label=token, dimension="dimensionless" if unit == "%" else "voltage",
                   unit="1" if unit == "%" else unit, semantic_role="input_limit", context=context,
                   aliases=[dict(token=token, language="en", sources=[evidence])],
                   sources=[source(row_id, locator, "concept")])
    term = dict(pin="TEST-TERM@1", token=token, language="en", source_unit=unit, sources=[evidence],
                state="mapped", context=context, candidates=[LIMIT], reviewer="test-source-oracle", reason="Pinned row")
    variant_record = dict(pin=VARIANT, part=part, variant=variant, manufacturer="Test fixture label",
                          sources=[source(row_id, locator, "variant")])
    concepts = [concept]
    packs = [pack("variant", variants=[variant_record])]
    rules = []
    if demand:
        demand_context = dict(context, rating="model_derived")
        concepts.append(dict(concept, pin=DEMAND, context=demand_context, semantic_role="input_demand",
                             sources=[source(row_id, locator, "demand-concept")]))
        rule = dict(pin="TEST-RULE@1", title="Source-backed input envelope replay",
                    sources=[source(row_id, locator, "within-rule")], rationale="Compare the reviewed test input envelope",
                    selector={"scope": "component", "variants": [VARIANT]},
                    bindings={"demand": dict(concept=DEMAND, scope="component", subject_role="input_demand",
                                             origin="reviewed_derived"),
                              "limit": dict(concept=LIMIT, scope="component", subject_role="input_limit",
                                            origin="source_fact")},
                    review={"state": "reviewed", "reason": "Test-only receipt", "reviewer": "test-oracle"},
                    activation="automatic", severity="blocking", quantifier="each_matching_subject_scenario",
                    missing="unknown", expression=dict(op="within", demand="demand", limit={"binding": "limit"},
                                                       equality="inclusive", overlap="unknown"),
                    cases={key: [f"test:{key}"] for key in ("gold", "poison", "boundary", "missing")})
        rule["review"]["receipt_sha256"] = record_receipt(rule)
        rules.append(rule)
    if rules:
        packs.append(pack("component", rules=rules, policies=[]))
    if dependency:
        packs.append(pack("dependency", dependencies=[dependency]))
    packs.append(pack("vocabulary", concepts=concepts, terms=[term]))
    observed = dict(scope="component", subject=part, scenario="normal", source=evidence, token=token, language="en",
                    context=context, unit=unit, lo=bounds[0], hi=bounds[1], uncertainty="enclosed", cells=cells)
    return Catalog(packs), observed, (rule if demand else None)


class PinnedSourceReplay(TestCase):
    def test_literal_false_acceptances_are_blocked_by_semantic_review(self):
        cases = (
            # Page 2 voltage cells 0 and 1 belong to the G column; 2 and 3 are L.
            (6, "DDR-30", "DDR-30G-5", "VOLTAGE RANGE", "recommended", "continuous", "V",
             ("9", "36"), [0, 1], [(2, "18"), (3, "75")], {}, "semantic_review_unverified"),
            # Page 6 Table 1 is absolute maximum, distinct from Table 3.
            (3, "STSPIN820", "STSPIN820", "VS", "absolute_maximum", "not_applicable", "V",
             ("-0.3", "48"), [0, 1], ROWS[3][3], {"rating": "recommended"}, "semantic_context_mismatch"),
            # The vendor explicitly labels the selected efficiency cell typical.
            (7, "DDR-30", "DDR-30G-5", "EFFICIENCY (Typ.)", "typical", "not_applicable", "%",
             ("85", "85"), [0], [(0, "85")], {"rating": "guaranteed"}, "semantic_context_mismatch"),
            # The row itself restricts the 40 V maximum to t < 500 ms.
            (5, "MC33926", "MC33926", "VPWR(T)", "guaranteed", "transient", "V",
             ("40", "40"), [1], [(1, "40")], {"time_basis": "continuous"}, "semantic_context_mismatch"),
        )
        for row, part, variant, token, rating, time, unit, bounds, cells, poison, change, reason in cases:
            with self.subTest(row=row, token=token):
                conditions = {"pulse_duration": "less_than_500_ms"} if row == 5 else None
                check(ROWS[row], cells=[(index, bounds[min(i, 1)]) for i, index in enumerate(cells)])
                check(ROWS[row], cells=poison)
                catalog, original, _ = observation(row, part, variant, f"PDF page {ROWS[row][1]}, {token}",
                                                   token, rating, time, unit, bounds, cells, conditions=conditions)
                artifacts = {original["source"]["sha256"]: citation_bytes(row)}
                term = catalog.records["terms"]["TEST-TERM@1"]
                trusted = {observation_pin(term, original)}
                gold = translate(catalog, original, artifacts=artifacts, trusted_observations=trusted)
                self.assertEqual(gold["state"], "mapped")
                if unit == "%":
                    self.assertEqual(gold["bounds"], ["17/20", "17/20"])
                wrong = dict(original, lo=poison[0][1], hi=poison[-1][1], cells=[cell for cell, _ in poison],
                             context=original["context"] | change)
                result = translate(catalog, wrong, artifacts=artifacts, trusted_observations=trusted)
                self.assertEqual((result["state"], result["reason"]), ("unknown", reason))

    def test_six_designs_reviewed_source_and_lineage_across_cold_warm_and_poison(self):
        for name, rails in CASES.items():
            with self.subTest(design=name):
                first_resource = rails[0][2][0][0]
                row, part, variant, prop = DEVICES[first_resource]
                row_info = ROWS[row]
                limits = [bound for _, bound in row_info[3]]
                cells = [cell for cell, _ in row_info[3]]
                cache = PropagationCache()
                for voltage, expected in ((rails[0][1], "PASS"), ("100", "FAIL")):
                    mutated = deepcopy(rails)
                    mutated[0] = (rails[0][0], voltage, rails[0][2])
                    design, artifacts, _, _ = build(name, mutated)
                    fact_id = first_resource + ".rating"
                    locator = design["registry"]["facts"][fact_id]["locator"]
                    catalog, observed, rule = observation(row, part, variant, locator, prop, "recommended",
                                                          "continuous", "V", limits, cells, demand=True)
                    observed["subject"] = first_resource
                    term = catalog.records["terms"]["TEST-TERM@1"]
                    base = run_ev1(design, artifacts=artifacts)
                    demand = "r0.l0.allocated"
                    source_binding = dict(scope="component", subject=first_resource, context=observed["context"],
                                          role="input_limit", value=fact_id, concept=LIMIT,
                                          origin="source_fact", property=prop, observation=observed)
                    demand_binding = dict(scope="component", subject=first_resource, role="input_demand",
                                          context=dict(observed["context"], rating="model_derived"),
                                          value=demand, concept=DEMAND, origin="reviewed_derived",
                                          lineage_sha256=lineage_pin(base["trace"], demand))
                    overlay = {"bindings": [source_binding, demand_binding]}
                    receipts = {rule["review"]["receipt_sha256"], observation_pin(term, observed),
                                overlay_receipt(catalog, base["lock_sha256"], overlay)}
                    cold = run(catalog, design, artifacts=artifacts, overlay=overlay, trusted_receipts=receipts)
                    warm = run(catalog, design, artifacts=artifacts, overlay=overlay, trusted_receipts=receipts, cache=cache)
                    self.assertEqual(warm, cold)
                    self.assertEqual(cold["status"], "blocked")
                    target, = [item for item in cold["evaluations"] if item["subject"] == first_resource]
                    self.assertEqual(target["outcome"], expected, target)
                    if expected == "PASS":
                        repeat = run(catalog, design, artifacts=artifacts, overlay=overlay,
                                     trusted_receipts=receipts, cache=cache)
                        self.assertEqual(repeat, cold)
                        stale = {"bindings": [source_binding, dict(demand_binding, lineage_sha256="0" * 64)]}
                        trust = receipts | {overlay_receipt(catalog, base["lock_sha256"], stale)}
                        blocked = run(catalog, design, artifacts=artifacts, overlay=stale, trusted_receipts=trust)
                        target, = [item for item in blocked["evaluations"] if item["subject"] == first_resource]
                        self.assertEqual(target["outcome"], "UNKNOWN")
                        missing = dict(artifacts)
                        del missing[first_resource + ".pdf"]
                        blocked = run(catalog, design, artifacts=missing, overlay=overlay, trusted_receipts=receipts)
                        self.assertTrue(all(item["outcome"] != "PASS" for item in blocked["evaluations"]))
                self.assertGreater(cache.stats()["hits"], 0)

    def test_reviewed_extension_uses_declared_b3_role_bindings_and_b4_lineage(self):
        name = "actuator"
        design, artifacts, _, _ = build(name, CASES[name])
        graph = design["dependency_graph"]
        component = CASES[name][0][2][0][0]
        producer, source_value, result_value = "ev2.copy", "r0.l0.allocated", "ev2.copied"
        derived(graph, result_value, component=component)
        relation(graph, producer, "identity", {"i": source_value, "o": result_value})
        graph["required_outputs"]["normal"].append(result_value)
        row, part, variant, prop = DEVICES[component]
        locator = design["registry"]["facts"][component + ".rating"]["locator"]
        slot = {"concept": DEMAND, "scope": "component", "origin": "reviewed_derived"}
        dependency = dict(pin="TEST-D@1", title="Test-only declared identity", rationale="Exercise reviewed reuse",
                          sources=[source(row, locator, "dependency-test-fixture")],
                          selector={"scope": "relation", "classes": ["identity"]}, definition="identity@1",
                          operator="identity", bindings={"i": dict(slot, subject_role="input")},
                          outputs={"o": dict(slot, subject_role="output")},
                          review={"state": "reviewed", "reason": "Test-only provenance", "reviewer": "test oracle"})
        dependency["review"]["receipt_sha256"] = record_receipt(dependency)
        row_cells = ROWS[row][3]
        catalog, observed, _ = observation(row, part, variant, locator, prop, "recommended", "continuous", "V",
                                            [bound for _, bound in row_cells], [cell for cell, _ in row_cells],
                                            demand=True, dependency=dependency)
        base = run_ev1(design, artifacts=artifacts)
        self.assertEqual(base["trace"]["values"][result_value], ["24", "24"])
        context = dict(observed["context"], rating="model_derived")
        overlay = {"bindings": [
            dict(slot, subject=component, role=role, context=context, value=value,
                 lineage_sha256=lineage_pin(base["trace"], value))
            for role, value in (("input", source_value), ("output", result_value))
        ]}
        receipts = {dependency["review"]["receipt_sha256"], overlay_receipt(catalog, base["lock_sha256"], overlay)}
        result = run(catalog, design, artifacts=artifacts, overlay=overlay, trusted_receipts=receipts)
        own, = [item for item in result["evaluations"] if item["subject"] == producer]
        self.assertEqual((own["outcome"], own["reason"]), ("PASS", "declared_relation_verified"))
        self.assertEqual(set(own["bindings"]), {"i"})
        self.assertEqual(own["outputs"]["o"]["provenance"]["relation_id"], producer)
        permuted = {"bindings": list(reversed(overlay["bindings"]))}
        self.assertEqual(run(catalog, design, artifacts=artifacts, overlay=permuted, trusted_receipts=receipts), result)

        poison = {"bindings": [dict(overlay["bindings"][0], role="output"),
                               dict(overlay["bindings"][1], role="input")]}
        receipts.add(overlay_receipt(catalog, base["lock_sha256"], poison))
        wrong = run(catalog, design, artifacts=artifacts, overlay=poison, trusted_receipts=receipts)
        own, = [item for item in wrong["evaluations"] if item["subject"] == producer]
        self.assertEqual((own["outcome"], own["reason"]), ("UNKNOWN", "dependency_binding_unresolved"))

        with TemporaryDirectory() as directory:
            root = Path(directory)
            args = [sys.executable, "-B", str(EV2 / "ev2.py"), "run", str(root / "design.json"),
                    "--overlay", str(root / "overlay.json"), "--trust", str(root / "trust.json")]
            for name, data in (("design", design), ("overlay", overlay), ("trust", sorted(receipts))):
                (root / f"{name}.json").write_text(json.dumps(data))
            for pin, pack in catalog.packs.items():
                path = root / f"{pin}.json"
                path.write_text(json.dumps(pack))
                args.extend(["--pack", str(path)])
            for key, blob in artifacts.items():
                path = root / key
                path.write_bytes(blob)
                args.extend(["--source", f"{key}={path}"])
            execution = subprocess.run(args, capture_output=True)
            self.assertEqual(execution.returncode, 1, execution.stderr)
            report = json.loads(execution.stdout)
            self.assertEqual(report["status"], "blocked")
            own, = [item for item in report["evaluations"] if item["subject"] == producer]
            self.assertEqual(own["outcome"], "PASS")
            mismatch = subprocess.run([*args, "--lock", "0" * 64], capture_output=True)
            self.assertEqual(mismatch.returncode, 2)
            self.assertIn(b"EV2 application lock mismatch", mismatch.stderr)


if __name__ == "__main__":
    if not os.environ.get("EV1_TEST_DRIVE_PDF_DIR"):
        raise SystemExit("Set EV1_TEST_DRIVE_PDF_DIR to a privately staged pinned PDF directory")
    main()
