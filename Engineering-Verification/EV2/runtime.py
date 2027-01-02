"""Side-effect-free application of reviewed catalog records to a B6 design."""
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from catalog import _normalized
from index import digest
from review import validate_overlay
import projection
from translation import artifact_verified, encloses_context, exact, translate


@lru_cache(maxsize=1)
def engine_pin():
    root = Path(__file__).resolve().parent
    sources = ("catalog.py", "catalog_text.py", "catalog.schema.json", "index.py", "review.py", "runtime.py", "translation.py", "guided.py", "census.py", "projection.py")
    return digest({name: sha256((root / name).read_bytes()).hexdigest() for name in sources})


def record_receipt(record):
    review = {key: value for key, value in record["review"].items() if key != "receipt_sha256"}
    return digest(["ev2-record-review@1", _normalized(dict(record, review=review))])


def overlay_receipt(catalog, lock_sha256, overlay):
    normalized = dict(overlay)
    if "policies" in normalized:
        normalized["policies"] = sorted(normalized["policies"])
    if "bindings" in normalized:
        normalized["bindings"] = sorted(normalized["bindings"], key=digest)
    for field in ("classifications", "rule_conditions"):
        if field in normalized:
            normalized[field] = sorted(map(_normalized, normalized[field]), key=digest)
    return digest(["ev2-design-semantics@1", engine_pin(), catalog.summary["semantic_sha256"],
                   lock_sha256, normalized])


def _admission(catalog, record, artifacts, trusted, projections):
    if catalog.packs[catalog.owners[record["pin"]]]["purpose"] == "synthetic":
        return "synthetic_record"
    review = record["review"]
    if review["state"] != "reviewed":
        return "record_" + review["state"]
    receipt = record_receipt(record)
    if review.get("receipt_sha256") != receipt or receipt not in trusted:
        return "record_review_unverified"
    if not all(artifact_verified(source, artifacts) for source in record["sources"]):
        return "record_source_unverified"
    if projection.required(catalog, record) and projections.get(record["pin"]) not in trusted:
        return "numeric_projection_review_unverified"
    return None


def _subjects(design, catalog, overlay):
    scenario = design["scenario"]
    graph, registry, deps = (design[key] for key in ("component_graph", "registry", "dependency_graph"))
    part_variants = defaultdict(dict)
    for pin, variant in catalog.records["variants"].items():
        part_variants[(variant["part"], variant["variant"])][pin] = variant
    active = registry["scenarios"][scenario]["component_ids"]
    components = registry["components"]
    result = {("design", graph["project_id"]): {"classes": set(), "roles": set(), "variants": set()}}

    def component_variants(owner):
        part = components[owner]
        # Require a common pinned manufacturer document in addition to text identity.
        # Competing variant records do not establish a unique variant pin.
        pinned = {(entry["sha256"], entry["revision"]) for entry in part["locks"].values()}
        variants = {pin for pin, record in part_variants[(part["part"], part["variant"])].items()
                    if any((source["sha256"], source["revision"]) in pinned for source in record["sources"])}
        return variants if len(variants) == 1 else set()

    for owner in active:
        part = components[owner]
        classes = {part["part"]}
        if part["definition"]:
            classes.add(part["definition"]["id"])
        result["component", owner] = {"classes": classes, "roles": set(), "variants": component_variants(owner)}
    for scope, field in (("port", "ports"), ("net", "nets")):
        for key, entry in graph[field].items():
            if scenario not in entry["scenarios"]:
                continue
            classes = {entry["domain"]}
            if scope == "port":
                roles = {entry["role"]}
                variants = component_variants(entry["component"])
            else:
                roles, variants = set(), set()
            result[scope, key] = {"classes": classes, "roles": roles, "variants": variants}
    for key, relation in deps["relations"].items():
        if scenario in relation["scenarios"]:
            result["relation", key] = {"classes": {relation["definition"]["id"]}, "roles": set(), "variants": set()}
    for item in overlay.get("classifications", ()):
        details = result.get((item["scope"], item["subject"]))
        if details is None:
            raise ValueError("classification requires a declared, scenario-active subject")
        for field in ("classes", "roles"):
            if field in item:
                details[field].update(item[field])
                details.setdefault("complete", set()).add(field)
        conditions = details.setdefault("conditions", {})
        for name, value in item.get("conditions", {}).items():
            if name in conditions and conditions[name] != value:
                raise ValueError(f"conflicting reviewed conditions for {item['subject']}: {name}")
            conditions[name] = value
        if "reverse_flow" in item:
            if item["scope"] != "net" or ("reverse_flow" in details and details["reverse_flow"] != item["reverse_flow"]):
                raise ValueError(f"conflicting or non-net reverse state for {item['subject']}")
            details["reverse_flow"] = item["reverse_flow"]
    records = catalog.records["rules"] | catalog.records["dependencies"]
    for item in overlay.get("rule_conditions", ()):
        record = records.get(item["pin"])
        details = result.get((item["scope"], item["subject"]))
        if record is None or details is None or record["selector"]["scope"] != item["scope"]:
            raise ValueError("rule conditions require an exact pin and its active subject scope")
        scoped_conditions = details.setdefault("rule_conditions", {})
        if item["pin"] in scoped_conditions:
            raise ValueError("duplicate rule conditions for the subject")
        general = details.get("conditions", {})
        if any(general[name] != value for name, value in item["conditions"].items() if name in general):
            raise ValueError("rule conditions conflict with a subject-wide condition")
        scoped_conditions[item["pin"]] = item["conditions"]
    return result


