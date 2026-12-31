"""EV1 B3: compile explicit, scenario-scoped directed relation hyperedges.

No arithmetic, topology inference, adapter execution, scheduling, or approval is
performed here. Missing/uncertain dependencies remain observable. A declared
producer is not evidence that a computation is feasible, converged, or correct.
"""
from collections import defaultdict, deque
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType
import json

# Reuse B2's bounded, plain-data validation primitives and diagnostic vocabulary.
# The B3 schema and domain-separated digest are distinct from B2.
from component_graph import (
    ComponentGraph, GraphError, MAX_RECORDS, MAX_INCIDENCES,
    _need, _shape, _id, _text, _choice, _records, _ref, _members,
    _detached, _freeze, _canonical,
)
from registry import RegistrySnapshot, UNIT_DIMENSIONS, quantity_evidence_status, quantity_availability

KINDS = frozenset(("absolute", "delta", "signed"))
BLOCKING_EVIDENCE = frozenset(("unknown", "unadmitted", "unresolved_context", "unadmitted_context"))


def _digest(data):
    encoded = json.dumps({"domain": "ev1-dependency-graph-v1", "graph": _canonical(data)},
                         ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(encoded.encode("utf-8")).hexdigest()


def _header(snapshot, component_graph, data):
    _need(type(snapshot) is RegistrySnapshot, "REGISTRY_SNAPSHOT", "graph")
    _need(type(component_graph) is ComponentGraph, "COMPONENT_GRAPH", "graph")
    _shape(data, ("schema_version", "registry_digest", "component_graph_digest",
                  "values", "relations", "required_outputs"), ("role_semantics",), "graph")
    _need(type(data["schema_version"]) is int and data["schema_version"] == 1,
          "SCHEMA_VERSION", "graph")
    _need(data["registry_digest"] == snapshot.digest == component_graph.registry.digest,
          "REGISTRY_DIGEST", "graph")
    _need(data["component_graph_digest"] == component_graph.digest,
          "COMPONENT_GRAPH_DIGEST", "graph")
    for key in ("values", "relations", "required_outputs", "role_semantics"):
        _records(data.get(key, {}), key)
    _need(sum(len(data.get(key, {})) for key in
              ("values", "relations", "required_outputs", "role_semantics")) <= MAX_RECORDS,
          "RECORD_BUDGET", "graph")


def _scope_members(scope, component_graph):
    level, identifier = scope["level"], scope["id"]
    if level == "project":
        return set(component_graph.registry.data["components"])
    if level == "part_class":
        return set(component_graph.data["part_classes"][identifier])
    if level == "subsystem":
        return set(component_graph.data["subsystems"][identifier])
    return {identifier}


def _role_semantics(data, definitions):
    for definition_id, roles in data.get("role_semantics", {}).items():
        at = f"role_semantics.{definition_id}"
        _ref(definition_id, definitions, at)
        definition = definitions[definition_id]
        _need(definition["kind"] == "relation", "DEFINITION_KIND", at)
        _records(roles, at)
        for role, semantic in roles.items():
            _ref(role, definition["roles"], at)
            _id(semantic, f"{at}.{role}")


def _quantity_scope(snapshot, component_graph, quantity_id, component_id, port_id, scenario, at):
    """Check applicability, never infer a part rating from an unrelated lock."""
    data = snapshot.data
    record = data["quantities"][quantity_id]
    source = record["source"]
    condition = quantity_id in data["scenarios"][scenario]["condition_ids"]
    if component_id is not None:
        state = data["components"][component_id]["states"][scenario]
        local = quantity_id in state["quantity_ids"]
    else:
        state = None
        local = False
    # Require explicit allocation of non-global requirement quantities. A value
    # can still serve as a project-level input when its requirement is project scoped.
    applicable_requirements = [
        req for req in data["requirements"].values()
        if scenario in req["scenario_ids"] and quantity_id in (req["quantity_id"], req.get("margin_id"))
    ]
    required = any(
        req["scope"]["level"] == "project" if component_id is None else
        component_id in _scope_members(req["scope"], component_graph)
        and (req["scope"]["level"] != "port" or req["scope"]["port"] == port_id)
        for req in applicable_requirements
    )
    if component_id is None and applicable_requirements:
        _need(condition or required, "SOURCE_QUANTITY_SCOPE", at)
    if source["type"] == "fact":
        fact = data["facts"][source["id"]]
        _need(scenario in fact["scenario_ids"], "SOURCE_QUANTITY_SCOPE", at)
        if state is not None:
            _need(local and source["id"] in state["fact_ids"], "SOURCE_QUANTITY_SCOPE", at)
        else:
            _need(condition, "SOURCE_QUANTITY_SCOPE", at)
    else:
        if source["type"] == "model":
            model = data["documents"][source["id"]]["model_context"]
            _need(model["scenario_id"] == scenario, "SOURCE_QUANTITY_SCOPE", at)
        if state is not None:
            request_id = (source["id"] if source["type"] == "request" else
                          record.get("availability", {}).get("request_id"))
            request_scope = (request_id is not None and
                             data["information_requests"][request_id].get("component_id") == component_id)
            _need(local or condition or required or request_scope, "SOURCE_QUANTITY_SCOPE", at)
        # A registered unscoped assumption can be an explicit synthetic
        # exogenous input, even if it isn't yet a required registry quantity.


def _values(snapshot, component_graph, data):
    registry = snapshot.data
    evidence, availability = {}, {}
    budget = 0
    for key, value in data["values"].items():
        at = f"values.{key}"
        _shape(value, ("unit", "kind", "scenarios", "source"),
               ("component_id", "port_id", "semantic"), at)
        _choice(value["unit"], UNIT_DIMENSIONS, "VALUE_UNIT", at)
        _choice(value["kind"], KINDS, "VALUE_KIND", at)
        scenarios = _members(value["scenarios"], registry["scenarios"], at)
        budget += len(scenarios)
        _need(budget <= MAX_INCIDENCES, "INCIDENCE_BUDGET", at)
        component_id = value.get("component_id")
        if "component_id" in value:
            _ref(component_id, registry["components"], at)
            _need(scenarios <= registry["components"][component_id]["states"].keys(),
                  "VALUE_SCENARIO", at)
        port_id = value.get("port_id")
        if "port_id" in value:
            _ref(port_id, component_graph.data["ports"], f"{at}.port_id")
            port = component_graph.data["ports"][port_id]
            _need(component_id == port["component"], "PORT_SCOPE_OWNER", at)
            _need(scenarios <= set(port["scenarios"]), "PORT_SCOPE_SCENARIO", at)
        if "semantic" in value:
            _id(value["semantic"], f"{at}.semantic")
        source = value["source"]
        _shape(source, ("kind",), ("id",), f"{at}.source")
        _choice(source["kind"], ("quantity", "derived"), "SOURCE_KIND", at)
        if source["kind"] == "derived":
            _need("id" not in source, "FIELDS", f"{at}.source")
            continue
        _need("id" in source, "FIELDS", f"{at}.source")
        qid = source["id"]
        _ref(qid, registry["quantities"], f"{at}.source")
        quantity = registry["quantities"][qid]
        _need((value["unit"], value["kind"]) == (quantity["unit"], quantity["kind"]),
              "SOURCE_QUANTITY_TYPE", at)
        for scenario in scenarios:
            _quantity_scope(snapshot, component_graph, qid, component_id, port_id, scenario, at)
        evidence[key] = quantity_evidence_status(snapshot, qid)
        availability[key] = quantity_availability(snapshot, qid)
    return evidence, availability


def _relation_source(snapshot, source, scenarios, incident_components, assumptions, at):
    _shape(source, ("kind", "id"), ("rationale",), at)
    _choice(source["kind"], ("assumption", "fact"), "SOURCE_KIND", at)
    _id(source["id"], at)
    if source["kind"] == "assumption":
        _need("rationale" in source, "ASSUMPTION_RATIONALE", at)
        _text(source["rationale"], at)
        previous = assumptions.setdefault(source["id"], source["rationale"])
        _need(previous == source["rationale"], "ASSUMPTION_CONFLICT", at)
        return "provisional"
    _need("rationale" not in source, "FIELDS", at)
    _ref(source["id"], snapshot.data["facts"], at)
    fact = snapshot.data["facts"][source["id"]]
    _need(quantity_evidence_status(snapshot, fact["quantity_id"]) in
          ("admitted_supplier_rating", "admitted_limited_evidence"), "FACT_CONTEXT", at)
    _need(scenarios <= set(fact["scenario_ids"]), "FACT_SCOPE", at)
    for scenario in scenarios:
        _need(any(source["id"] in snapshot.data["components"][cid]["states"][scenario]["fact_ids"]
                  for cid in incident_components
                  if scenario in snapshot.data["components"][cid]["states"]),
              "FACT_NOT_INCIDENT", at)
    # A linked rating does not prove relation semantics.
    return "fact_linked"


def _guard(snapshot, relation, values, evidence, availability, scenarios, assumptions, at):
    if "guard" not in relation:
        return {scenario: True for scenario in scenarios}, ()
    guard = relation["guard"]
    _shape(guard, ("by_scenario", "source"), ("selectors",), at)
    _need(type(guard["by_scenario"]) is dict and set(guard["by_scenario"]) == scenarios,
          "GUARD_STATES", at)
    _need(all(type(state) is bool or state is None for state in guard["by_scenario"].values()),
          "GUARD_VALUE", at)
    _shape(guard["source"], ("kind", "id", "rationale"), (), f"{at}.source")
    _need(guard["source"]["kind"] == "assumption", "SOURCE_KIND", f"{at}.source")
    _relation_source(snapshot, guard["source"], scenarios, (), assumptions, f"{at}.source")
    selectors = _members(guard.get("selectors", []), values, at, minimum=0)
    for selector in selectors:
        value = values[selector]
        _need(value["source"]["kind"] == "quantity"
              and scenarios <= set(value["scenarios"])
              and all(value["source"]["id"] in snapshot.data["scenarios"][sid]["condition_ids"]
                      for sid in scenarios), "GUARD_SELECTOR", at)
    # User-supplied booleans are provisional declarations, not evaluated predicates.
    # An unavailable selector invalidates even a claimed false guard.
    unresolved = any(evidence[v] in BLOCKING_EVIDENCE or availability[v] != "present"
                     for v in selectors)
    return {sid: None if unresolved else guard["by_scenario"][sid] for sid in scenarios}, tuple(sorted(selectors))


def _relations(snapshot, data, evidence, availability):
    registry = snapshot.data
    values, definitions = data["values"], registry["definitions"]
    incidence, statuses, guards, selectors = {}, {}, {}, {}
    assumptions = {}
    budget = 0
    for key, relation in data["relations"].items():
        at = f"relations.{key}"
        _shape(relation, ("definition", "scenarios", "bindings", "source"),
               ("guard", "scope"), at)
        ref = relation["definition"]
        _shape(ref, ("id", "revision"), (), f"{at}.definition")
        _ref(ref["id"], definitions, f"{at}.definition")
        definition = definitions[ref["id"]]
        _need(type(ref["revision"]) is int and ref["revision"] == definition["revision"],
              "STALE_DEFINITION", at)
        _need(definition["kind"] == "relation", "DEFINITION_KIND", at)
        scenarios = _members(relation["scenarios"], registry["scenarios"], at)
        roles = definition["roles"]
        bindings = relation["bindings"]
        _records(bindings, f"{at}.bindings")
        _need({role for role, spec in roles.items() if spec["required"]} <= bindings.keys() <= roles.keys(),
              "ROLE_BINDINGS", at)
        inputs, outputs, components = {}, {}, set()
        budget += len(bindings) * len(scenarios)
        _need(budget <= MAX_INCIDENCES, "INCIDENCE_BUDGET", at)
        for role, value_id in bindings.items():
            role_at = f"{at}.bindings.{role}"
            _ref(value_id, values, role_at)
            value, spec = values[value_id], roles[role]
            _need((UNIT_DIMENSIONS[value["unit"]], value["kind"]) ==
                  (spec["dimension"], spec["kind"]), "ROLE_TYPE", role_at)
            semantic = data.get("role_semantics", {}).get(ref["id"], {}).get(role)
            if semantic is not None:
                _need(value.get("semantic") == semantic, "ROLE_SEMANTIC", role_at)
            _need(scenarios <= set(value["scenarios"]), "VALUE_SCENARIO", role_at)
            if "component_id" in value:
                components.add(value["component_id"])
            if spec["direction"] == "output":
                _need(value["source"]["kind"] == "derived", "SOURCE_WRITE", role_at)
                _need(value_id not in outputs.values(), "DUPLICATE_OUTPUT", role_at)
                outputs[role] = value_id
            else:
                inputs[role] = value_id
        if "scope" in relation:
            cid = relation["scope"]
            _ref(cid, registry["components"], f"{at}.scope")
            _need(scenarios <= registry["components"][cid]["states"].keys(), "RELATION_SCOPE", at)
            _need(cid in components, "RELATION_SCOPE", at)
        statuses[key] = _relation_source(snapshot, relation["source"], scenarios, components,
                                          assumptions, f"{at}.source")
        guards[key], selectors[key] = _guard(snapshot, relation, values, evidence, availability,
                                             scenarios, assumptions, f"{at}.guard")
        budget += len(selectors[key]) * len(scenarios)
        _need(budget <= MAX_INCIDENCES, "INCIDENCE_BUDGET", at)
        incidence[key] = {"inputs": inputs, "outputs": outputs}
    return incidence, statuses, guards, selectors


def _required(snapshot, data):
    for sid, value_ids in data["required_outputs"].items():
        _ref(sid, snapshot.data["scenarios"], "required_outputs")
        records = _members(value_ids, data["values"], f"required_outputs.{sid}", minimum=0)
        for value_id in records:
            _need(sid in data["values"][value_id]["scenarios"], "VALUE_SCENARIO",
                  f"required_outputs.{sid}.{value_id}")


def _indexes(data, incidence, guards, selectors):
    producers, consumers, possible = defaultdict(set), defaultdict(set), defaultdict(set)
    for rid, relation in data["relations"].items():
        for sid in relation["scenarios"]:
            state = guards[rid][sid]
            if state is False:
                continue
            writers = producers if state is True else possible
            for vid in incidence[rid]["outputs"].values():
                writers[sid, vid].add(rid)
            if state is True:
                for vid in (*incidence[rid]["inputs"].values(), *selectors[rid]):
                    consumers[sid, vid].add(rid)
    for (sid, vid), writers in producers.items():
        _need(len(writers) == 1, "MULTIPLE_WRITERS", f"values.{vid}.{sid}")
    return tuple(MappingProxyType({key: tuple(sorted(ids)) for key, ids in table.items()})
                 for table in (producers, consumers, possible))


def _obligations(snapshot, component_graph, data, incidence, guards):
    """B1 bound targets must resolve to the exact version and applicable scope."""
    registry = snapshot.data
    results = {}
    for cid, component in registry["components"].items():
        for sid, state in component["states"].items():
            for definition_id, entry in state["obligations"]["relationships"].items():
                results[sid, ("component", cid, definition_id)] = _obligation(
                    data, incidence, guards, sid, definition_id, entry, {cid}, cid, None,
                    f"components.{cid}.states.{sid}.obligations.{definition_id}")
    for reqid, req in registry["requirements"].items():
        members = _scope_members(req["scope"], component_graph)
        for sid in req["scenario_ids"]:
            for definition_id, entry in req["obligations"]["relationships"].items():
                results[sid, ("requirement", reqid, definition_id)] = _obligation(
                    data, incidence, guards, sid, definition_id, entry, members, None, req,
                    f"requirements.{reqid}.obligations.{definition_id}.{sid}")
    return MappingProxyType(results)


def _obligation(data, incidence, guards, sid, definition_id, entry, members, component, requirement, at):
    if entry["status"] == "blocked":
        return "blocked_request"
    rid = entry["target_id"]
    _ref(rid, data["relations"], at)
    relation = data["relations"][rid]
    _need(relation["definition"] == {"id": definition_id, "revision": entry["revision"]},
          "OBLIGATION_DEFINITION", at)
    _need(sid in relation["scenarios"], "OBLIGATION_SCENARIO", at)
    if component is not None:
        _need(relation.get("scope") == component, "OBLIGATION_SCOPE", at)
    if requirement is not None:
        bound = [data["values"][vid] for vid in incidence[rid]["inputs"].values()]
        _need(any(value["source"] == {"kind": "quantity", "id": requirement["quantity_id"]}
                  and (value.get("component_id") in members
                       or (value.get("component_id") is None and requirement["scope"]["level"] == "project"))
                  and (requirement["scope"]["level"] != "port"
                       or value.get("port_id") == requirement["scope"]["port"])
                  for value in bound), "OBLIGATION_SCOPE", at)
    return {True: "bound", False: "inactive", None: "unknown_guard"}[guards[rid][sid]]


@dataclass(frozen=True, init=False)
class DependencyGraph:
    """Frozen declared dependency inventory, pinned to the B1 and B2 digests."""

    registry: RegistrySnapshot
    component_graph: ComponentGraph
    data: Mapping
    digest: str
    _evidence: Mapping
    _availability: Mapping
    _incidence: Mapping
    _statuses: Mapping
    _guards: Mapping
    _selectors: Mapping
    _producers: Mapping
    _consumers: Mapping
    _possible: Mapping
    _obligations: Mapping

    def __init__(self, snapshot: RegistrySnapshot, component_graph: ComponentGraph, data: dict):
        if hasattr(self, "digest"):
            raise TypeError("dependency graph is already initialized")
        detached = _detached(data, [MAX_RECORDS * 16 + MAX_INCIDENCES * 4])
        _header(snapshot, component_graph, detached)
        _role_semantics(detached, snapshot.data["definitions"])
        evidence, availability = _values(snapshot, component_graph, detached)
        incidence, statuses, guards, selectors = _relations(snapshot, detached, evidence, availability)
        _required(snapshot, detached)
        producers, consumers, possible = _indexes(detached, incidence, guards, selectors)
        obligations = _obligations(snapshot, component_graph, detached, incidence, guards)
        for attr, value in (
            ("registry", snapshot), ("component_graph", component_graph), ("data", _freeze(detached)),
            ("digest", _digest(detached)), ("_evidence", _freeze(evidence)),
            ("_availability", _freeze(availability)), ("_incidence", _freeze(incidence)),
            ("_statuses", _freeze(statuses)), ("_guards", _freeze(guards)),
            ("_selectors", MappingProxyType(selectors)), ("_producers", producers),
            ("_consumers", consumers), ("_possible", possible), ("_obligations", obligations),
        ):
            object.__setattr__(self, attr, value)

    @classmethod
    def from_data(cls, snapshot, component_graph, data):
        return cls(snapshot, component_graph, data)

    def _scenario(self, scenario):
        _ref(scenario, self.registry.data["scenarios"], "query.scenario")

    def declared_incidence(self, relation_id):
        """Role-keyed structural arcs, including inactive or unknown guards."""
        _ref(relation_id, self.data["relations"], "query.relation_id")
        return {key: dict(sorted(roles.items())) for key, roles in self._incidence[relation_id].items()}

    def relation_incidence(self, relation_id, scenario):
        """Only definite active arcs. Use declared_incidence and guard_state for alternatives."""
        self._scenario(scenario)
        _ref(relation_id, self.data["relations"], "query.relation_id")
        if self._guards[relation_id].get(scenario) is not True:
            return {"inputs": {}, "outputs": {}}
        return self.declared_incidence(relation_id)

    def guard_state(self, relation_id, scenario):
        """True, False (including out-of-scenario), or None (unknown)."""
        self._scenario(scenario)
        _ref(relation_id, self.data["relations"], "query.relation_id")
        return self._guards[relation_id].get(scenario, False)

    def guard_reads(self, relation_id):
        """Declared exogenous value IDs, not a computed predicate."""
        _ref(relation_id, self.data["relations"], "query.relation_id")
        return self._selectors[relation_id]

    def dependencies(self, scenario):
        """Definite active relation -> producer relations, even in declared cycles.

        An ambiguous possible writer stays visible in coverage; no execution order
        or feasibility is inferred from these indices.
        """
        self._scenario(scenario)
        return {
            rid: tuple(sorted({producer
                 for vid in (*self._incidence[rid]["inputs"].values(), *self._selectors[rid])
                 for producer in self._producers.get((scenario, vid), ())}))
            for rid in sorted(self.data["relations"]) if self._guards[rid].get(scenario) is True
        }

    def coverage(self, scenario):
        """Structural coverage only. Blocked input reachability is not a solver."""
        self._scenario(scenario)
        values, relations = self.data["values"], self.data["relations"]
        vids = sorted(values)
        producers, consumers, possible = (
            {vid: table.get((scenario, vid), ()) for vid in vids}
            for table in (self._producers, self._consumers, self._possible)
        )
        # Guard reads are explicit declarations even when the guard is false
        # or unknown; do not turn them into active computational consumers.
        guard_readers = defaultdict(list)
        for rid in sorted(relations):
            if scenario in self._guards[rid]:
                for vid in self._selectors[rid]:
                    guard_readers[vid].append(rid)
        guard_consumers = {vid: tuple(guard_readers[vid]) for vid in vids}
        value_status = {}
        for vid in vids:
            item = values[vid]
            if scenario not in item["scenarios"]:
                status = "inactive"
            elif item["source"]["kind"] == "quantity":
                status = self._evidence[vid]
            elif possible[vid]:
                status = "blocked_guard"
            elif not producers[vid]:
                status = "missing_producer"
            else:
                status = "derived"
            value_status[vid] = status

        # Keep negative dependencies (missing producer and unknown guard candidates)
        # explicit, and transitively block downstream values without recursion.
        blocked = {vid for vid, status in value_status.items()
                   if status in BLOCKING_EVIDENCE or status in ("blocked_guard", "missing_producer")
                   or (status != "inactive" and self._availability.get(vid, "present") != "present")}
        queue = deque(sorted(blocked))
        blocked_relations = set()
        while queue:
            vid = queue.popleft()
            for rid in consumers[vid]:
                if rid in blocked_relations:
                    continue
                blocked_relations.add(rid)
                for output in self._incidence[rid]["outputs"].values():
                    if output not in blocked:
                        blocked.add(output)
                        queue.append(output)
                        value_status[output] = "blocked_upstream"

        relation_status = {}
        for rid in sorted(relations):
            guard = self._guards[rid].get(scenario, False)
            relation_status[rid] = ("inactive" if guard is False else "unknown_guard" if guard is None
                                    else "blocked_upstream" if rid in blocked_relations else self._statuses[rid])
        required = set(self.data["required_outputs"].get(scenario, ()))
        # B1 requirement/margin/condition/bound state quantities must be seen as
        # actual reads, not merely copied into a value inventory.
        registry = self.registry.data
        required_quantities = set(registry["scenarios"][scenario]["condition_ids"])
        scoped_required = set()
        active_components = set(registry["scenarios"][scenario]["component_ids"])
        for cid in active_components:
            for qid in registry["components"][cid]["states"][scenario]["bindings"].values():
                required_quantities.add(qid)
                scoped_required.add((qid, cid))
        read_values = [values[vid] for vid in vids
                       if values[vid]["source"]["kind"] == "quantity"
                       and (consumers[vid] or guard_consumers[vid])]
        consumed = {value["source"]["id"] for value in read_values}
        scoped_consumed = {(value["source"]["id"], value.get("component_id")) for value in read_values}
        port_consumed = {(value["source"]["id"], value.get("port_id")) for value in read_values}
        unused = (required_quantities - consumed) | {qid for qid, cid in scoped_required - scoped_consumed}
        requirement_consumption = {}
        for reqid, requirement in sorted(registry["requirements"].items()):
            if scenario not in requirement["scenario_ids"]:
                continue
            scope = requirement["scope"]
            qids = {requirement["quantity_id"]}
            if "margin_id" in requirement:
                qids.add(requirement["margin_id"])
            members = _scope_members(scope, self.component_graph) & active_components
            if scope["level"] == "project":
                # Project requirements may enter via a global or a scoped read.
                # Actual allocation adequacy is not assessed in B3.
                missing_targets = {(qid, scope["id"]) for qid in qids - consumed}
            elif scope["level"] == "port":
                missing_targets = {(qid, scope["port"]) for qid in qids
                                   if (qid, scope["port"]) not in port_consumed}
            else:
                # A class default applies to every matching active part. A
                # subsystem may be aggregate; absence of explicit aggregation
                # semantics leaves partial member coverage unresolved, never green.
                missing_targets = {(qid, cid) for qid in qids for cid in members
                                   if (qid, cid) not in scoped_consumed}
            unused.update(qid for qid, target in missing_targets)
            requirement_consumption[reqid] = {
                "scope": scope["level"], "missing_targets": tuple(sorted(missing_targets)),
                "status": ("allocation_review_needed" if missing_targets and scope["level"] == "subsystem"
                           else "unconsumed" if missing_targets else "consumed_not_qualified"),
            }
        obligations = {key: value for (sid, key), value in sorted(self._obligations.items()) if sid == scenario}
        missing = tuple(sorted(vid for vid in required if value_status[vid] == "missing_producer"))
        blocked_outputs = tuple(sorted(required & blocked))
        availability = {vid: self._availability[vid] for vid in vids
                        if scenario in values[vid]["scenarios"] and vid in self._availability}
        return {
            "values": value_status, "relations": relation_status,
            "producers": producers, "consumers": consumers, "possible_producers": possible,
            "guard_consumers": guard_consumers,
            "missing_outputs": missing, "blocked_outputs": blocked_outputs,
            "unused_required_quantities": tuple(sorted(unused)), "obligations": obligations,
            "availability": availability, "requirement_consumption": requirement_consumption,
            # No numeric evaluator or reviewed adapter registry exists in B3.
            # A valid, typed declaration is not evidence of executable support.
            "evaluation_support": {rid: "not_registered" for rid in sorted(relations)},
            "qualification": "not_evaluated",
            "incomplete": bool(blocked or unused or any(status != "bound" for status in obligations.values())
                               or any(status in ("provisional", "fact_linked", "unknown_guard")
                                      for status in relation_status.values())
                               or any(status in ("exploratory", "admitted_limited_evidence")
                                      for status in value_status.values())),
        }
