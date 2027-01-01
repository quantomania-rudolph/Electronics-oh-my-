"""B5 contract spike: declarative checks over the accepted B1–B4 pipeline."""
from collections.abc import Mapping
from dataclasses import dataclass, field
from hashlib import sha256
import json

from component_graph import _choice, _detached, _freeze, _id, _members, _need, _records, _ref, _shape, _text
from dependency_graph import DependencyGraph, KINDS, _scope_members
from propagation import DomainError, Interval, _source_context, propagate
from registry import UNIT_DIMENSIONS, quantity_bounds

SEVERITIES = ("critical", "material", "advisory")
OPERATIONS = ("within", "at_most", "at_least")


def plain(value):
    """Convert B4 exact intervals and frozen B5 records to JSON data."""
    if isinstance(value, Mapping):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    if type(value) is Interval:
        return [str(value.lo), str(value.hi)]
    return value


def canonical_json(value):
    return json.dumps(plain(value), ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                      allow_nan=False)


def digest(domain, value):
    return sha256(canonical_json([domain, value]).encode("ascii")).hexdigest()


def revision(value, at):
    _need(type(value) is int and 0 < value <= 2**31 - 1, "REVISION", at)


def _validate(graph, data):
    _shape(data, ("schema_version", "rules", "checks", "coverage"), (), "pack")
    _need(type(data["schema_version"]) is int and data["schema_version"] == 1, "SCHEMA_VERSION", "pack")
    for key in ("rules", "checks", "coverage"):
        _records(data[key], key)
    rules, checks, coverage = (data[key] for key in ("rules", "checks", "coverage"))
    registry = graph.registry.data
    scenarios = registry["scenarios"]
    for rid, rule in rules.items():
        _shape(rule, ("revision", "unit", "kind", "predicate", "equality", "overlap",
                      "rating", "property", "severity", "source", "rationale"), ("invariant",), rid)
        if "invariant" in rule:
            invariant = rule["invariant"]
            _shape(invariant, ("id", "revision", "roles"), (), rid)
            _id(invariant["id"], rid)
            revision(invariant["revision"], rid)
            _shape(invariant["roles"], ("demand",), ("limit",), rid)
            for role in invariant["roles"].values():
                _id(role, rid)
        revision(rule["revision"], rid)
        _choice(rule["unit"], UNIT_DIMENSIONS, "RULE_UNIT", rid)
        _choice(rule["kind"], KINDS, "RULE_KIND", rid)
        _choice(rule["predicate"], OPERATIONS, "RULE_PREDICATE", rid)
        _choice(rule["equality"], ("inclusive", "strict"), "RULE_EQUALITY", rid)
        _choice(rule["overlap"], ("unknown", "conservative_fail"), "RULE_OVERLAP", rid)
        _choice(rule["rating"], ("guaranteed", "recommended", "absolute_maximum"), "RULE_RATING", rid)
        _choice(rule["severity"], SEVERITIES, "RULE_SEVERITY", rid)
        _id(rule["property"], rid)
        _text(rule["source"], rid)
        _text(rule["rationale"], rid)
    for cid, check in checks.items():
        _shape(check, ("rule", "revision", "scenario", "component", "demand", "limits"),
               ("port", "requirement", "guard"), cid)
        _ref(check["rule"], rules, cid)
        rule = rules[check["rule"]]
        revision(check["revision"], cid)
        _need(check["revision"] == rule["revision"], "STALE_RULE", cid)
        _ref(check["scenario"], scenarios, cid)
        scenario = scenarios[check["scenario"]]
        _id(check["component"], cid)
        _need(check["component"] in scenario["component_ids"], "CHECK_COMPONENT", cid)
        if "port" in check:
            _ref(check["port"], graph.component_graph.data["ports"], cid)
            port = graph.component_graph.data["ports"][check["port"]]
            _need(port["component"] == check["component"] and check["scenario"] in port["scenarios"],
                  "CHECK_PORT", cid)
        limits = _members(check["limits"], graph.data["values"], cid, minimum=0)
        check["limits"] = sorted(limits)
        _need(check["demand"] is None or type(check["demand"]) is str, "CHECK_DEMAND", cid)
        if check["demand"] is not None:
            _ref(check["demand"], graph.data["values"], cid)
        if "requirement" in check:
            _ref(check["requirement"], registry["requirements"], cid)
            req = registry["requirements"][check["requirement"]]
            _need(check["scenario"] in req["scenario_ids"], "CHECK_REQUIREMENT_SCENARIO", cid)
        if "guard" in check:
            guard = check["guard"]
            _shape(guard, ("value", "equals"), (), cid)
            _ref(guard["value"], graph.data["values"], cid)
            entry = graph.data["values"][guard["value"]]
            _need(entry["source"]["kind"] == "quantity" and entry["unit"] == "1"
                  and entry["kind"] == "absolute" and check["scenario"] in entry["scenarios"]
                  and entry["source"]["id"] in scenario["condition_ids"], "CHECK_GUARD_INPUT", cid)
            _need(type(guard["equals"]) is int and guard["equals"] in (0, 1), "CHECK_GUARD_FLAG", cid)
    coverage_targets = set()
    for mid, entry in coverage.items():
        _shape(entry, ("scenario", "kind", "target", "required", "intent", "reason"), (), mid)
        _ref(entry["scenario"], scenarios, mid)
        _choice(entry["kind"], ("check", "input", "output"), "COVERAGE_KIND", mid)
        _choice(entry["intent"], ("expected", "stub", "unused"), "COVERAGE_INTENT", mid)
        _need(type(entry["required"]) is bool, "COVERAGE_REQUIRED", mid)
        _id(entry["target"], mid)
        _text(entry["reason"], mid)
        key = (entry["scenario"], entry["kind"], entry["target"])
        _need(key not in coverage_targets, "DUPLICATE_COVERAGE_TARGET", mid)
        coverage_targets.add(key)


