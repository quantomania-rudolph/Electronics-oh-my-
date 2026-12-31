"""Independent public-interface gold and poison cases for B5."""
from copy import deepcopy
from dataclasses import replace
import unittest

from b2_fixtures import rebind
from b3_fixtures import leaf, role, source_chain
from b4_fixtures import EVM_ADAPTERS, SOURCE_CHAIN_ADAPTERS, evm_module_pair
from checks import digest, plain, run_checks
from component_graph import ComponentGraph
from dependency_graph import DependencyGraph
from fixtures import approve, q, requirement
from operations import report_requests, request_id, request_queue, review_dispositions
from propagation import standard_adapter
from registry import RegistrySnapshot


NOW = "2026-12-29T12:00:00Z"
BEFORE = "2026-12-29T11:59:59Z"
BUCK_HASH = "6b899344dda01d5cc4ddc729b98d11525e66b849a8dd6a6c50e2544a547ce18e"
DRIVER_HASH = "a51d0e2b9375c7cdbc41fc628c1086a8709e9a63ca5929afb5a33dd7424be0ef"


def screen(pack, data, dependencies, name, component, limit, window, *,
           predicate="within", prop="VIN", kind="absolute", rating="recommended", unit="V"):
    qid = "q.audit." + name
    value = "env." + name
    data["quantities"][qid] = q(unit, *window, kind=kind, key=name)
    req = requirement(qid, {"level": "component", "id": component})
    req.update(severity="material", comparator=predicate, owner="audit.design")
    data["requirements"][name] = req
    leaf(dependencies, value, qid, unit, kind=kind, component=component)
    pack["rules"][name] = dict(revision=1, unit=unit, kind=kind, predicate=predicate,
                               equality="inclusive", overlap="unknown", rating=rating, property=prop,
                               severity="material", source=limit, rationale="Declared scope comparison")
    pack["checks"][name] = dict(rule=name, revision=1, scenario="normal", component=component,
                                demand=value, limits=[limit], requirement=name)
    pack["coverage"][name] = dict(scenario="normal", kind="check", target=name,
                                  required=True, intent="expected", reason="Declared active screen")


def build(window=("12", "12"), *, chip=False, stress=False, driver=False, edit=None):
    snapshot, physical, dependencies = source_chain() if chip else evm_module_pair()
    data, topology = plain(snapshot.data), plain(physical.data)
    pack = dict(schema_version=1, rules={}, checks={}, coverage={})
    if chip:
        screen(pack, data, dependencies, "buck", "power", "power.abs" if stress else "power.vin",
               window, kind="signed" if stress else "absolute",
               rating="absolute_maximum" if stress else "recommended")
    else:
        screen(pack, data, dependencies, "buck", "buck", "buck.limit", window)
        if driver:
            screen(pack, data, dependencies, "driver", "driver", "driver.limit", window, prop="VM")
    if edit:
        edit(pack, data, topology, dependencies)
    snapshot = RegistrySnapshot.from_data(data)
    topology["registry_digest"] = snapshot.digest
    physical = ComponentGraph.from_data(snapshot, topology)
    dependencies.update(registry_digest=snapshot.digest, component_graph_digest=physical.digest)
    graph = DependencyGraph.from_data(snapshot, physical, dependencies)
    adapters = SOURCE_CHAIN_ADAPTERS if chip else EVM_ADAPTERS
    return graph, {key: standard_adapter(snapshot, key, op, roles)
                   for key, (op, roles) in adapters.items()}, pack


def run(fixture):
    graph, adapters, pack = fixture
    return run_checks(graph, "normal", adapters, pack)


def raw(report, check="buck"):
    return report.semantic["checks"][check]


def note(report, *, target="buck", target_kind="check", kind="exception"):
    row = raw(report, target) if target_kind == "check" else report.semantic["coverage"]["manifest"][target]
    record = dict(id="audit.review", target_kind=target_kind, target=target, subject_digest=row["digest"],
                  scenario="normal", revision=1, kind=kind, author="audit.author",
                  reason="Fixture disposition for this exact scope", expires="2026-12-30T12:00:00Z")
    subject = digest("ev1-b5-review-subject-v1", record)
    record["reviews"] = [
        dict(role=role_name, reviewer="audit." + role_name, note_digest=subject, decision="approve", at=at)
        for role_name, at in (("reviewer", BEFORE), ("overseer", NOW))
    ]
    return record


