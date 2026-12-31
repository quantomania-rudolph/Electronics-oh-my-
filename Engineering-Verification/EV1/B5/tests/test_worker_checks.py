"""B5 worker contract regressions; separate independent verification pending."""
from copy import deepcopy
import unittest

from b2_fixtures import rebind
from b3_fixtures import base, leaf, mk, role, source_chain
from b4_fixtures import EVM_ADAPTERS, SOURCE_CHAIN_ADAPTERS, evm_module_pair
from checks import _compare, plain, run_checks
from component_graph import ComponentGraph
from dependency_graph import DependencyGraph
from fixtures import approve, locks_for, q, requirement
from operations import report_requests, request_id, request_queue
from propagation import Interval, standard_adapter
from registry import RegistrySnapshot


def assembled(lo="6", hi=None, *, chip=False, stress=False, guard=None, edit=None):
    snapshot, physical, dependency = source_chain() if chip else evm_module_pair()
    data = plain(snapshot.data)
    physical_data = plain(physical.data)
    component = "power" if chip else "buck"
    rating = ("power.abs" if stress else "power.vin") if chip else "buck.limit"
    kind = "signed" if stress else "absolute"
    data["quantities"]["q.design"] = q("V", lo, hi or lo, kind=kind, key="design")
    req = requirement("q.design", {"level": "component", "id": component})
    req.update(severity="material", source="Synthetic design requirement, worker fixture")
    data["requirements"]["vin_requirement"] = req
    leaf(dependency, "demand", "q.design", kind=kind, component=component)
    if guard is not None:
        if guard == "unknown":
            qty = q("1", "0", "1", key="flag")
        else:
            qty = q("1", str(guard), str(guard), key="flag")
        data["quantities"]["q.flag"] = qty
        data["scenarios"]["normal"]["condition_ids"].append("q.flag")
        leaf(dependency, "flag", "q.flag", "1")
        rebind(data)
    if edit:
        edit(data, physical_data, dependency)
    snapshot = RegistrySnapshot.from_data(data)
    physical_data["registry_digest"] = snapshot.digest
    physical = ComponentGraph.from_data(snapshot, physical_data)
    dependency.update(registry_digest=snapshot.digest, component_graph_digest=physical.digest)
    graph = DependencyGraph.from_data(snapshot, physical, dependency)
    preset = SOURCE_CHAIN_ADAPTERS if chip else EVM_ADAPTERS
    adapters = {rid: standard_adapter(snapshot, rid, key, roles) for rid, (key, roles) in preset.items()}
    pack = {"schema_version": 1, "rules": {"vin": {
        "revision": 1, "unit": "V", "kind": kind, "predicate": "within", "equality": "inclusive",
        "overlap": "unknown", "rating": "absolute_maximum" if stress else "recommended", "property": "VIN",
        "severity": "material", "source": "Manufacturer voltage-window comparison", "rationale": "Explicit exact envelope",
    }}, "checks": {"voltage": {"rule": "vin", "revision": 1, "scenario": "normal",
                               "component": component, "demand": "demand", "limits": [rating],
                               "requirement": "vin_requirement"}},
        "coverage": {"vin_expected": {"scenario": "normal", "kind": "check", "target": "voltage",
                                      "intent": "expected", "required": True, "reason": "Active design VIN"}}}
    if guard is not None:
        pack["checks"]["voltage"]["guard"] = {"value": "flag", "equals": 1}
    return graph, adapters, pack


def run(fixture):
    graph, adapters, pack = fixture
    return run_checks(graph, "normal", adapters, pack)


def verdict(report):
    raw = report.semantic["checks"]["voltage"]
    return raw["status"], raw["diagnostic"]