def _compare(demand, limit, predicate, equality, overlap):
    """Exact predicates on an enclosure, including adverse threshold uncertainty."""
    def ordered(a, b):
        return a <= b if equality == "inclusive" else a < b

    if predicate == "within":
        proved = ordered(limit.lo, demand.lo) and ordered(demand.hi, limit.hi)
        possible = ordered(limit.lo, demand.hi) and ordered(demand.lo, limit.hi)
        if limit.lo == limit.hi and equality == "strict":
            possible = False
    elif predicate == "at_most":
        proved = ordered(demand.hi, limit.lo)
        possible = ordered(demand.lo, limit.hi)
    else:
        proved = ordered(limit.hi, demand.lo)
        possible = ordered(limit.lo, demand.hi)
    if proved:
        return "PASS", "INCLUSION_PROVED"
    if not possible:
        return "FAIL", "VIOLATION_PROVED"
    if overlap == "conservative_fail":
        return "FAIL", "CONSERVATIVE_ENVELOPE_FAILURE"
    return "UNKNOWN", "POSSIBLE_VIOLATION"


def _applicability(propagation, guard):
    if guard is None:
        return True
    value = propagation["values"].get(guard["value"])
    flag = guard["equals"]
    if value is None or value.lo < 0 or value.hi > 1:
        return None
    if value.lo == value.hi:
        return value.lo == flag if value.lo in (0, 1) else None
    return None


def _obligation_target(scope, check):
    if scope["level"] == "port":
        return check.get("port")
    if scope["level"] == "project":
        return scope["id"]
    return check["component"]


def _demand_basis(graph, check, rule, entry):
    """A declared B1 requirement is the test input, not a supplier claim."""
    rid = check.get("requirement")
    if rid is None:
        return "UNREVIEWED_DEMAND"
    req = graph.registry.data["requirements"][rid]
    if "margin_id" in req:
        return "UNAPPLIED_REQUIREMENT_MARGIN"
    if (entry["source"] != {"kind": "quantity", "id": req["quantity_id"]}
            or req["comparator"] != rule["predicate"]
            or check["component"] not in _scope_members(req["scope"], graph.component_graph)
            or (req["scope"]["level"] == "port" and check.get("port") != req["scope"]["port"])):
        return "WRONG_REQUIREMENT_BINDING"
    quantity = graph.registry.data["quantities"][req["quantity_id"]]
    if quantity["source"]["type"] != "assumption":
        return "UNREVIEWED_DEMAND"
    return None


def _limit_fact(registry, value):
    ref = value["source"]
    if ref["kind"] == "quantity":
        source = registry["quantities"][ref["id"]]["source"]
        if source["type"] == "fact":
            return registry["facts"][source["id"]]
    return None