def _applies(record, details, mode):
    from component_graph import DOMAINS, ROLES

    selector = record["selector"]
    unknown = False
    for facet, allowed in selector.items():
        if facet == "scope":
            continue
        observed = {mode} if facet == "scenario_modes" else details[facet]
        if observed.intersection(allowed):
            continue
        closed = (facet in ("scenario_modes", "variants") or facet in details.get("complete", ())
                  or (selector["scope"] in ("port", "net") and facet == "classes" and set(allowed) <= set(DOMAINS))
                  or (selector["scope"] == "port" and facet == "roles" and set(allowed) <= set(ROLES)))
        if observed and closed:
            return False, "selector_mismatch:" + facet
        unknown = True
    if unknown:
        return None, "selector_context_missing"
    # A condition shared by all inputs is an applicability guard. Other
    # conditions constrain only the named input's binding.
    input_conditions = [set(slot.get("conditions", {}).items()) for slot in record["bindings"].values()]
    common_conditions = {(key, value) for key, value in set.intersection(*input_conditions)
                         if key != "reverse_link"}
    observed = details.get("conditions", {}) | details.get("rule_conditions", {}).get(record["pin"], {})
    for key, required in sorted(common_conditions):
        if key in observed and observed[key] != required:
            return False, "guard_false:" + key
    for key, _ in sorted(common_conditions):
        if key not in observed:
            return None, "guard_unknown:" + key
    return True, "selector_matched"


def _in_scope(design, entry, scope, subject, value):
    graph = design["component_graph"]
    deps = design["dependency_graph"]
    if scope == "design":
        return entry.get("component_id") is None and subject == graph["project_id"]
    if scope == "component":
        return entry.get("component_id") == subject and "port_id" not in entry
    if scope == "port":
        return entry.get("port_id") == subject
    if scope == "net":
        return entry.get("port_id") in graph["nets"][subject]["endpoints"]
    return value in deps["relations"][subject]["bindings"].values()


def lineage_pin(trace, value):
    """Pin the entire transitive B4 value/producer/guard slice, with exact bounds."""
    pending, visited = [value], {}
    while pending:
        current = pending.pop()
        if current in visited:
            continue
        data = trace["provenance"].get(current)
        if data is None or current not in trace["values"]:
            return None
        visited[current] = [data, trace["values"][current]]
        pending.extend(data.get("inputs", {}).values())
        pending.extend(data.get("guard_reads", ()))
    return digest(["ev2-derived-lineage@1", value, visited])