class WorkerChecks(unittest.TestCase):
    def test_board_inside(self):
        report = run(assembled("18", "24"))
        self.assertEqual(verdict(report), ("PASS", "INCLUSION_PROVED"))
        self.assertEqual(report.semantic["blockers"], ("PHYSICAL_DECLARATION_INCOMPLETE",))
        self.assertEqual(report.semantic["qualification"], "not_evaluated")
        evidence = report.semantic["checks"]["voltage"]["inputs"]["buck.limit"]
        self.assertEqual(evidence["document"]["revision"], "SLVUAP9B")
        self.assertEqual(evidence["document"]["sha256"],
                         "6b899344dda01d5cc4ddc729b98d11525e66b849a8dd6a6c50e2544a547ce18e")
        self.assertIn("Table 1-1", evidence["assertion"]["locator"])

    def test_six_volts_chip_pass_board_fail(self):
        self.assertEqual(verdict(run(assembled("6", chip=True)))[0], "PASS")
        self.assertEqual(verdict(run(assembled("6"))), ("FAIL", "VIOLATION_PROVED"))

    def test_29v_recommended_fail_stress_screen_pass(self):
        self.assertEqual(verdict(run(assembled("29", chip=True))), ("FAIL", "VIOLATION_PROVED"))
        self.assertEqual(verdict(run(assembled("29", chip=True, stress=True)))[0], "PASS")
        fixture = assembled("29", chip=True, stress=True)
        fixture[2]["rules"]["vin"]["rating"] = "recommended"
        self.assertEqual(verdict(run(fixture)), ("UNKNOWN", "LIMIT_SEMANTICS_MISMATCH"))

    def test_equality_edges_and_overlap(self):
        self.assertEqual(verdict(run(assembled("8", "28")))[0], "PASS")
        fixture = assembled("28")
        fixture[2]["rules"]["vin"]["equality"] = "strict"
        self.assertEqual(verdict(run(fixture)), ("FAIL", "VIOLATION_PROVED"))
        fixture = assembled("25", "29")
        self.assertEqual(verdict(run(fixture)), ("UNKNOWN", "POSSIBLE_VIOLATION"))
        fixture[2]["rules"]["vin"]["overlap"] = "conservative_fail"
        self.assertEqual(verdict(run(fixture)), ("FAIL", "CONSERVATIVE_ENVELOPE_FAILURE"))

    def test_adverse_one_sided_bounds(self):
        for demand, limit, predicate, expected in (
                (("4","6"), ("5","9"), "at_most", "UNKNOWN"),
                (("0","5"), ("5","9"), "at_most", "PASS"),
                (("9","10"), ("5","9"), "at_least", "PASS"),
                (("8","10"), ("5","9"), "at_least", "UNKNOWN"),
                (("0","4"), ("5","9"), "at_least", "FAIL"),
                (("1","3"), ("2","2"), "within", "UNKNOWN")):
            with self.subTest(predicate=predicate, demand=demand, limit=limit):
                raw, _ = _compare(Interval(*demand), Interval(*limit), predicate, "inclusive", "unknown")
                self.assertEqual(raw, expected)

    def test_distinct_guard_states(self):
        for guard, expected in ((1, ("PASS", "INCLUSION_PROVED")), (0, ("N/A", "APPLICABILITY_FALSE")),
                                ("unknown", ("UNKNOWN", "APPLICABILITY_UNKNOWN"))):
            with self.subTest(guard=guard):
                report = run(assembled("12", guard=guard))
                self.assertEqual(verdict(report), expected)
                self.assertEqual("UNRESOLVED_CHECK" in report.semantic["blockers"], guard != 1)

    def test_wrong_scoped_limit_is_error(self):
        fixture = assembled("12")
        fixture[2]["checks"]["voltage"]["limits"] = ["driver.limit"]
        self.assertEqual(verdict(run(fixture)), ("ERROR", "INPUT_TYPE_OR_SCOPE"))

    def test_conflicting_admitted_limits_block(self):
        def conflict(data, physical, dependency):
            first = data["facts"]["buck.vin"]
            document = deepcopy(data["documents"][first["document_id"]])
            document.update(identity="Synthetic conflicting limits fixture", revision="mock-edit",
                            sha256="a"*64, limitations="Synthetic alternate assertion; no PDF claimed.")
            data["documents"]["conflict.doc"] = document
            fact = deepcopy(first)
            fact.update(document_id="conflict.doc", quantity_id="q.conflict",
                        original_text="Synthetic conflicting VIN statement, 9–27 V")
            data["facts"]["conflict.fact"] = fact
            data["quantities"]["q.conflict"] = q("V", "9", "27", key="conflict",
                                                  source={"type": "fact", "id": "conflict.fact"})
            approve(data, "conflict.fact")
            buck = data["components"]["buck"]
            buck["locks"] = locks_for(data, ["buck.vin", "conflict.fact"])
            buck["states"]["normal"]["fact_ids"].append("conflict.fact")
            buck["states"]["normal"]["quantity_ids"].append("q.conflict")
            leaf(dependency, "conflict.limit", "q.conflict", component="buck")
        fixture = assembled("12", edit=conflict)
        first_report = run(fixture)
        self.assertEqual(verdict(first_report), ("CONFLICT", "CONTRADICTORY_LIMITS"))
        self.assertIn("conflict.fact", first_report.semantic["checks"]["voltage"]["unbound_evidence"])
        fixture[2]["checks"]["voltage"]["limits"].append("conflict.limit")
        self.assertEqual(verdict(run(fixture)), ("CONFLICT", "CONTRADICTORY_LIMITS"))

    def test_unavailable_evidence_context_blocks_pass(self):
        def missing_context(data, _physical, dependency):
            data["scenarios"]["normal"]["condition_ids"].append("q.missing")
            data["quantities"]["q.missing"] = q("1", None, None, key="missing",
                                                   source={"type":"request", "id":"fixture.req"})
            data["information_requests"]["fixture.req"] = dict(
                question="What is the applicable mode?", owner="fixture.author", severity="material",
                status="open", quantity_ids=["q.missing"], blocked_ids=["buck"], dedupe_key="buck.mode")
            rebind(data)
            leaf(dependency, "missing.mode", "q.missing", "1")
        report = run(assembled("12", edit=missing_context))
        self.assertEqual(verdict(report), ("UNKNOWN", "LIMIT_EVIDENCE_UNAVAILABLE"))
        from operations import report_requests
        graph, _, _ = assembled("12", edit=missing_context)
        spec, = report_requests(graph, report)
        self.assertEqual(spec["key"], "buck.mode")
        self.assertIn(["check", "voltage"], spec["blocked_paths"])
        self.assertIn(["input", "normal", "q.missing"], spec["blocked_paths"])
        self.assertIn(["output", "normal", "common.limit"], spec["blocked_paths"])

    def test_absent_binding_and_exploratory_demand_stay_unknown(self):
        fixture = assembled("12")
        del fixture[2]["checks"]["voltage"]["requirement"]
        self.assertEqual(verdict(run(fixture)), ("UNKNOWN", "UNREVIEWED_DEMAND"))
        fixture[2]["checks"]["voltage"]["limits"] = []
        self.assertEqual(verdict(run(fixture)), ("UNKNOWN", "MISSING_BINDING"))

    def test_removed_check_and_missing_required_output(self):
        fixture = assembled("12")
        fixture[2]["checks"].clear()
        report = run(fixture)
        self.assertIn("NO_REQUIRED_PASS", report.semantic["blockers"])
        self.assertEqual(report.semantic["coverage"]["requirements"]["vin_requirement"]["status"],
                         "UNCHECKED_REQUIREMENT")
        graph, _, pack = assembled("12")
        report = run_checks(graph, "normal", {}, pack)
        self.assertEqual(verdict(report)[0], "PASS")
        self.assertIn("UPSTREAM_REQUIRED_GAP", report.semantic["blockers"])

    def test_empty_scope_and_empty_coverage(self):
        fixture = assembled("12")
        fixture[2]["coverage"].clear()
        self.assertIn("NO_REQUIRED_PASS", run(fixture).semantic["blockers"])
        data = base(components=())
        snapshot, physical, dependency = mk(data)
        report = run_checks(DependencyGraph.from_data(snapshot, physical, dependency), "normal", {},
                            {"schema_version": 1, "rules": {}, "checks": {}, "coverage": {}})
        self.assertIn("EMPTY_SCOPE", report.semantic["blockers"])
        self.assertEqual(report.semantic["gate"], "BLOCKED")

    def test_declared_positive_gate_is_reachable(self):
        def documentary_scope(data, physical, dependency):
            data["scenarios"]["normal"]["component_ids"] = ["buck"]
            data["components"] = {"buck": data["components"]["buck"]}
            physical["port_inventory"] = {"buck": physical["port_inventory"]["buck"]}
            # A limited inventory with one optional, unattached documentary terminal.
            physical["ports"] = {"buck.J1.GND": dict(physical["ports"]["buck.J1.GND"], required=False)}
            physical["nets"] = {}
            physical["part_classes"] = {}
            physical["subsystems"] = {}
            dependency["values"] = {key: dependency["values"][key] for key in ("demand", "buck.limit")}
            dependency["relations"] = {}
            dependency["required_outputs"] = {}
            rebind(data)
        report = run(assembled("12", edit=documentary_scope))
        self.assertEqual(report.semantic["gate"], "DECLARED_CHECKS_SATISFIED")
        self.assertEqual(report.semantic["qualification"], "not_evaluated")

    def test_canonical_report_and_immutable_raw(self):
        fixture = assembled("12")
        first = run(fixture)
        fixture[2]["rules"]["vin"] = dict(reversed(list(fixture[2]["rules"]["vin"].items())))
        second = run(fixture)
        self.assertEqual((first.digest, first.json()), (second.digest, second.json()))
        with self.assertRaises(TypeError):
            first.semantic["checks"]["voltage"]["status"] = "FAIL"