def _check(graph, propagation, check, rule):
    values = propagation["values"]
    registry = graph.registry.data
    scenario = check["scenario"]
    guard = check.get("guard")
    applies = _applicability(propagation, guard)
    trace = {}
    demand_id = check["demand"]
    result = {"applicability": applies, "inputs": trace}
    for vid in sorted(set(check["limits"]) | ({demand_id} if demand_id else set())
                      | ({guard["value"]} if guard else set())):
        info = propagation["provenance"].get(vid)
        trace[vid] = {"bounds": values.get(vid), "provenance": info,
                      "issue": propagation["issues"]["values"].get(vid)}
    if applies is None:
        return dict(result, status="UNKNOWN", diagnostic="APPLICABILITY_UNKNOWN")
    if applies is False:
        return dict(result, status="N/A", diagnostic="APPLICABILITY_FALSE")
    if demand_id is None or not check["limits"]:
        return dict(result, status="UNKNOWN", diagnostic="MISSING_BINDING")
    records = graph.data["values"]
    for vid in [demand_id, *check["limits"]]:
        entry = records[vid]
        if ((entry["unit"], entry["kind"]) != (rule["unit"], rule["kind"])
                or scenario not in entry["scenarios"]
                or entry.get("component_id") != check["component"]
                or (("port_id" in entry or "port" in check)
                    and entry.get("port_id") != check.get("port"))):
            return dict(result, status="ERROR", diagnostic="INPUT_TYPE_OR_SCOPE", input_id=vid)
    admitted = []
    issues = []
    for vid in check["limits"]:
        fact = _limit_fact(registry, records[vid])
        if fact is None:
            issues.append("UNREVIEWED_LIMIT")
            continue
        doc = registry["documents"][fact["document_id"]]
        trace[vid]["assertion"] = fact
        trace[vid]["document"] = doc
        if fact["rating"] != rule["rating"] or fact["property"] != rule["property"]:
            issues.append("LIMIT_SEMANTICS_MISMATCH")
            continue
        if (vid not in values or doc["evidence_type"] != "manufacturer"
                or fact.get("admission", {}).get("status") != "admitted"):
            issues.append("LIMIT_EVIDENCE_UNAVAILABLE")
            continue
        admitted.append(values[vid])
    # Inventory exact-class locked peers for negative dependencies. Do not
    # silently bind them or use them to turn a missing explicit limit into PASS.
    state = registry["components"][check["component"]]["states"][scenario]
    bound_facts = {registry["quantities"][records[vid]["source"]["id"]]["source"]["id"]
                   for vid in check["limits"] if _limit_fact(registry, records[vid]) is not None}
    peers = []
    peer_trace = {}
    for fid in sorted(set(state["fact_ids"]) - bound_facts):
        fact = registry["facts"][fid]
        doc = registry["documents"][fact["document_id"]]
        qid = fact["quantity_id"]
        quantity = registry["quantities"][qid]
        if (fact["rating"] == rule["rating"] and fact["property"] == rule["property"]
                and scenario in fact["scenario_ids"] and doc["evidence_type"] == "manufacturer"
                and (quantity["unit"], quantity["kind"]) == (rule["unit"], rule["kind"])):
            peers.append(fid)
            _, unresolved = _source_context(graph.registry, qid, scenario)
            peer_trace[fid] = {"assertion": fact, "document": doc, "unresolved_context": unresolved}
            if not unresolved and fact.get("admission", {}).get("status") == "admitted":
                peer_bounds = quantity_bounds(quantity)
                if peer_bounds is not None:
                    try:
                        interval = Interval(*peer_bounds)
                    except DomainError:
                        peer_trace[fid]["issue"] = "EXACT_ARITHMETIC_BUDGET"
                    else:
                        peer_trace[fid]["bounds"] = interval
                        admitted.append(interval)
    if len({(limit.lo, limit.hi) for limit in admitted}) > 1:
        return dict(result, status="CONFLICT", diagnostic="CONTRADICTORY_LIMITS", unbound_evidence=peer_trace)
    if issues:
        return dict(result, status="UNKNOWN", diagnostic=issues[0], evidence_issues=sorted(set(issues)))
    if peers:
        return dict(result, status="UNKNOWN", diagnostic="UNBOUND_LIMIT_EVIDENCE", unbound_evidence=peer_trace)
    if demand_id not in values:
        return dict(result, status="UNKNOWN", diagnostic="REQUIRED_VALUE_UNAVAILABLE")
    basis = _demand_basis(graph, check, rule, records[demand_id])
    if basis in ("WRONG_REQUIREMENT_BINDING", "UNAPPLIED_REQUIREMENT_MARGIN"):
        return dict(result, status="ERROR", diagnostic=basis)
    status, diagnostic = _compare(values[demand_id], admitted[0], rule["predicate"], rule["equality"],
                                 rule["overlap"])
    if basis:
        return dict(result, status="UNKNOWN", diagnostic=basis, exploratory_comparison=diagnostic)
    return dict(result, status=status, diagnostic=diagnostic)