def _reverse_flow(design, trace, key, declaration):
    if declaration is None or declaration["state"] == "unknown":
        return None, "reverse_drive_state_unknown"
    if declaration["state"] == "inactive":
        return False, "reverse_drive_explicitly_inactive"
    graph = design["component_graph"]
    net = graph["nets"].get(key)
    if net is None or net["domain"] != "power" or trace is None:
        return None, "reverse_incidence_or_trace_unavailable"
    driver, absorber = declaration["driver"], declaration["absorber"]
    participants = declaration["participants"]
    if (participants.keys() != set(net["endpoints"])
            or {port for port, state in participants.items() if state == "driving"} != {driver}
            or participants.get(absorber) != "absorbing"):
        return None, "reverse_participation_unverified"
    forward_sources = [port for port in net["endpoints"] if graph["ports"][port]["role"] == "source"]
    if (driver == absorber or driver not in net["endpoints"] or forward_sources != [absorber]
            or graph["ports"][driver]["role"] not in ("load", "bidirectional")):
        return None, "reverse_incidence_mismatch"
    value_id = declaration["drive_value"]
    value = design["dependency_graph"]["values"].get(value_id)
    if (value is None or value.get("port_id") != driver or value["unit"] != "V"
            or value["kind"] != "absolute" or design["scenario"] not in value["scenarios"]
            or declaration["lineage_sha256"] != lineage_pin(trace, value_id)):
        return None, "reverse_drive_lineage_unverified"
    return True, "reverse_drive_verified"


_REVERSE_PORTS = {
    "rail_reverse_source_voltage": "driver",
    "rail_reverse_source_current_envelope": "driver",
    "rail_reverse_sink_voltage_envelope": "absorber",
    "rail_reverse_sink_current_draw": "absorber",
    "rail_forward_source_voltage": "absorber",
}


def _binding_origin(design, trace, assertion, entry, concept, translations):
    value = assertion["value"]
    info = trace["provenance"].get(value)
    if info is None:
        return None
    source = entry["source"]
    if assertion["origin"] == "reviewed_derived":
        if source["kind"] == "derived" and info["source"] == "derived":
            lineage = lineage_pin(trace, value)
            if lineage is not None and lineage == assertion.get("lineage_sha256"):
                return dict(info, lineage_sha256=lineage)
        return None
    if source["kind"] != "quantity":
        return None
    registry = design["registry"]
    quantity = registry["quantities"][source["id"]]
    fact_ref = quantity["source"]
    if fact_ref["type"] != "fact":
        return None
    fact = registry["facts"][fact_ref["id"]]
    if (fact.get("admission", {}).get("status") != "admitted"
            or fact["rating"] != concept["context"]["rating"]
            or fact["rating"] == "typical"
            or fact["property"] != assertion.get("property")):
        return None
    observation = translations.get(digest(assertion))
    doc = registry["documents"][fact["document_id"]]
    if (observation is None or observation["concept"] != concept["pin"]
            or observation["subject"] != assertion["subject"] or observation["scope"] != assertion["scope"]
            or observation["scenario"] != design["scenario"] or observation["context"] != assertion["context"]
            or observation["source"]["sha256"] != doc["sha256"]
            or observation["source"]["revision"] != doc["revision"]
            or observation["source"]["uri"] != doc["origin"]
            or observation["source"]["locator"] != fact["locator"]
            or tuple(map(exact, observation["bounds"])) != tuple(map(exact, trace["values"][value]))):
        return None
    return dict(info, fact=fact_ref["id"], document=fact["document_id"], translation=observation)


def _related(design, scope, subject, target_scope, target, value):
    graph = design["component_graph"]
    if scope == target_scope:
        return subject == target
    if scope == "relation":
        return value in design["dependency_graph"]["relations"][subject]["bindings"].values()
    if scope == "port":
        port = graph["ports"][subject]
        if target_scope == "component":
            return target == port["component"]
        if target_scope == "net":
            return subject in graph["nets"][target]["endpoints"]
    if target_scope == "port":
        if scope == "component":
            return graph["ports"][target]["component"] == subject
        if scope == "net":
            return target in graph["nets"][subject]["endpoints"]
    return False