class WorkerObligations(unittest.TestCase):
    @staticmethod
    def fixture(*, owner="buck", requirement_owner="vin_requirement", relationship=None,
                blocked=False, limit_kind="absolute", evidence=True):
        def edit(data, physical, dependency):
            definitions = data["definitions"]
            input_role = role("V", "input")
            definitions["inv.vin"] = dict(kind="invariant", revision=2, author="fixture.author",
                description="Required voltage check", roles={
                    "operating": input_role, "rating": role("V", "input", kind=limit_kind)},
                relationships=[], invariants=[])
            definitions["type.screen"] = dict(kind="component_type", revision=1, author="fixture.author",
                description="Typed test assembly", roles={"rating": input_role},
                relationships=["identity"] if relationship is not None else ["input_power"],
                invariants=["inv.vin"])
            definitions["type.requirement"] = dict(definitions["type.screen"], kind="requirement_type",
                relationships=["identity"])
            target = "req.binding" if blocked else "voltage"
            declaration = dict(revision=2, status="blocked" if blocked else "bound", target_id=target)
            if owner:
                component = data["components"][owner]
                component["definition"] = dict(id="type.screen", revision=1)
                state = component["states"]["normal"]
                state["bindings"]["rating"] = "q.buck.vin" if owner == "buck" else "q.drv.vm"
                relation_name = "identity" if relationship is not None else "input_power"
                state["obligations"]["relationships"][relation_name] = dict(
                    revision=1, status="bound", target_id=relationship or owner+".power")
                state["obligations"]["invariants"]["inv.vin"] = declaration
            if requirement_owner:
                req = data["requirements"]["vin_requirement"]
                if requirement_owner != "vin_requirement":
                    req = deepcopy(req)
                    data["requirements"][requirement_owner] = req
                req["definition"] = dict(id="type.requirement", revision=1)
                req["obligations"]["invariants"]["inv.vin"] = declaration
                req["obligations"]["relationships"]["identity"] = dict(
                    revision=1, status="blocked" if blocked else "bound",
                    target_id="req.binding" if blocked else "buck.allocate")
                if not blocked:
                    dependency["relations"]["buck.allocate"]["bindings"]["i"] = "demand"
            if blocked or not evidence:
                data["information_requests"]["req.binding"] = dict(
                    question="Confirm the missing obligation binding", owner="fixture.author",
                    severity="critical", status="open", quantity_ids=["q.binding"], blocked_ids=["buck"],
                    dedupe_key="binding.fixture", component_id="buck")
                data["quantities"]["q.binding"] = q("V", None, None, key="binding",
                    source={"type": "request", "id": "req.binding"})
            if not evidence:
                data["scenarios"]["normal"]["condition_ids"].append("q.binding")
                rebind(data)
                leaf(dependency, "missing.condition", "q.binding")
        fixture = assembled("12", edit=edit)
        fixture[2]["rules"]["vin"]["invariant"] = dict(
            id="inv.vin", revision=2, roles={"demand": "operating", "limit": "rating"})
        return fixture

    def obligations(self, report, category, kind=None):
        return {item["owner"]: item for item in report.semantic["coverage"]["obligations"]
                if item["category"] == category and (kind is None or item["kind"] == kind)}

    def test_exact_component_and_requirement_obligations(self):
        report = run(self.fixture())
        self.assertEqual(verdict(report)[0], "PASS")
        obligations = self.obligations(report, "invariants")
        self.assertEqual({key: item["status"] for key, item in obligations.items()},
                         {"buck": "bound", "vin_requirement": "bound"})
        relation = self.obligations(report, "relationships")["buck"]
        self.assertEqual((relation["status"], relation["relation_status"]), ("bound", "computed"))

    def test_omitted_target_and_missing_definition_cannot_disappear(self):
        fixture = self.fixture(requirement_owner=None)
        del fixture[2]["rules"]["vin"]["invariant"]
        result = run(fixture)
        self.assertEqual(verdict(result)[0], "PASS")
        self.assertEqual(self.obligations(result, "invariants")["buck"]["status"],
                         "invariant_definition_mismatch")
        self.assertIn("UPSTREAM_REQUIRED_GAP", result.semantic["blockers"])
        fixture[2]["checks"].clear()
        self.assertEqual(self.obligations(run(fixture), "invariants")["buck"]["status"], "missing_check")

    def test_wrong_owner_cannot_discharge_obligation(self):
        report = run(self.fixture(owner="driver", requirement_owner="other_requirement"))
        self.assertEqual(verdict(report)[0], "PASS")
        obligations = self.obligations(report, "invariants")
        self.assertEqual(obligations["driver"]["status"], "check_owner_mismatch")
        self.assertEqual(obligations["other_requirement"]["status"], "check_owner_or_scope_mismatch")

    def test_definition_revision_and_role_mutations(self):
        for field, replacement, status in (
            ("id", "inv.other", "invariant_definition_mismatch"),
            ("revision", 1, "invariant_definition_mismatch"),
            ("roles", {"demand": "operating", "limit": "operating"}, "invariant_role_mismatch"),
            ("roles", {"demand": "other", "limit": "rating"}, "invariant_role_mismatch"),
        ):
            with self.subTest(field=field, replacement=replacement):
                fixture = self.fixture(requirement_owner=None)
                fixture[2]["rules"]["vin"]["invariant"][field] = replacement
                result = run(fixture)
                self.assertEqual(verdict(result)[0], "PASS")
                self.assertEqual(self.obligations(result, "invariants")["buck"]["status"], status)
        result = run(self.fixture(requirement_owner=None, limit_kind="signed"))
        self.assertEqual(self.obligations(result, "invariants")["buck"]["status"],
                         "invariant_role_type_mismatch")

    def test_correct_binding_without_admitted_evidence_is_unresolved(self):
        fixture = self.fixture(requirement_owner=None, evidence=False)
        result = run(fixture)
        self.assertEqual(verdict(result)[0], "UNKNOWN")
        self.assertEqual(self.obligations(result, "invariants")["buck"]["status"], "check_unknown")
        queue = request_queue(report_requests(fixture[0], result), [], as_of="2026-12-29T12:00:00Z")
        self.assertIn(("obligation", "normal", "component", "buck", "invariants", "inv.vin"),
                      queue["requests"][request_id("binding.fixture")]["blocked_paths"])

    def test_relationship_binding_requires_computation(self):
        graph, adapters, pack = self.fixture(requirement_owner=None, relationship="buck.allocate")
        adapters.pop("identity")
        result = run_checks(graph, "normal", adapters, pack)
        self.assertEqual(verdict(result)[0], "PASS")
        obligation = self.obligations(result, "relationships")["buck"]
        self.assertEqual(obligation["status"], "relationship_not_computed")
        self.assertIn("UPSTREAM_REQUIRED_GAP", result.semantic["blockers"])

    def test_explicit_blockers_join_existing_request_paths(self):
        fixture = self.fixture(blocked=True)
        report = run(fixture)
        queue = request_queue(report_requests(fixture[0], report), [], as_of="2026-12-29T12:00:00Z")
        item = queue["requests"][request_id("binding.fixture")]
        self.assertIn(("obligation", "normal", "component", "buck", "invariants", "inv.vin"),
                      item["blocked_paths"])
        self.assertIn(("obligation", "normal", "requirement", "vin_requirement",
                       "relationships", "identity"), item["blocked_paths"])
