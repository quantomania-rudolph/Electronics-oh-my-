#!/usr/bin/env python3
"""Check frozen fixtures statically or execute staged contracts after B6 acceptance."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import relations


HERE = Path(__file__).resolve().parent
CASES = tuple(f"B{index}" for index in range(1, 7))
ROLE_MAP = {
    "identity": {"i": "input", "o": "output"},
    "power_vi": {"v": "voltage", "i": "current", "p": "power"},
}
CUSTOM = {
    "shunt_drop": (relations.shunt_drop, "Static shunt drop = current × resistance"),
    "input_current": (relations.input_current, "Input current = output power / (VIN × efficiency)"),
}


def load(name):
    return json.loads((HERE / name).read_text())


def verify(actual, expected, context):
    if actual != expected:
        raise AssertionError(f"{context}: expected {expected!r}, observed {actual!r}")


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def topology(case):
    ports, nets = {}, {}
    for name, net in case["nets"].items():
        scenario_ids = net.get("scenarios", ["normal"])
        endpoints = []
        for endpoint in net["endpoints"]:
            port, role, *return_pin = endpoint.split(":")
            component = port.split(".")[0]
            item = dict(component=component, role=role, domain=net["domain"],
                        scenarios=scenario_ids, required=True)
            if return_pin:
                item["return_port"] = component + "." + return_pin[0]
            if port in ports:
                raise ValueError(f"Duplicate fixture port: {port}")
            ports[port] = item
            endpoints.append(port)
        nets[name] = dict(domain=net["domain"], endpoints=endpoints, scenarios=scenario_ids,
                          orientation="undirected", source=assumption("net." + name))
        if net.get("directed"):
            nets[name].update(orientation="directed", tails=endpoints[:1], heads=endpoints[1:])
    return ports, nets


def static_integrity():
    """Check local freeze and referential integrity without importing the engine."""
    for line in (HERE / "FREEZE.sha256").read_text().splitlines():
        digest, name = line.split("  ")
        verify(file_hash(HERE / name), digest, name)
    evidence = load("source-acquisition.json")
    labels, designs = set(), set()
    for name in CASES:
        family = load(name + ".json")
        oracle = load(name + ".expected.json")
        verify(family["family"], name, "family identity")
        if family["design_id"] in designs:
            raise ValueError(f"Repeated design ID in {name}")
        designs.add(family["design_id"])
        verify(family["observed"], None, "preparation observed")
        for label in ("gold", "poison"):
            case, expected = family[label], oracle[label]
            labels.add((name, label))
            ports, nets = topology(case)
            verify({port["component"] for port in ports.values()}, set(case["parts"]), "port owners")
            for net in nets.values():
                if not set(net["scenarios"]) <= case["scenarios"].keys():
                    raise ValueError("Unknown net scenario")
            for port in ports.values():
                if "return_port" in port:
                    verify(ports[port["return_port"]]["role"], "return", "power return")
            for fid, fact in case["facts"].items():
                verify(fact["variant"], case["parts"][fact["component"]], fid)
                source = evidence[fact["document"]]
                verify(source["actual_sha256"], source["pinned_sha256"], fid)
                verify(source["actual_bytes"], source["pinned_bytes"], fid)
            for relation in case["relations"].values():
                for value in [*relation["reads"].values(), *relation["writes"].values()]:
                    if value not in case["values"]:
                        raise ValueError(f"Undeclared relation value {value}")
            verify(set(expected["checks"]), set(case["checks"]), "frozen check inventory")
            if not expected["bounds"].keys() <= case["values"].keys():
                raise ValueError("Unknown expected output")
    print(f"Static integrity: {len(designs)} families, {len(labels)} cases; engine imports 0")


def assumption(name):
    return dict(kind="assumption", id="cp." + name, rationale="Authored fixture declaration.")


def quantity(key, unit, bounds, kind, source=None):
    lower, upper = bounds if bounds is not None else (None, None)
    record = dict(unit=unit, lower=lower, upper=upper, kind=kind, source=source or
                  dict(type="assumption", id="cp." + key, rationale="Authored mock design input."))
    if lower is not None and lower != upper:
        record["uncertainty"] = dict(symbol="sym." + key, realization="real." + key,
                                     basis="Independent authored envelope for this source value.")
    return record


def empty_state():
    return dict(fact_ids=[], quantity_ids=[], bindings={}, obligations=dict(relationships={}, invariants={}))


def assemble(family, case, scope_edit=False):
    from component_graph import ComponentGraph
    from dependency_graph import DependencyGraph
    from propagation import custom_adapter, standard_adapter
    from registry import RegistrySnapshot, UNIT_DIMENSIONS, assertion_digest

    ports, nets = topology(case)
    scenarios = {sid: dict(label=case["description"] if sid == "normal" else label,
                           mode=sid, condition_ids=[], component_ids=sorted(
        {port["component"] for port in ports.values() if sid in port["scenarios"]}))
        for sid, label in case["scenarios"].items()}
    registry = dict(schema_version=1, scenarios=scenarios, quantities={}, documents={}, facts={},
                    components={}, requirements={}, definitions={}, information_requests={})
    sourced = {fact["component"] for fact in case["facts"].values()}
    for cid, variant in case["parts"].items():
        registry["components"][cid] = dict(label=variant, part="part." + cid, variant=variant if cid in sourced else "mock." + cid,
                                           definition=None, locks={}, states={
                                               sid: empty_state() for sid, scenario in scenarios.items()
                                               if cid in scenario["component_ids"]})
    values = {}
    source_index = load("source-acquisition.json")
    for fid, item in case["facts"].items():
        cid, variant, key = item["component"], item["variant"], item["document"]
        doc = source_index[key]
        did, qid = "doc." + cid, "q.fact." + fid
        verify(doc["status"], "verified_extracted", key)
        registry["documents"][did] = dict(evidence_type="manufacturer", identity=key,
            revision=doc["revision"], sha256=doc["actual_sha256"], origin=doc["url"],
            language="en", limitations="Exact stated component context only.",
            part="part." + cid, variant=variant)
        rating = item.get("rating", "recommended")
        registry["facts"][fid] = dict(revision=1, document_id=did, locator=item["locator"],
            original_text=f"Fixture transcription: {item['property']} {item['bounds']} {item['unit']}",
            property=item["property"], quantity_id=qid, part="part." + cid, variant=variant,
            rating=rating, conditions=item["conditions"], scenario_ids=["normal"], author="fixture.author")
        registry["quantities"][qid] = quantity(fid, item["unit"], item["bounds"], "absolute",
                                               dict(type="fact", id=fid))
        lock = assertion_digest(registry, fid)
        registry["facts"][fid]["admission"] = dict(
            status="admitted", reviewer="fixture.synthetic.reviewer",
            rationale="Synthetic registry admission for contract exercise.", assertion_digest=lock)
        component = registry["components"][cid]
        component["locks"].setdefault(did, dict(revision=doc["revision"], sha256=doc["actual_sha256"],
                                                facts={}))["facts"][fid] = lock
        state = component["states"]["normal"]
        state["fact_ids"].append(fid)
        state["quantity_ids"].append(qid)
        values[fid] = dict(unit=item["unit"], kind="absolute", scenarios=["normal"], component_id=cid,
                           source=dict(kind="quantity", id=qid))

    for key, item in case["values"].items():
        cid, bounds = item["component"], item["bounds"]
        record = dict(unit=item["unit"], kind=item["kind"], scenarios=item["scenarios"])
        if cid is not None:
            record["component_id"] = cid
        qid = "q.input." + key
        request = item.get("request")
        if request:
            registry["information_requests"][request] = dict(
                question=case["missing_information"][request], owner="fixture.author", severity="material",
                status="open", quantity_ids=[qid], blocked_ids=["sense"],
                dedupe_key="cp." + request, component_id="sense")
        if bounds is not None or request:
            source = dict(type="request", id=request) if request else None
            registry["quantities"][qid] = quantity(key, item["unit"], bounds, item["kind"], source)
            if cid is not None:
                for sid in record["scenarios"]:
                    registry["components"][cid]["states"][sid]["quantity_ids"].append(qid)
            record["source"] = dict(kind="quantity", id=qid)
        else:
            record["source"] = dict(kind="derived")
        values[key] = record

    pack = dict(schema_version=1, rules={}, checks={}, coverage={})
    for key, item in case["checks"].items():
        cid, demand, limit = item["component"], item["demand"], item["limit"]
        pack["rules"][key] = dict(revision=item["revision"], unit=values[demand]["unit"],
            kind=values[demand]["kind"], predicate=item["predicate"], equality="inclusive",
            overlap="unknown", rating=case["facts"][limit].get("rating", "recommended"),
            property=case["facts"][limit]["property"], severity="material", source="Fixture rule",
            rationale="Exact cited rating and declared demand context.")
        binding = dict(rule=key, revision=item["revision"], scenario="normal",
                       component=cid, demand=demand, limits=[limit])
        if values[demand]["source"]["kind"] == "quantity":
            rid = "require." + key
            binding["requirement"] = rid
            registry["requirements"][rid] = dict(statement="Authored test demand", revision=1,
                scope=dict(level="component", id=cid), scenario_ids=["normal"],
                quantity_id=values[demand]["source"]["id"], comparator=item["predicate"],
                severity="material", owner="fixture.author", source="Mock design envelope.",
                definition=None, obligations=dict(relationships={}, invariants={}))
        pack["checks"][key] = binding
        pack["coverage"]["check." + key] = dict(scenario="normal", kind="check", target=key,
            required=True, intent="expected", reason="Authored required operating comparison.")

    bindings = {}
    for key, relation in case["relations"].items():
        definition, revision = "rel." + key, relation["revision"]
        roles = {}
        for direction, entries in (("input", relation["reads"]), ("output", relation["writes"])):
            for role, value_id in entries.items():
                value = values[value_id]
                roles[role] = dict(dimension=UNIT_DIMENSIONS[value["unit"]], kind=value["kind"],
                                   direction=direction, required=True)
        registry["definitions"][definition] = dict(kind="relation", revision=revision,
            author="fixture.author", description="Versioned authored " + relation["operation"],
            roles=roles, relationships=[], invariants=[])
        binding = dict(definition=dict(id=definition, revision=revision), scenarios=["normal"],
                       bindings=relation["reads"] | relation["writes"], source=assumption(key))
        if "guard" in relation:
            binding["guard"] = dict(by_scenario={"normal": relation["guard"]}, source=assumption(key + ".guard"))
        bindings[key] = binding

    snapshot = RegistrySnapshot.from_data(registry)
    subsystems = {}
    if family["family"] == "B6":
        subsystems["service"] = ["spare", "evaluator"] if scope_edit else ["spare"]
        pack["coverage"]["service_spare"] = dict(scenario="service", kind="output", target="spare",
            required=False, intent="stub", reason="Service observation is outside the authored numeric model.")
    physical = ComponentGraph.from_data(snapshot, dict(schema_version=1, registry_digest=snapshot.digest,
        project_id=family["design_id"], subsystems=subsystems, part_classes={},
        port_inventory={cid: dict(status="declared", rationale="Authored external fixture interface.")
                        for cid in case["parts"]}, ports=ports, nets=nets))
    required = {sid: [] for sid in scenarios}
    required["normal"] = list(case["required_outputs"])
    graph = DependencyGraph.from_data(snapshot, physical, dict(schema_version=1,
        registry_digest=snapshot.digest, component_graph_digest=physical.digest,
        values=values, relations=bindings, required_outputs=required))
    adapters = {}
    for key, relation in case["relations"].items():
        operation, definition = relation["operation"], "rel." + key
        if operation in CUSTOM:
            evaluate, description = CUSTOM[operation]
            adapters[definition] = custom_adapter(snapshot, definition, source="relations.py",
                domain=description, oracle="Frozen independent arithmetic", evaluate=evaluate,
                implementation_fingerprint=file_hash(HERE / "relations.py"), version=relation["revision"])
        else:
            adapters[definition] = standard_adapter(snapshot, definition, operation, ROLE_MAP.get(operation))
    return graph, adapters, pack


def verify_scope_review(family, case, baseline):
    from checks import digest, plain, run_checks
    from operations import review_dispositions
    from propagation import propagate

    graph, adapters, pack = baseline
    before = run_checks(graph, "service", adapters, pack, uncertainty="affine")
    note = dict(id="fixture.service.review", target="service_spare", target_kind="coverage",
                scenario="service", subject_digest=before.semantic["coverage"]["manifest"]["service_spare"]["digest"],
                revision=1, author="fixture.author", reason="Synthetic service-stub review.",
                kind="stub", expires="2027-01-15T00:00:00Z")
    note_digest = digest("ev1-b5-review-subject-v1", note)
    note["reviews"] = [
        dict(role="reviewer", reviewer="fixture.synthetic.reviewer", note_digest=note_digest,
             decision="approve", at="2026-12-29T00:00:00Z"),
        dict(role="overseer", reviewer="fixture.synthetic.overseer", note_digest=note_digest,
             decision="approve", at="2026-12-29T01:00:00Z"),
    ]
    edited, edit_adapters, edit_pack = assemble(family, case, scope_edit=True)
    after = run_checks(edited, "service", edit_adapters, edit_pack, uncertainty="affine")
    records = [plain(review_dispositions(report, [note], as_of="2026-12-30T00:00:00Z"))[note["id"]]
               for report in (before, after)]
    edited_normal = propagate(edited, "normal", edit_adapters, uncertainty="affine")
    return dict(before=records[0], after=records[1], edited_difference=plain(edited_normal["values"]["difference"]),
                raw_before=plain(before.semantic),
                raw_after=plain(after.semantic))


def observe(family, label):
    from checks import plain, run_checks
    from operations import report_requests
    from propagation import propagate

    case = family[label]
    graph, adapters, pack = assemble(family, case)
    method = "affine" if family["family"] == "B6" else "interval"
    propagation = propagate(graph, "normal", adapters, uncertainty=method)
    report = run_checks(graph, "normal", adapters, pack, uncertainty=method)
    observed = dict(report=plain(report.semantic), report_digest=report.digest,
                    propagation=plain(propagation), requests=plain(list(report_requests(graph, report))),
                    physical_incidence={nid: list(graph.component_graph.incident_ports(nid, "normal"))
                                        for nid in case["nets"]},
                    dependency_incidence={rid: plain(graph.relation_incidence(rid, "normal"))
                                          for rid in case["relations"]})
    if family["family"] == "B6" and label == "gold":
        observed["review"] = verify_scope_review(family, case, (graph, adapters, pack))
    return observed


def compare(case, expected, observed):
    report, propagation = observed["report"], observed["propagation"]
    for field in ("gate", "qualification"):
        verify(report[field], expected[field], field)
    for key, pair in expected["checks"].items():
        raw = report["checks"][key]
        verify([raw["status"], raw["diagnostic"]], pair, key)
        limit = case["checks"][key]["limit"]
        verify(raw["inputs"][limit]["assertion"]["locator"], case["facts"][limit]["locator"], limit)
        pin = load("source-acquisition.json")[case["facts"][limit]["document"]]["pinned_sha256"]
        verify(raw["inputs"][limit]["document"]["sha256"], pin, limit + " SHA-256")
    for key, comparison in expected.get("exploratory", {}).items():
        verify(report["checks"][key]["exploratory_comparison"], comparison, key)
    for key, bounds in expected["bounds"].items():
        value = propagation["values"].get(key)
        verify(value, bounds, key)
    for nid, net in case["nets"].items():
        endpoints = sorted(port.split(":")[0] for port in net["endpoints"])
        active = "normal" in net.get("scenarios", ["normal"])
        verify(observed["physical_incidence"][nid], endpoints if active else [], nid)
    for rid, relation in case["relations"].items():
        if rid in expected.get("dormant", []):
            verify(propagation["relations"][rid], "inactive", rid)
            continue
        arcs = {"inputs": relation["reads"], "outputs": relation["writes"]}
        verify(observed["dependency_incidence"][rid], arcs, rid)
        status = expected.get("relation_status", {}).get(rid, "computed")
        verify(propagation["relations"][rid], status, rid)
        if status == "computed":
            for vid in relation["writes"].values():
                trace = propagation["provenance"][vid]
                verify(trace["relation_id"], rid, vid + " producer")
                verify(trace["inputs"], relation["reads"], vid + " reads")
                verify(trace["definition_revision"], relation["revision"], vid + " revision")
    verify(propagation["missing_outputs"], expected.get("missing_outputs", []), "required outputs")
    for vid, issue in expected.get("value_issues", {}).items():
        verify(propagation["issues"]["values"][vid], issue, vid)
    if "shunt" in expected.get("open_requests", []):
        request = next(item for item in observed["requests"] if item["origin"] == "shunt")
        for path in (["quantity", "q.input.r"], ["output", "normal", "drop"]):
            if path not in request["blocked_paths"]:
                raise AssertionError(f"Missing shunt request path: {path}")
    if "review" in observed:
        verify(observed["review"]["edited_difference"], expected["bounds"]["difference"], "scope-only edit bounds")
        for phase in ("before", "after"):
            verify(observed["review"][phase]["status"], expected["review_" + phase], "scope review")


def run_stages(engine, accepted_sha, output):
    """Run B1–B5 slices only. Wire-level B6 remains a separately reported blocker."""
    head = subprocess.check_output(["git", "-C", str(engine), "rev-parse", "HEAD"], text=True).strip()
    verify(head, accepted_sha, "engine checkout SHA")
    status = subprocess.check_output(["git", "-C", str(engine), "status", "--porcelain"], text=True)
    verify(status, "", "engine checkout status")
    ev1 = engine / "Engineering-Verification" / "EV1"
    for name in ("HANDOFF.md", "GATE-REPORT.md"):
        if not (ev1 / "B6" / name).is_file():
            raise SystemExit(f"Accepted B6 evidence required: {ev1 / 'B6' / name}")
    sys.path[:0] = [str(ev1 / name) for name in CASES[:5]]
    report = dict(engine_sha=head, wire_checkpoint="BLOCKED_UNMAPPED_B6_API", cases={})
    for name in CASES:
        family = load(name + ".json")
        frozen = load(name + ".expected.json")
        for label in ("gold", "poison"):
            record = report["cases"][f"{name}.{label}"] = dict(expected=frozen[label])
            try:
                record["observed"] = observe(family, label)
                compare(family[label], frozen[label], record["observed"])
                record["staged_assertions"] = "MATCH"
            except Exception as exc:
                record["staged_assertions"] = "ERROR_OR_MISMATCH"
                record["error"] = f"{type(exc).__name__}: {exc}"
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    mismatches = sum(c["staged_assertions"] != "MATCH" for c in report["cases"].values())
    print(f"Staged contract observations: {len(report['cases'])}; mismatches/errors: {mismatches}; B6 wire blocked")
    return 1 if mismatches else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--static-only", action="store_true")
    parser.add_argument("--engine", type=Path)
    parser.add_argument("--accepted-b6-sha")
    parser.add_argument("--observed", type=Path)
    args = parser.parse_args()
    if not args.static_only and not all((args.engine, args.accepted_b6_sha, args.observed)):
        parser.error("use --static-only or provide --engine, --accepted-b6-sha and --observed")
    static_integrity()
    if args.static_only:
        return 0
    return run_stages(args.engine.resolve(), args.accepted_b6_sha, args.observed)


if __name__ == "__main__":
    sys.exit(main())