def _bind(catalog, design, trace, overlay, slot, subject_scope, subject, subjects, translations, value_id=None):
    if trace is None:
        return {"state": "missing", "reason": "ev1_source_or_propagation_unavailable"}
    concept = catalog.records["concepts"][slot["concept"]]
    hits = {}
    unavailable = []
    for item in sorted(overlay.get("bindings", ()), key=digest):
        value = item["value"]
        target = item["subject"]
        if value_id is not None and value != value_id:
            continue
        if ((item["scope"], item["role"], item["concept"], item["origin"])
                != (slot["scope"], slot["subject_role"], slot["concept"], slot["origin"])
                or (slot["scope"], target) not in subjects
                or not _related(design, subject_scope, subject, slot["scope"], target, value)):
            continue
        variants = subjects[slot["scope"], target]["variants"]
        entry = design["dependency_graph"]["values"].get(value)
        if (entry is None or design["scenario"] not in entry["scenarios"]
                or (entry["unit"], entry["kind"]) != (concept["unit"], concept["context"]["kind"])
                or not _in_scope(design, entry, slot["scope"], target, value)):
            unavailable.append({"value": value, "reason": "wrong_graph_scope_or_type"})
            continue
        context = item["context"]
        if "reverse_link" in slot.get("conditions", {}):
            flow = subjects[subject_scope, subject].get("reverse_flow", {})
            endpoint = _REVERSE_PORTS.get(slot["subject_role"])
            if (flow.get("state") != "active" or not endpoint or not flow.get(endpoint)
                    or entry.get("port_id") != flow[endpoint]
                    or (slot["subject_role"] == "rail_reverse_source_voltage" and value != flow["drive_value"])):
                unavailable.append({"value": value, "reason": "reverse_endpoint_binding_mismatch"})
                continue
        if not variants and "component_id" in entry and ("component", entry["component_id"]) in subjects:
            variants = subjects["component", entry["component_id"]]["variants"]
        if (not encloses_context(context, concept["context"])
                or not encloses_context(context, {key: slot[key] for key in ("conditions", "variant") if key in slot})
                or ("variant" in context and context["variant"] not in variants)):
            unavailable.append({"value": value, "reason": "wrong_or_missing_semantic_context"})
            continue
        provenance = _binding_origin(design, trace, item, entry, concept, translations)
        if provenance is None or value not in trace["values"]:
            unavailable.append({"value": value, "reason": "unavailable_or_unreviewed_lineage"})
            continue
        details = {"bounds": trace["values"][value], "provenance": provenance, "scope": slot["scope"],
                   "subject": target, "concept": slot["concept"], "context": context}
        if value in hits and hits[value] != details:
            unavailable.append({"value": value, "reason": "conflicting_binding_assertions"})
        hits[value] = details
    if len(hits) > 1 or (hits and unavailable):
        return {"state": "ambiguous", "values": sorted(hits), "unavailable": unavailable}
    if not hits:
        return {"state": "missing", "unavailable": unavailable}
    value, details = next(iter(hits.items()))
    return {"state": "bound", "value": value, **details}


def _dependency(design, record, key, inputs, outputs):
    relation = design["dependency_graph"]["relations"][key]
    definition = relation["definition"]
    if f"{definition['id']}@{definition['revision']}" != record["definition"]:
        return "wrong_relation_definition"
    adapter = design["adapters"][definition["id"]]
    if adapter["kind"] != "standard" or adapter["operation"] != record["operator"]:
        return "wrong_relation_operator"
    template = design["registry"]["definitions"][definition["id"]]
    from propagation import _role_map

    effective = _role_map(template, adapter["operation"], adapter.get("roles"))
    # Catalog v1 source operands use the preset's named positions. Native
    # adapters may remap these positions, but that does not change the source.
    if effective != {name: name for name in inputs.keys() | outputs.keys()}:
        return "wrong_relation_operand_mapping"
    if any(template["roles"].get(name, {}).get("direction") != direction
           for direction, bound in (("input", inputs), ("output", outputs)) for name in bound):
        return "wrong_relation_role_direction"
    bound = {name: entry["value"] for name, entry in (inputs | outputs).items()}
    if relation["bindings"] != bound:
        return "wrong_relation_role_binding"
    if any(entry["provenance"].get("relation_id") != key for entry in outputs.values()):
        return "wrong_relation_producer"
    return "declared_relation_verified"