def _invariant_status(graph, scenario, data, evaluated, kind, owner, definition_id, entry, scope):
    target = entry["target_id"]
    check = data["checks"].get(target)
    if check is None:
        return "missing_check"
    if check["scenario"] != scenario:
        return "check_scenario_mismatch"
    if kind == "component":
        if check["component"] != owner:
            return "check_owner_mismatch"
    elif (check.get("requirement") != owner
          or check["component"] not in _scope_members(scope, graph.component_graph)
          or (scope["level"] == "port" and check.get("port") != scope["port"])):
        return "check_owner_or_scope_mismatch"
    rule = data["rules"][check["rule"]]
    binding = rule.get("invariant")
    if binding is None or (binding["id"], binding["revision"]) != (definition_id, entry["revision"]):
        return "invariant_definition_mismatch"

    roles = graph.registry.data["definitions"][definition_id]["roles"]
    assigned = set(binding["roles"].values())
    required = {role for role, fields in roles.items() if fields["required"]}
    if (not required <= assigned <= roles.keys()
            or len(assigned) != len(binding["roles"])):
        return "invariant_role_mismatch"
    operands = {"demand": [check["demand"]], "limit": check["limits"]}
    for operand, role in binding["roles"].items():
        fields = roles[role]
        for value_id in operands[operand]:
            if value_id is None:
                continue  # Missing inputs remain unresolved through the raw verdict.
            value = graph.data["values"][value_id]
            if (UNIT_DIMENSIONS[value["unit"]], value["kind"]) != (fields["dimension"], fields["kind"]):
                return "invariant_role_type_mismatch"
    raw_status = evaluated[target]["status"]
    return "bound" if raw_status == "PASS" else "check_" + raw_status.lower()


def _obligation_coverage(graph, scenario, data, evaluated, propagation):
    """Enumerate B1 obligations independently of the submitted check pack."""
    registry = graph.registry.data
    owners = [("component", cid, registry["components"][cid]["states"][scenario], None)
              for cid in registry["scenarios"][scenario]["component_ids"]]
    owners.extend(("requirement", rid, req, req["scope"])
                  for rid, req in registry["requirements"].items()
                  if scenario in req["scenario_ids"])
    upstream = propagation["coverage"]["obligations"]
    obligations = []
    for kind, owner, record, scope in sorted(owners):
        for category, entries in sorted(record["obligations"].items()):
            for definition_id, entry in sorted(entries.items()):
                target = entry["target_id"]
                result = {"kind": kind, "owner": owner, "category": category,
                          "definition": definition_id, "revision": entry["revision"], "target_id": target}
                if entry["status"] == "blocked":
                    result.update(status="blocked_request", request_id=target)
                elif category == "relationships":
                    declared = upstream[kind, owner, definition_id]
                    computed = propagation["relations"].get(target)
                    result.update(status=("relationship_not_computed"
                                          if declared == "bound" and computed != "computed" else declared),
                                  relation_status=computed)
                else:
                    result["status"] = _invariant_status(
                        graph, scenario, data, evaluated, kind, owner, definition_id, entry, scope)
                obligations.append(result)
    return obligations