def obligation_edit(*, owner="buck", target="buck", revision=3, map_limit=True):
    def edit(pack, data, topology, dependencies):
        input_role = role("V", "input")
        data["definitions"]["inv.audit"] = dict(kind="invariant", revision=3, author="audit.design",
            description="Supply envelope", roles={"operating": input_role, "rating": input_role},
            relationships=[], invariants=[])
        data["definitions"]["type.audit"] = dict(kind="component_type", revision=1, author="audit.design",
            description="External assembly interface", roles={"rating": input_role},
            relationships=["input_power"], invariants=["inv.audit"])
        component = data["components"][owner]
        component["definition"] = dict(id="type.audit", revision=1)
        state = component["states"]["normal"]
        state["bindings"]["rating"] = "q.buck.vin" if owner == "buck" else "q.drv.vm"
        state["obligations"]["invariants"]["inv.audit"] = dict(revision=3, status="bound", target_id=target)
        state["obligations"]["relationships"]["input_power"] = dict(
            revision=1, status="bound", target_id=owner + ".power")
        roles = {"demand": "operating"}
        if map_limit:
            roles["limit"] = "rating"
        pack["rules"]["buck"]["invariant"] = dict(id="inv.audit", revision=revision, roles=roles)
    return edit


class IndependentB5(unittest.TestCase):
    def test_shared_reference_modules(self):
        for window, expected in (
            (("8", "28"), ("PASS", "INCLUSION_PROVED")),
            (("7", "8"), ("UNKNOWN", "POSSIBLE_VIOLATION")),
            (("6", "7"), ("FAIL", "VIOLATION_PROVED")),
        ):
            with self.subTest(window=window):
                report = run(build(window, driver=True))
                self.assertEqual((raw(report)["status"], raw(report)["diagnostic"]), expected)
                self.assertEqual(raw(report, "driver")["status"], "PASS")
                self.assertEqual(raw(report, "driver")["inputs"]["driver.limit"]["document"]["sha256"], DRIVER_HASH)
                self.assertEqual(raw(report)["inputs"]["buck.limit"]["document"]["sha256"], BUCK_HASH)
                self.assertIn("PHYSICAL_DECLARATION_INCOMPLETE", report.semantic["blockers"])
                self.assertEqual(report.semantic["qualification"], "not_evaluated")

    def test_ic_board_and_stress_classes(self):
        for voltage, chip, stress, expected in (
            ("6", True, False, "PASS"), ("6", False, False, "FAIL"),
            ("29", True, False, "FAIL"), ("29", True, True, "PASS"),
        ):
            with self.subTest(voltage=voltage, chip=chip, stress=stress):
                report = run(build((voltage, voltage), chip=chip, stress=stress))
                self.assertEqual(raw(report)["status"], expected)
                self.assertEqual(report.semantic["qualification"], "not_evaluated")
        graph, adapters, pack = build(chip=True, stress=True)
        pack["rules"]["buck"]["rating"] = "recommended"
        self.assertEqual(raw(run((graph, adapters, pack)))["diagnostic"], "LIMIT_SEMANTICS_MISMATCH")

    def test_control_supply_and_motion_on_distinct_rails(self):
        for supply, expected in (("3.3", "PASS"), ("6", "FAIL")):
            with self.subTest(supply=supply):
                def edit(pack, data, topology, dependencies):
                    screen(pack, data, dependencies, "motion", "motor", "motor.vm", ("24", "24"), prop="VM")
                    screen(pack, data, dependencies, "logic", "embedded", "embedded.vdd",
                           (supply, supply), prop="VDD")
                report = run(build(("24", "24"), chip=True, edit=edit))
                self.assertEqual([raw(report, name)["status"] for name in ("motion", "buck", "logic")],
                                 ["PASS", "PASS", expected])
                evidence = raw(report, "logic")["inputs"]["embedded.vdd"]
                self.assertEqual(evidence["document"]["revision"], "SBAS444E")
                self.assertIn("Power supply", evidence["assertion"]["locator"])
                self.assertEqual(report.semantic["qualification"], "not_evaluated")

    def test_strict_lower_equality_and_cross_component_evidence(self):
        graph, adapters, pack = build(("8", "8"), driver=True)
        self.assertEqual(raw(run((graph, adapters, pack)))["status"], "PASS")
        pack["rules"]["buck"]["equality"] = "strict"
        self.assertEqual(raw(run((graph, adapters, pack)))["status"], "FAIL")
        pack["checks"]["buck"]["limits"] = ["driver.limit"]
        self.assertEqual(raw(run((graph, adapters, pack)))["diagnostic"], "INPUT_TYPE_OR_SCOPE")

    def test_synthetic_threshold_uses_both_adverse_bounds(self):
        def alter(amps):
            def edit(pack, data, topology, dependencies):
                # Replace the fixture assertion with an explicitly synthetic interval.
                fact = data["facts"]["drv.continuous"]
                doc = deepcopy(data["documents"][fact["document_id"]])
                doc.update(identity="Synthetic manufacturer-shaped threshold fixture",
                           revision="mock", sha256="a" * 64, limitations="Synthetic test data only")
                data["documents"]["audit.threshold"] = doc
                fact.update(document_id="audit.threshold", original_text="Synthetic [1.6,1.8] A",
                            locator="Synthetic row", conditions="Synthetic comparison only")
                data["quantities"]["q.drv.continuous"] = q("A", "1.6", "1.8", key="synthetic",
                    source={"type": "fact", "id": "drv.continuous"})
                approve(data, "drv.continuous")
                rebind(data)
                screen(pack, data, dependencies, "amperes", "driver", "driver.continuous", (amps, amps),
                       unit="A", predicate="at_most", prop="channel_continuous_max")
            return edit
        for amps, expected in (("1.6", "PASS"), ("1.7", "UNKNOWN"), ("1.9", "FAIL")):
            with self.subTest(amps=amps):
                self.assertEqual(raw(run(build(edit=alter(amps))), "amperes")["status"], expected)

    def test_exact_obligation_identity(self):
        for controls, expected in (
            ({}, "bound"), ({"owner": "driver"}, "check_owner_mismatch"),
            ({"target": "absent"}, "missing_check"), ({"revision": 2}, "invariant_definition_mismatch"),
            ({"map_limit": False}, "invariant_role_mismatch"),
        ):
            with self.subTest(controls=controls):
                report = run(build(edit=obligation_edit(**controls)))
                row, = [item for item in report.semantic["coverage"]["obligations"]
                        if item["category"] == "invariants"]
                self.assertEqual(row["status"], expected)
                self.assertEqual(raw(report)["status"], "PASS")
                self.assertEqual("UPSTREAM_REQUIRED_GAP" in report.semantic["blockers"], expected != "bound")

    def test_bound_relationship_must_compute(self):
        graph, adapters, pack = build(edit=obligation_edit())
        del adapters["input_power"]
        report = run((graph, adapters, pack))
        row, = [item for item in report.semantic["coverage"]["obligations"]
                if item["category"] == "relationships"]
        self.assertEqual(row["status"], "relationship_not_computed")
        self.assertNotEqual(row["relation_status"], "computed")
        self.assertIn("buck.input.p", report.semantic["coverage"]["missing_outputs"])
        self.assertEqual(raw(report)["status"], "PASS")
        self.assertEqual(report.semantic["gate"], "BLOCKED")

    def test_computed_exploratory_envelope_never_verifies_requirement(self):
        graph, adapters, pack = build()
        pack["checks"]["buck"]["demand"] = "buck.input.v"
        report = run((graph, adapters, pack))
        self.assertEqual(report.semantic["propagation"]["relations"]["buck.allocate"], "computed")
        self.assertEqual(raw(report)["status"], "ERROR")
        self.assertEqual(raw(report)["diagnostic"], "WRONG_REQUIREMENT_BINDING")
        self.assertEqual(report.semantic["gate"], "BLOCKED")
        del pack["checks"]["buck"]["requirement"]
        exploratory = raw(run((graph, adapters, pack)))
        self.assertEqual(exploratory["status"], "UNKNOWN")
        self.assertEqual(exploratory["diagnostic"], "UNREVIEWED_DEMAND")

    def test_false_guard_and_stub_overlay(self):
        def edit(pack, data, topology, dependencies):
            data["quantities"]["q.enabled"] = q("1", "0", "0", key="enabled")
            data["scenarios"]["normal"]["condition_ids"].append("q.enabled")
            leaf(dependencies, "enabled", "q.enabled", "1")
            rebind(data)
            pack["checks"]["buck"]["guard"] = dict(value="enabled", equals=1)
            pack["coverage"]["intentional"] = dict(
                scenario="normal", kind="output", target="spare", required=True,
                intent="stub", reason="Intentional future scope")
        report = run(build(edit=edit))
        before = report.json()
        self.assertEqual(raw(report)["status"], "N/A")
        self.assertEqual(report.semantic["gate"], "BLOCKED")
        for record in (note(report, kind="not_applicable"),
                       note(report, target="intentional", target_kind="coverage", kind="stub")):
            self.assertEqual(review_dispositions(report, [record], as_of=NOW)["audit.review"]["status"],
                             "APPROVED")
        self.assertEqual(report.json(), before)

    def test_missing_evidence_routes_to_existing_request(self):
        def edit(pack, data, topology, dependencies):
            data["scenarios"]["normal"]["condition_ids"].append("q.pending.mode")
            data["quantities"]["q.pending.mode"] = q("1", None, None, key="pending",
                source={"type": "request", "id": "r.pending"})
            data["information_requests"]["r.pending"] = dict(
                question="What mode applies?", owner="audit.design", severity="material",
                status="open", quantity_ids=["q.pending.mode"], blocked_ids=["buck"],
                dedupe_key="audit.mode")
            leaf(dependencies, "pending.mode", "q.pending.mode", "1")
            rebind(data)
        graph, adapters, pack = build(edit=edit)
        report = run((graph, adapters, pack))
        self.assertEqual(raw(report)["diagnostic"], "LIMIT_EVIDENCE_UNAVAILABLE")
        self.assertEqual(report.semantic["gate"], "BLOCKED")
        gap, = report_requests(graph, report)
        self.assertEqual(gap["key"], "audit.mode")
        self.assertEqual(gap["initial_state"], "request_needed")
        self.assertIn(["check", "buck"], gap["blocked_paths"])

    def test_replaced_report_cannot_approve_a_different_verdict(self):
        report = run(build())
        record = note(report)
        self.assertEqual(raw(report)["status"], "PASS")
        self.assertEqual(review_dispositions(report, [record], as_of=NOW)["audit.review"]["status"],
                         "INELIGIBLE")
        altered = plain(report.semantic)
        altered["checks"]["buck"]["status"] = "FAIL"
        altered["checks"]["buck"]["diagnostic"] = "VIOLATION_PROVED"
        try:
            counterfeit = replace(report, semantic=altered)
            result = review_dispositions(counterfeit, [record], as_of=NOW)
        except (ValueError, TypeError):
            return  # Reject tampering at construction or at the operation boundary.
        self.assertNotEqual(result["audit.review"]["status"], "APPROVED")

    def test_coverage_gaps_have_operational_paths(self):
        def edit(pack, data, topology, dependencies):
            del pack["checks"]["buck"]
            pack["coverage"]["expected.extra"] = dict(
                scenario="normal", kind="check", target="absent.extra", required=True,
                intent="expected", reason="Unfilled active manifest entry")
            data["scenarios"]["normal"]["condition_ids"].append("q.optional.mode")
            data["quantities"]["q.optional.mode"] = q("1", "0", "0", key="unused")
            rebind(data)
        graph, _, pack = build(edit=edit)
        report = run_checks(graph, "normal", {}, pack)
        coverage = report.semantic["coverage"]
        self.assertEqual(coverage["requirements"]["buck"]["status"], "UNCHECKED_REQUIREMENT")
        self.assertIn(("q.optional.mode", None), coverage["unconsumed_state_inputs"])
        self.assertIn("buck.input.p", coverage["missing_outputs"])
        self.assertEqual(coverage["manifest"]["buck"]["status"], "MISSING_CHECK")
        self.assertEqual(report.semantic["gate"], "BLOCKED")
        paths = [tuple(path) for item in report_requests(graph, report) for path in item["blocked_paths"]]
        for missing in ("buck", "q.optional.mode", "buck.input.p", "expected.extra"):
            with self.subTest(missing=missing):
                self.assertTrue(any(missing in path for path in paths), paths)

    def test_canonical_and_stale_review(self):
        window = ("6", "6")
        fixture = build(window, driver=True)
        original = run(fixture)
        record = note(original)
        self.assertEqual(review_dispositions(original, [record], as_of=NOW)["audit.review"]["status"],
                         "APPROVED")
        self.assertEqual(raw(original)["status"], "FAIL")
        self.assertEqual(original.semantic["gate"], "BLOCKED")
        for namespace in ("rules", "checks", "coverage"):
            fixture[2][namespace] = dict(reversed(list(fixture[2][namespace].items())))
        repeated = run(fixture)
        self.assertEqual((repeated.json(), repeated.digest), (original.json(), original.digest))

        def source_edit(pack, data, topology, dependencies):
            data["documents"]["buck.evm"]["limitations"] += " Scope comment changed."
            rebind(data)

        def topology_edit(pack, data, topology, dependencies):
            topology["nets"]["switched_rail"] = topology["nets"].pop("rail")

        for edit in (source_edit, topology_edit):
            with self.subTest(edit=edit.__name__):
                changed = run(build(window, driver=True, edit=edit))
                self.assertEqual(raw(changed)["status"], "FAIL")
                self.assertNotEqual(changed.digest, original.digest)
                self.assertEqual(review_dispositions(changed, [record], as_of=NOW)["audit.review"]["status"],
                                 "STALE")

    def test_request_replay_time_boundary_and_metadata(self):
        request = dict(key="owner.input", question="Confirm rating", owner="audit.design",
                       severity="material", contact="fixture contact", component="buck", source="Guide",
                       blocked_paths=[["check", "buck"]], origin="fixture.1",
                       initial_state="request_needed", resolution=None)
        second = dict(request, origin="fixture.2", blocked_paths=[["quantity", "q.limit"]])
        key = request_id(request["key"])
        sent = dict(id="sent", request=key, kind="sent", at="2026-12-26T12:00:00Z",
                    actor="audit.design", note="Fixture send")
        queue = request_queue([second, request], [sent, sent], as_of=BEFORE)
        item = queue["requests"][key]
        self.assertEqual(len(queue["events"]), 1)
        self.assertEqual(item["blocked_paths"], (("check", "buck"), ("quantity", "q.limit")))
        self.assertEqual(item["follow_up_at"], NOW)
        self.assertFalse(item["follow_up_due"])
        self.assertTrue(request_queue([request], [sent], as_of=NOW)["requests"][key]["follow_up_due"])
        early = dict(sent, id="early", kind="follow_up", at=BEFORE)
        with self.assertRaisesRegex(ValueError, "FOLLOW_UP_NOT_DUE"):
            request_queue([request], [sent, early], as_of=NOW)
        with self.assertRaisesRegex(ValueError, "EVENT_ID_CONFLICT"):
            request_queue([request], [sent, dict(sent, note="Different record")], as_of=NOW)
        with self.assertRaisesRegex(ValueError, "REQUEST_TRANSITION"):
            request_queue([request], [sent, dict(sent, id="another.send")], as_of=NOW)
        reply = dict(sent, id="reply", kind="reply", at=NOW)
        item = request_queue([request], [sent, reply, reply], as_of=NOW)["requests"][key]
        self.assertEqual((item["state"], item["replied_at"], item["follow_up_due"]), ("replied", NOW, False))