def _numeric_domain(record, expr, demand, limit):
    demand_conditions = record["bindings"][expr["demand"]].get("conditions", {})
    limit_name = expr["limit"].get("binding")
    limit_conditions = record["bindings"][limit_name].get("conditions", {}) if limit_name else {}
    if demand_conditions.get("stress_basis") == "nonnegative_dc_dissipation_magnitude" and demand.lo < 0:
        return "nonnegative_magnitude_unverified"
    positive = "positive_and_applicable_at_local_thermal_and_mounting_conditions"
    if positive in (demand_conditions.get("rating_basis"), limit_conditions.get("rating_basis")) and limit.lo <= 0:
        return "positive_rating_unverified"
    point = "reviewed_point_endpoints_of_matching_scenario"
    if ((demand_conditions.get("projection_basis") == point and demand.lo != demand.hi)
            or (limit_conditions.get("projection_basis") == point and limit.lo != limit.hi)):
        return "point_projection_unverified"
    return None


def compare_bound_intervals(record, demand_bounds, limit_bounds):
    """Evaluate only the numeric predicate. The caller must establish admission and binding."""
    from checks import _compare
    from propagation import DomainError, Interval

    if demand_bounds is None or limit_bounds is None:
        return "UNKNOWN", "rule_binding_unresolved"
    expression = record["expression"]
    try:
        demand = Interval(*map(exact, demand_bounds))
        limit = Interval(*map(exact, limit_bounds))
    except (TypeError, ValueError, DomainError):
        return "UNKNOWN", "exact_arithmetic_budget"
    domain_issue = _numeric_domain(record, expression, demand, limit)
    if domain_issue:
        return "UNKNOWN", domain_issue
    return _compare(demand, limit, expression["op"], expression["equality"], expression["overlap"])


def _compute(catalog, design, trace, facts, record, scope, subject, subjects, rule, translations, explicit=None):
    relation = design["dependency_graph"]["relations"].get(subject) if scope == "relation" else None
    role_values = relation["bindings"] if not rule and relation is not None else {}
    if not rule and (relation is None or role_values.keys() != (record["bindings"].keys() | record["outputs"].keys())):
        return "UNKNOWN", "dependency_role_inventory_mismatch", {}, {}

    if not rule and explicit is not None and all(value is not None for value in explicit.values()) and explicit != role_values:
        return "UNKNOWN", "explicit_dependency_binding_mismatch", {}, {}
    chosen = role_values if explicit is None else explicit

    def resolve(slots):
        return {key: ({"state": "missing", "reason": "explicit_operand_missing"}
                      if explicit is not None and chosen[key] is None else
                      _bind(catalog, design, trace, facts, slot, scope, subject, subjects,
                            translations, chosen.get(key))) for key, slot in sorted(slots.items())}

    bindings = resolve(record["bindings"])
    if not rule:
        outputs = resolve(record["outputs"])
        if scope != "relation" or any(item["state"] != "bound" for item in (*bindings.values(), *outputs.values())):
            return "UNKNOWN", "dependency_binding_unresolved", bindings, outputs
        reason = _dependency(design, record, subject, bindings, outputs)
        return ("PASS" if reason == "declared_relation_verified" else "UNKNOWN"), reason, bindings, outputs
    if any(item["state"] != "bound" for item in bindings.values()):
        return "UNKNOWN", "rule_binding_unresolved", bindings, {}
    expr = record["expression"]
    limit = expr["limit"]
    if "binding" in limit:
        limit_binding = bindings[limit["binding"]]
        demand_binding = bindings[expr["demand"]]
        demand_quantity = demand_binding["provenance"].get("quantity_id")
        if (limit_binding["value"] == demand_binding["value"]
                or (demand_quantity is not None and demand_quantity == limit_binding["provenance"].get("quantity_id"))):
            return "UNKNOWN", "same_value_bound_to_distinct_operands", bindings, {}
        bounds = limit_binding["bounds"]
        limit_concept = limit_binding["concept"]
    else:
        bounds = [limit["lo"], limit["hi"]]
        limit_concept = limit["concept"]
    limit_rating = catalog.records["concepts"][limit_concept]["context"]["rating"]
    evidence_ratings = {"guaranteed", "recommended", "absolute_maximum"}
    computed_limit = ("binding" in limit and limit_rating == "model_derived"
                      and bindings[limit["binding"]]["provenance"]["source"] == "derived")
    if limit_rating not in evidence_ratings and not computed_limit:
        return "UNKNOWN", "unsupported_limit_rating", bindings, {}
    limit_context = catalog.records["concepts"][limit_concept]["context"]
    if "binding" in limit:
        limit_context = bindings[limit["binding"]]["context"]
    if not encloses_context(
        bindings[expr["demand"]]["context"],
        {key: value for key, value in limit_context.items()
         if key in ("conditions", "time_basis") or (key == "variant" and "concept" in limit)},
    ):
        return "UNKNOWN", "limit_context_unresolved", bindings, {}
    status, reason = compare_bound_intervals(record, bindings[expr["demand"]]["bounds"], bounds)
    return status, reason, bindings, {}