def _coverage(graph, scenario, data, evaluated, propagation):
    registry = graph.registry.data
    manifest = {}
    for mid, entry in sorted(data["coverage"].items()):
        if entry["scenario"] != scenario:
            continue
        target = entry["target"]
        if entry["intent"] != "expected":
            status = "DECLARED_" + entry["intent"].upper()
        elif entry["kind"] == "check":
            status = evaluated.get(target, {}).get("status", "MISSING_CHECK")
        else:
            record = graph.data["values"].get(target)
            expected_source = "quantity" if entry["kind"] == "input" else "derived"
            if record is None or scenario not in record["scenarios"]:
                status = "MISSING_VALUE_DECLARATION"
            elif record["source"]["kind"] != expected_source:
                status = "VALUE_ROLE_MISMATCH"
            else:
                status = "PRESENT" if target in propagation["values"] else "VALUE_UNAVAILABLE"
        manifest[mid] = dict(entry, status=status, review_needed=entry["intent"] != "expected")

    upstream = propagation["coverage"]
    requirements = {}
    active = set(registry["scenarios"][scenario]["component_ids"])
    used = set()
    check_guard_reads = {data["checks"][cid].get("guard", {}).get("value") for cid in evaluated}
    for check in evaluated.values():
        if check["applicability"] is True:
            used.update(vid for vid in check["inputs"] if vid in propagation["values"])
    by_requirement = {}
    for cid in sorted(evaluated):
        check = data["checks"][cid]
        if "requirement" in check:
            by_requirement.setdefault(check["requirement"], []).append(cid)
    for rid, req in sorted(registry["requirements"].items()):
        if scenario not in req["scenario_ids"]:
            continue
        scope = req["scope"]
        if scope["level"] == "port":
            targets = [scope["port"]]
        elif scope["level"] == "project":
            targets = [scope["id"]]
        else:
            targets = sorted(_scope_members(scope, graph.component_graph) & active)
        checks_by_target = {target: [] for target in targets}
        for cid in by_requirement.get(rid, ()):
            check = data["checks"][cid]
            vid = check["demand"]
            target = _obligation_target(scope, check)
            if (target in checks_by_target and vid is not None
                    and evaluated[cid]["applicability"] is True
                    and _demand_basis(graph, check, data["rules"][check["rule"]],
                                      graph.data["values"][vid]) is None):
                checks_by_target[target].append(cid)
        requirements[rid] = {
            "scope": scope, "dependency_consumption": upstream["requirement_consumption"][rid],
            "targets": checks_by_target,
            "status": "CONSUMED_BY_CHECK" if targets and all(checks_by_target.values()) else "UNCHECKED_REQUIREMENT",
        }

    values = graph.data["values"]
    needed = {(qid, None) for qid in registry["scenarios"][scenario]["condition_ids"]}
    needed.update((qid, cid) for cid in active for qid in
                  registry["components"][cid]["states"][scenario]["bindings"].values())
    read = set()
    for vid, value in sorted(values.items()):
        if value["source"]["kind"] == "quantity" and vid in propagation["values"] and (
                vid in used or upstream["consumers"][vid] or upstream["guard_consumers"][vid]
                or vid in check_guard_reads):
            read.add((value["source"]["id"], value.get("component_id")))
            read.add((value["source"]["id"], None))
    return {"manifest": manifest, "requirements": requirements,
            "unconsumed_state_inputs": sorted(needed - read, key=lambda pair: (pair[0], pair[1] or "")),
            "missing_outputs": propagation["missing_outputs"],
            "obligations": _obligation_coverage(graph, scenario, data, evaluated, propagation),
            "physical": graph.component_graph.coverage(scenario)}


@dataclass(frozen=True, slots=True)
class Report:
    semantic: Mapping
    digest: str
    _issued: bool = field(default=False, init=False, repr=False, compare=False)

    def __post_init__(self):
        object.__setattr__(self, "semantic", _freeze(plain(self.semantic)))

    def json(self):
        """Stable semantic bytes as text. No operational time or event history."""
        return canonical_json(self.semantic)


def _verified_report(report):
    # An in-process provenance check, not authentication or a security boundary.
    _need(type(report) is Report and report._issued, "UNISSUED_REPORT", "report")
    semantic = report.semantic
    _need(report.digest == digest("ev1-b5-report-v1", semantic), "REPORT_DIGEST", "report")
    for cid, raw in semantic["checks"].items():
        body = {key: value for key, value in raw.items() if key != "digest"}
        _need(raw["digest"] == digest("ev1-b5-raw-v1", body), "RAW_DIGEST", cid)
    for mid, entry in semantic["coverage"]["manifest"].items():
        body = {key: value for key, value in entry.items() if key != "digest"}
        subject = [semantic["context"], semantic["pack_digest"], mid, body]
        _need(entry["digest"] == digest("ev1-b5-coverage-v1", subject), "MANIFEST_DIGEST", mid)
    return semantic


