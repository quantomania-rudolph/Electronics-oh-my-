"""Materialize separate B1–B5 authoring inputs. No engine imports at module load."""
from collections import defaultdict
from copy import deepcopy

DIMENSIONS = {"V": "voltage", "A": "current"}
AUTHORED_INPUTS = {
    "phase_a_rms": "0.75", "phase_b_rms": "0.5", "motor_current": "2",
    "aux_current": "0.25", "load_current": "4", "logic_current": "0.25",
    "monitor_current": "0.05",
}


def assumption(identifier):
    return {"kind": "assumption", "id": identifier,
            "rationale": "Authored test model; supplier wiring is not established."}


def quantity(unit, bounds, key, kind, source=None):
    lower, upper = bounds
    result = dict(unit=unit, lower=lower, upper=upper, kind=kind,
                  source=source or dict(type="assumption", id=key, rationale="Fixture operating point."))
    if lower is not None and lower != upper:
        result["uncertainty"] = dict(symbol=key, realization=key, basis="Closed fixture envelope.")
    return result


def materialize(manifest, case, sources, assertion_digest):
    modes = list(case["scenarios"])
    components = dict(manifest["components"])
    if "carrier" in components:
        if case.get("carrier_check"):
            components["carrier"] = ["Pololu4039", "Pololu4039"]
        else:
            del components["carrier"]
    members = {sid: [cid for cid in components if (sid, cid) != ("failover", "primary")]
               for sid in modes}
    registry = dict(schema_version=1, quantities={}, documents={}, facts={}, components={},
                    requirements={}, scenarios={}, definitions={}, information_requests={})
    for sid in modes:
        registry["scenarios"][sid] = dict(label=sid, mode=sid, condition_ids=[], component_ids=members[sid])
    for cid, (part, variant) in components.items():
        states = {sid: dict(fact_ids=[], quantity_ids=[], bindings={},
                            obligations=dict(relationships={}, invariants={}))
                  for sid in modes if cid in members[sid]}
        registry["components"][cid] = dict(label=cid, part=part, variant=variant, definition=None,
                                           locks={}, states=states)

    part, variant = components["device"]
    kind = "signed" if manifest["family"] == "A4" else "absolute"
    for fact in manifest["facts"]:
        fid, source = fact["id"], fact["source"]
        doc = sources[source]
        registry["documents"]["supplier"] = dict(
            evidence_type="manufacturer", identity=part + " datasheet", revision=doc["revision"],
            sha256=doc["actual"]["sha256"], origin=doc["url"], language="en",
            limitations="Only the cited bare IC or documented module rating applies.",
            part=part, variant=variant)
        bounds = fact["bounds"]
        qid = "q." + fid
        registry["quantities"][qid] = quantity("V", bounds, qid, kind, dict(type="fact", id=fid))
        locator = fact["locator"]
        registry["facts"][fid] = dict(revision=1, document_id="supplier", locator=locator,
                                      original_text=f"Input voltage {bounds[0]} to {bounds[1]} V",
                                      property="input_voltage", quantity_id=qid, part=part,
                                      variant=variant, rating=fact["rating"], scenario_ids=modes,
                                      conditions=fact["conditions"], author="fixture.author")
        digest = assertion_digest(registry, fid)
        registry["facts"][fid]["admission"] = dict(
            status="admitted", reviewer="fixture.synthetic-review", assertion_digest=digest,
            rationale="Synthetic test attestation for this exact source slice.")
        device = registry["components"]["device"]
        lock = device["locks"].setdefault("supplier", dict(revision=doc["revision"],
                                                           sha256=doc["actual"]["sha256"], facts={}))
        lock["facts"][fid] = digest
        for state in device["states"].values():
            state["fact_ids"].append(fid)
            state["quantity_ids"].append(qid)

    for gap in manifest["unbound_evidence"]:
        registry["information_requests"][gap["id"]] = dict(
            question=gap["reason"], owner="fixture.author", severity="critical", status="open",
            quantity_ids=[], blocked_ids=[gap["id"]], dedupe_key=gap["id"])
    if case.get("unknown_guard"):
        registry["information_requests"]["drive.mode"] = dict(
            question="Confirm drive-enable state for the drive scenario.", owner="fixture.author",
            severity="critical", status="open", quantity_ids=[], blocked_ids=["motion_branch"], dedupe_key="drive.mode")

    ports, nets = {}, {}
    part_classes = defaultdict(list)
    inventory = {}
    for cid, (part, _) in components.items():
        part_classes[part].append(cid)
        inventory[cid] = dict(status="unknown" if cid == "carrier" else "declared",
                              rationale="Partial test interface. Carrier rating and pins require evidence.")
    for net in manifest["nets"]:
        net_id, endpoints = net["id"], net["ports"]
        active = net["scenarios"] or modes
        signal = net["signal"]
        domain = "signal" if signal else "power"
        for index, pid in enumerate(endpoints):
            component = pid.split(".")[0]
            role, return_port = manifest["supply_ports"].get(pid, ("passive", None))
            if signal:
                role = "source" if index == 0 else "load"
            if any(pid == pair[1] for pair in manifest["supply_ports"].values()):
                role = "return"
            ports[pid] = dict(component=component, domain=domain, role=role, scenarios=active,
                              required=not (case.get("drop_net") == "return" and role == "return"))
            if return_port is not None:
                ports[pid]["return_port"] = return_port
        if case.get("drop_net") == net_id:
            continue
        record = dict(domain=domain, orientation="directed" if signal else "undirected",
                      endpoints=endpoints, scenarios=active, source=assumption(net_id))
        if signal:
            record.update(tails=endpoints[:1], heads=endpoints[1:])
        nets[net_id] = record
    physical = dict(schema_version=1, project_id=manifest["family"], subsystems={},
                    part_classes=dict(part_classes), port_inventory=inventory, ports=ports, nets=nets)
    if case.get("drop_net") == "feed_b":
        # Only the missing source port is mandatory in this deliberately severed path.
        physical["ports"]["device.in_b"]["required"] = False

    values, relations, adapters = {}, {}, {}
    # Required output policy is independent of the expected result, including when a guard is unknown.
    required = {sid: [] for sid in modes}

    def value(identifier, unit, value_kind, source, component=None):
        values[identifier] = dict(unit=unit, kind=value_kind, scenarios=modes, source=source)
        if component:
            values[identifier]["component_id"] = component

    def assumed(identifier, unit, raw, value_kind, component=None):
        qid = "q." + identifier
        registry["quantities"][qid] = quantity(unit, [raw, raw], qid, value_kind)
        value(identifier, unit, value_kind, dict(kind="quantity", id=qid), component)

    assumed("demand", "V", case["voltage"], kind, "device")
    registry["requirements"]["input_window"] = dict(
        statement="The authored operating point must lie in the documented input window.", revision=1,
        scope=dict(level="component", id="device"), scenario_ids=modes, quantity_id="q.demand",
        comparator="within", severity="critical", owner="fixture.author", source="Fixture bench input",
        definition=None, obligations=dict(relationships={}, invariants={}))
    for fact in manifest["facts"]:
        fid = fact["id"]
        value(fid, "V", kind, dict(kind="quantity", id="q." + fid), "device")

    for item in manifest["relations"]:
        rid, unit, output = item["id"], item["unit"], item["writes"]
        role_kind = kind if unit == "V" else "absolute"
        reads = item["reads"]
        out_role = "total" if item["adapter"] == "current_sum" else "o"
        for input_id in reads.values():
            if input_id not in values:
                assumed(input_id, unit, AUTHORED_INPUTS[input_id], role_kind)
        value(output, unit, role_kind, dict(kind="derived"), "device")
        roles = {role: dict(dimension=DIMENSIONS[unit], kind=role_kind, required=True, direction="input")
                 for role in reads}
        roles[out_role] = dict(dimension=DIMENSIONS[unit], kind=role_kind, required=True, direction="output")
        registry["definitions"][rid] = dict(
            kind="relation", revision=item["revision"], author="fixture.author", description=rid,
            roles=roles, relationships=[], invariants=[])
        relations[rid] = dict(definition=dict(id=rid, revision=item["revision"]), scenarios=modes,
                              bindings={**reads, out_role: output}, scope="device", source=assumption(rid))
        guard = deepcopy(item["guard"])
        if guard is not None:
            altered = case.get("unknown_guard")
            if altered and altered[0] == rid:
                guard[altered[1]] = None
            relations[rid]["guard"] = dict(by_scenario=guard, source=assumption(rid + ".guard"))
        for sid in modes:
            if item["guard"] is None or item["guard"][sid]:
                required[sid].append(output)
        adapters[rid] = dict(operation=item["adapter"], version=1,
                             roles={role: role for role in roles})

    dependency = dict(schema_version=1, values=values, relations=relations, required_outputs=required)
    rule = dict(revision=1, unit="V", kind=kind, predicate="within", equality="inclusive",
                overlap="unknown", rating="recommended", property="input_voltage",
                severity="critical", source="Fixture supplier operating window",
                rationale="Inclusive recommended voltage containment only.")
    pack = dict(schema_version=1, rules={"window": rule}, checks={}, coverage={})
    for sid in modes:
        cid = sid + ".window"
        pack["checks"][cid] = dict(rule="window", revision=1, scenario=sid, component="device",
                                   demand="demand", limits=[case.get("limit", "rating.in")],
                                   requirement="input_window")
        coverage(pack, sid, "check", cid)
        for output in required[sid]:
            coverage(pack, sid, "output", output)
        if case.get("carrier_check"):
            cid = sid + ".carrier"
            pack["checks"][cid] = dict(rule="window", revision=1, scenario=sid, component="carrier",
                                       demand=None, limits=[])
            coverage(pack, sid, "check", cid)
    return registry, physical, dependency, adapters, pack


def coverage(pack, scenario, kind, target):
    pack["coverage"][f"{scenario}.{kind}.{target}"] = dict(
        scenario=scenario, kind=kind, target=target, required=True,
        intent="expected", reason="Frozen fixture coverage target.")