def run(catalog, design, *, artifacts=None, catalog_artifacts=None, overlay=None,
        trusted_receipts=(), cache=None, expected_lock=None, workflow=None, submissions=None, application=None,
        expected_census=None, census_receipt=None, projection_claims=None):
    """Execute a validated B6 design and then evaluate pinned catalog records."""
    from verification import run as run_ev1

    supplied = {} if artifacts is None else artifacts
    options = {} if workflow is None else {"workflow": workflow}
    upstream = run_ev1(design, artifacts=supplied, cache=cache, submissions=submissions, **options)
    lock = {"schema_version": "ev2.application@1", "engine_sha256": engine_pin(),
            "ev1_lock_sha256": upstream["lock_sha256"], "catalog_semantic_sha256": catalog.summary["semantic_sha256"],
            "pack_sha256": {pin: item["sha256"] for pin, item in catalog.summary["packs"].items()}}
    if application is not None:
        import census
        from guided import approval_subject, inventory, selections

        known_subjects = _subjects(design, catalog, {})
        census_pin, census_verified, expected = census.prepare(
            catalog, upstream["lock_sha256"], design["scenario"], known_subjects, expected_census, census_receipt)
        explicit = selections(catalog, design, application)
        selection_pin = approval_subject(catalog, upstream["lock_sha256"], application, overlay or {},
                                         census_pin if census_verified else None)
        if census_verified:
            lock["expected_census_sha256"] = census_pin
        lock["guided_application_sha256"] = selection_pin
    else:
        if expected_census is not None or census_receipt is not None:
            raise ValueError("expected census requires a guided application")
        explicit, selection_pin = None, None
        census_pin, census_verified, expected = None, False, []
    projections = projection.prepare(catalog, projection_claims)
    if projections:
        lock["numeric_projection_subjects"] = projections
    lock_sha256 = digest(lock)
    if expected_lock is not None and expected_lock != lock_sha256:
        raise ValueError("EV2 application lock mismatch")
    by_hash = {} if catalog_artifacts is None else dict(catalog_artifacts)
    for doc_id, state in upstream["source_artifacts"].items():
        if state["state"] == "verified":
            source = design["registry"]["documents"][doc_id]
            by_hash[source["sha256"]] = supplied[doc_id]
    trusted = frozenset(trusted_receipts)
    overlay = {} if overlay is None else overlay
    validate_overlay(overlay)
    overlay_subject = overlay_receipt(catalog, upstream["lock_sha256"], overlay)
    selection_verified = selection_pin is None or selection_pin in trusted
    review_ok = not overlay or overlay_subject in trusted
    facts = overlay if review_ok else {}
    unknown_policies = set(facts.get("policies", ())) - catalog.records["policies"].keys()
    if unknown_policies:
        raise ValueError(f"unknown policy pins: {sorted(unknown_policies)}")
    subjects = _subjects(design, catalog, facts)
    if explicit is not None:
        for _, scope, key in explicit:
            if (scope, key) not in subjects:
                raise ValueError(f"selection requires an active graph subject: {scope}/{key}")
    coverage_inventory = inventory(design, application, explicit, subjects) if explicit is not None else []
    diagnostics, census_open = (census.reconcile(expected, coverage_inventory, census_verified)
                                if explicit is not None else ({}, []))
    translations = {}
    translated = []
    for assertion in sorted(facts.get("bindings", ()), key=digest):
        if "observation" in assertion:
            item = translate(catalog, assertion["observation"], artifacts=by_hash, trusted_observations=trusted)
            translated.append(item)
            if item["state"] == "mapped":
                translations[digest(assertion)] = item
    records = catalog.records
    soft = {}
    for candidate in catalog.soft_candidates:
        if digest(["ev2-soft-review@1", catalog.summary["semantic_sha256"], candidate]) not in trusted:
            soft.update({pin: candidate["family"] for group in candidate["groups"]
                         for pin in catalog.duplicate_groups[group]})
    mode = design["registry"]["scenarios"][design["scenario"]]["mode"]
    trace_sources = defaultdict(list)
    for pin, pack in sorted(catalog.packs.items()):
        for entry in pack["import"]["trace"]:
            if entry["decision"] == "duplicate":
                trace_sources[entry["target"]].append({"pack": pin, **entry})
    revisions = defaultdict(set)
    for table in (records["rules"], records["dependencies"]):
        for pin in table:
            revisions[pin.split("@", 1)[0]].add(pin)
    ambiguous_versions = {pin for variants in revisions.values() if len(variants) > 1 for pin in variants}
    evaluations = []
    requests = []
    consumed = Counter()
    groups = [(groups, True) for groups in catalog.duplicate_groups.values()]
    groups.extend(((pin,), False) for pin in sorted(records["dependencies"]))
    if explicit is not None:
        group_by_pin = {pin: pins for pins, _ in groups for pin in pins}
        requested = {}
        for pin, scope, subject in sorted(explicit):
            identity = group_by_pin[pin], scope, subject
            if identity in requested:
                raise ValueError(f"duplicate equivalent selection for {subject}")
            requested[identity] = pin
        groups = [((pin,), pin in records["rules"]) for pin in sorted({key[0] for key in explicit})]
    for pins, rule in groups:
        table = records["rules" if rule else "dependencies"]
        admissions = {pin: _admission(catalog, table[pin], by_hash, trusted, projections) for pin in pins}
        usable = next((pin for pin in pins if admissions[pin] is None), pins[0])
        record = table[usable]
        selector = record["selector"]
        for (scope, key), details in sorted(subjects.items()):
            if scope != selector["scope"]:
                continue
            chosen = None
            if explicit is not None:
                chosen = explicit.get((usable, scope, key))
                if chosen is None:
                    continue
            applies, reason = _applies(record, details, mode)
            if applies and any("reverse_link" in slot.get("conditions", {}) for slot in record["bindings"].values()):
                applies, reason = _reverse_flow(design, upstream["trace"], key, details.get("reverse_flow"))
            outcome, inputs, outputs = "UNKNOWN", {}, {}
            policy = record.get("policy")
            if applies is not False and policy and policy not in facts.get("policies", ()):
                applies, reason = ((False, "policy_not_selected") if "policies" in facts
                                   else (None, "policy_selection_unverified"))
            if applies is False:
                outcome = "N/A"
            elif applies is True:
                blocker = admissions[usable]
                if explicit is None and any(pin in ambiguous_versions for pin in pins):
                    blocker = "record_revision_selection_required"
                if usable in soft:
                    blocker = "soft_duplicate_review_required"
                if policy and not all(artifact_verified(s, by_hash) for s in records["policies"][policy]["sources"]):
                    blocker = "policy_source_unverified"
                cycle_policy = projection.policy_subject(selection_pin, usable, scope, key)
                if (projection.requires_cycle_policy(usable) and not blocker
                        and (cycle_policy is None or cycle_policy not in trusted)):
                    blocker = "named_cycle_policy_unverified"
                if not selection_verified:
                    blocker = "guided_application_approval_missing_or_stale"
                if blocker:
                    reason = blocker
                    # Keep discovery diagnostic. Candidate checks do not reach the comparator.
                    if rule:
                        inputs = {
                            slot: ({"state": "missing", "reason": "explicit_operand_missing"}
                                   if chosen is not None and chosen[slot] is None else
                                   _bind(catalog, design, upstream["trace"], facts, spec, scope, key,
                                         subjects, translations, chosen[slot] if chosen is not None else None))
                            for slot, spec in sorted(record["bindings"].items())
                        }
                else:
                    outcome, reason, inputs, outputs = _compute(catalog, design, upstream["trace"],
                                                                facts, record, scope, key, subjects, rule, translations, chosen)
            if outcome == "PASS":
                consumed.update(item["value"] for item in inputs.values())
            required = not rule or record["severity"] == "blocking"
            results = {"pin": usable, "aliases": list(pins), "admission": admissions, "subject": key, "scope": scope,
                       "scenario": design["scenario"], "applicability": applies, "outcome": outcome,
                       "reason": reason, "required": required, "bindings": inputs, "outputs": outputs,
                       "review_subject": record_receipt(record),
                       "sources": [{"pin": pin, "sources": table[pin]["sources"],
                                    "duplicate_imports": trace_sources[pin]} for pin in pins]}
            evaluations.append(results)
            if required and outcome == "UNKNOWN":
                requests.append({key: results[key] for key in ("pin", "scope", "subject", "scenario", "reason")})
    coverage = (upstream["b5"] or {}).get("semantic", {}).get("coverage", {})
    unconsumed = sorted(
        key for key, requirement in design["registry"]["requirements"].items()
        if design["scenario"] in requirement["scenario_ids"]
        and coverage.get("requirements", {}).get(key, {}).get("status") != "CONSUMED_BY_CHECK"
    )
    selected_results = {(item["pin"], item["scope"], item["subject"]): item["outcome"] for item in evaluations}
    semantic = census_verified and expected_census["version"] == "ev2.census@2"
    family_evidence = (census.evidence_states(expected, coverage_inventory, census_verified, explicit,
                                             selected_results, semantic=semantic) if explicit is not None else [])
    semantic_status = census.evidence_status(family_evidence, semantic) if explicit is not None else None
    unresolved = {census.key(row) for row in coverage_inventory if row["state"] == "unresolved"}
    open_critical = [row for row in family_evidence if row["critical"] and
                     (row["state"] not in ("discharged", "excluded") if census_verified else census.key(row) in unresolved)]
    open_requirements = sorted(set(application["open_requirements"])) if application is not None else []
    if (upstream["status"] == "blocked" or not review_ok or not selection_verified
            or (application is not None and (semantic_status != "discharged" or any(diagnostics.values())))
            or open_requirements or open_critical or requests or unconsumed or any(
        item["required"] and item["outcome"] == "FAIL" for item in evaluations
    )):
        status = "blocked"
    else:
        status = "declared_checks_satisfied"
    result = {"status": status, "qualification": "not_evaluated", "upstream": upstream,
              "audit_lock": lock, "lock_sha256": lock_sha256,
              "catalog": catalog.summary, "overlay_review_subject": overlay_subject,
              "overlay_verified": review_ok, "evaluations": evaluations, "translations": translated,
              "soft_duplicate_candidates": catalog.soft_candidates, "missing_information": requests,
              "unconsumed_requirements": unconsumed, "consumed_value_ids": sorted(consumed),
              "coverage": {
                  "outcomes": dict(Counter(row["outcome"] for row in evaluations)),
                  "shared_value_reads": {value: count for value, count in sorted(consumed.items()) if count > 1},
              },
              "term_dispositions": {pin: records["terms"][pin]["state"] for pin in sorted(records["terms"])}}
    if explicit is not None:
        evidence_by_key = {census.key(row): row["state"] for row in family_evidence}
        disclosed = [{**row, "semantic_state": evidence_by_key[census.key(row)],
                      "outcomes": {pin: selected_results.get((pin, row["scope"], row["subject"]), "UNKNOWN")
                                   for pin in row["pins"]}} for row in coverage_inventory]
        expected_keys = {census.key(row) for row in expected}
        opened = {census.key(row): row for row in open_critical
                  if not census_verified or census.key(row) in expected_keys}
        for row in census_open:
            opened[census.key(row)] = row | {"state": "unresolved", "reason": "expected_census_gap"}
        result["guided"] = {"family_evidence": family_evidence, "semantic_coverage_status": semantic_status,
                            "expected_census_subject": census_pin, "census_verified": census_verified,
                            "census_diagnostics": diagnostics, "approval_subject": selection_pin, "approval_verified": selection_verified,
                            "open_requirements": open_requirements, "coverage_inventory": disclosed,
                            "open_critical_families": [opened[key] for key in sorted(opened)],
                            "coverage_status": ("unassessed" if not census_verified else "mismatch"
                                                if any(diagnostics.values()) else "review_pending"
                                                if not selection_verified else "reconciled_census_scope")}
    return dict(result, report_sha256=digest(result))