def run_checks(graph, scenario, adapters, pack, *, uncertainty="interval", solver_groups=()):
    """Trust B4's in-process propagation, never an externally supplied report."""
    report, _ = run_with_trace(graph, scenario, adapters, pack, uncertainty=uncertainty,
                               solver_groups=solver_groups)
    return report


def run_with_trace(graph, scenario, adapters, pack, *, uncertainty="interval", solver_groups=(), cache=None):
    """Return the issued report and its exact B4 evaluation from one execution."""
    _need(type(graph) is DependencyGraph, "DEPENDENCY_GRAPH", "B5")
    _ref(scenario, graph.registry.data["scenarios"], "scenario")
    data = _detached(pack, [200_000])
    _validate(graph, data)
    propagation = propagate(graph, scenario, adapters, uncertainty=uncertainty, solver_groups=solver_groups, cache=cache)
    context = {key: propagation[key] for key in ("registry_digest", "component_graph_digest",
                                                  "dependency_graph_digest", "enclosure_method", "scenario")}
    evaluated = {}
    for cid, check in sorted(data["checks"].items()):
        if check["scenario"] != scenario:
            continue
        rule = data["rules"][check["rule"]]
        result = _check(graph, propagation, check, rule)
        severity = rule["severity"]
        if "requirement" in check:
            requirement_severity = graph.registry.data["requirements"][check["requirement"]]["severity"]
            severity = min((severity, requirement_severity), key=SEVERITIES.index)
        raw = dict(result, check_id=cid, binding=check, rule=rule, context=context, severity=severity)
        evaluated[cid] = dict(raw, digest=digest("ev1-b5-raw-v1", raw))
    coverage = _coverage(graph, scenario, data, evaluated, propagation)
    pack_digest = digest("ev1-b5-pack-v1", data)
    for mid, entry in coverage["manifest"].items():
        entry["digest"] = digest("ev1-b5-coverage-v1", [context, pack_digest, mid, entry])

    blockers = []
    if not graph.registry.data["scenarios"][scenario]["component_ids"]:
        blockers.append("EMPTY_SCOPE")
    required_checks = [entry for entry in coverage["manifest"].values()
                       if entry["kind"] == "check" and entry["required"] and entry["intent"] == "expected"]
    if not any(entry["status"] == "PASS" for entry in required_checks):
        blockers.append("NO_REQUIRED_PASS")
    if any(entry["required"] and entry["status"] not in ("PASS", "PRESENT")
           for entry in coverage["manifest"].values()):
        blockers.append("REQUIRED_MANIFEST_GAP")
    if any(item["status"] != "PASS" for item in evaluated.values()):
        blockers.append("UNRESOLVED_CHECK")
    if any(item["status"] != "CONSUMED_BY_CHECK" for item in coverage["requirements"].values()):
        blockers.append("UNCHECKED_REQUIREMENT")
    if coverage["unconsumed_state_inputs"]:
        blockers.append("UNCONSUMED_STATE_INPUT")
    if coverage["missing_outputs"] or any(item["status"] != "bound" for item in coverage["obligations"]):
        blockers.append("UPSTREAM_REQUIRED_GAP")
    if any(status == "unknown_guard" for status in propagation["relations"].values()):
        blockers.append("UPSTREAM_UNKNOWN_GUARD")
    if coverage["physical"]["incomplete"]:
        blockers.append("PHYSICAL_DECLARATION_INCOMPLETE")

    semantic = plain({"schema_version": 1, "context": context, "pack_digest": pack_digest,
                      "qualification": "not_evaluated", "checks": evaluated, "coverage": coverage,
                      "blockers": blockers, "gate": "BLOCKED" if blockers else "DECLARED_CHECKS_SATISFIED",
                      "propagation": {key: propagation[key] for key in (
                          "order", "relations", "issues", "adapter_records", "solver_groups")}})
    report = Report(semantic, digest("ev1-b5-report-v1", semantic))
    object.__setattr__(report, "_issued", True)
    return report, propagation
