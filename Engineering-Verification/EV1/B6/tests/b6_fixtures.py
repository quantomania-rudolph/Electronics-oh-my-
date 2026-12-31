"""Worker-authored graph examples over previously pinned manufacturer evidence."""
from copy import deepcopy
from hashlib import sha256

from b2_fixtures import add_component, header, inventory, net, port, rebind
from b3_fixtures import derived, leaf, relation, source_chain
from b4_fixtures import SOURCE_CHAIN_ADAPTERS
from checks import plain
from component_graph import ComponentGraph
from fixtures import approve, locks_for, q, requirement, source_registry, state
from registry import RegistrySnapshot

EMPTY_PACK = {"schema_version": 1, "rules": {}, "checks": {}, "coverage": {}}
MODEL_EVIDENCE = b"Synthetic external-model trace fixture; no measurement or simulator output.\n"
SECTORS = {
    "motion": ("drv8876", "motor", "motor.vm", "VM", "24", ["9/2", "37"]),
    "power": ("tps54302", "power", "power.vin", "VIN", "12", ["9/2", "28"]),
    "sensing": ("ina226", "sensor", "sensor.vs", "VS", "3.3", ["27/10", "11/2"]),
}


def bundle(snapshot, physical, dependency, presets=(), pack=None):
    return {"schema_version": 1, "registry": plain(snapshot.data), "component_graph": plain(physical.data),
            "dependency_graph": plain(dependency), "scenario": "normal", "external_models": {},
            "check_pack": deepcopy(EMPTY_PACK if pack is None else pack),
            "adapters": {rid: {"kind": "standard", "version": 1, "operation": operation,
                               **({"roles": roles} if roles is not None else {})}
                         for rid, (operation, roles) in dict(presets).items()},
            "source_pins": {did: {key: doc[key] for key in ("revision", "sha256")}
                            for did, doc in snapshot.data["documents"].items()}}


def repin(design):
    snapshot = RegistrySnapshot.from_data(design["registry"])
    design["component_graph"]["registry_digest"] = snapshot.digest
    physical = ComponentGraph.from_data(snapshot, design["component_graph"])
    design["dependency_graph"].update(registry_digest=snapshot.digest, component_graph_digest=physical.digest)
    return snapshot


def vertical(sector, *, demand=None, derived_demand=False):
    did, cid, fid, prop, normal, _ = SECTORS[sector]
    snapshot, _, _ = source_chain()
    registry = plain(snapshot.data)
    original = source_registry()
    registry["documents"] = {did: original["documents"][did]} if did in original["documents"] else {}
    selected_facts = {fid: original["facts"][fid]} if fid in original["facts"] else {}
    registry["facts"] = selected_facts
    quantities = {"q." + fid: original["quantities"]["q." + fid]} if selected_facts else {}
    registry["quantities"] = quantities
    registry["components"] = {}
    registry["scenarios"]["normal"]["component_ids"] = []
    add_component(registry, "rail")
    rating = "recommended"
    if sector == "sensing":
        part, variant = "INA226", "INA226AIDGSR"
        registry["documents"][did] = dict(
            evidence_type="manufacturer", identity="INA226 datasheet", revision="SBOS547C",
            sha256="d47ac326aebaaa45c5502c2a1000c8441e37808e8d3a0c961f8349827e705dcb",
            origin="https://www.ti.com/lit/ds/symlink/ina226.pdf", language="en", part=part, variant=variant,
            limitations="Named VS range at stated electrical-characteristics conditions only.")
        rating = "guaranteed"
        selected_facts[fid] = dict(
            revision=1, document_id=did, locator="§5.5 continued, p6, POWER SUPPLY operating supply range",
            original_text="Operating supply range 2.7 to 5.5 V", property=prop, quantity_id="q." + fid,
            part=part, variant=variant, rating=rating, scenario_ids=["normal"], author="fixture.author",
            conditions="Table header: TA=25°C, VIN+=12 V, VSENSE=0 mV, VVBUS=12 V; VS swept for range.")
        quantities["q." + fid] = q("V", "2.7", "5.5", key=fid, source={"type": "fact", "id": fid})
        approve(registry, fid)
    else:
        doc = registry["documents"][did]
        part, variant = doc["part"], doc["variant"]
    add_component(registry, cid, part=part)
    registry["components"][cid].update(variant=variant, locks=locks_for(registry, [fid]),
                                       states={"normal": state([fid], ["q." + fid])})
    voltage = demand or normal
    quantities["q.demand"] = q("V", voltage, voltage, key="sector.demand")
    registry["requirements"]["rail"] = requirement("q.demand", {"level": "component", "id": cid})
    registry["requirements"]["rail"].update(source="Synthetic rail envelope", severity="material")
    snapshot = RegistrySnapshot.from_data(rebind(registry))
    physical = header(snapshot)
    inventory(physical, snapshot)
    physical["ports"] = {
        "rail.pos": port("rail", "source", return_port="rail.gnd"),
        "rail.gnd": port("rail", "return"),
        cid + ".supply": port(cid, "load", return_port=cid + ".gnd"),
        cid + ".gnd": port(cid, "return"),
    }
    physical["nets"] = {"supply": net("synthetic.supply", ["rail.pos", cid + ".supply"]),
                        "return": net("synthetic.return", ["rail.gnd", cid + ".gnd"])}
    physical = ComponentGraph.from_data(snapshot, physical)
    dependency = dict(schema_version=1, registry_digest=snapshot.digest, component_graph_digest=physical.digest,
                      values={}, relations={}, required_outputs={"normal": ["rail.copy"]})
    leaf(dependency, "rating", "q." + fid, component=cid)
    leaf(dependency, "rail.demand", "q.demand", component=cid)
    derived(dependency, "rail.copy", component=cid)
    relation(dependency, "allocate", "identity", {"i": "rail.demand", "o": "rail.copy"}, scope=cid)
    check = {"rule": "voltage", "revision": 1, "scenario": "normal", "component": cid,
             "demand": "rail.copy" if derived_demand else "rail.demand", "limits": ["rating"]}
    if not derived_demand:
        check["requirement"] = "rail"
    pack = {"schema_version": 1, "rules": {"voltage": {
        "revision": 1, "unit": "V", "kind": "absolute", "predicate": "within", "equality": "inclusive",
        "overlap": "unknown", "rating": rating, "property": prop, "severity": "material",
        "source": "Explicit fixture policy applied to the pinned source assertion",
        "rationale": "Assess the named supply envelope only"}},
        "checks": {"rail": check},
        "coverage": {"rail": {"scenario": "normal", "kind": "check", "target": "rail",
                              "intent": "expected", "required": True, "reason": "Declared operating rail"}}}
    return bundle(snapshot, physical, dependency, {"identity": ("identity", None)}, pack)


def source_chain_bundle():
    return bundle(*source_chain(), SOURCE_CHAIN_ADAPTERS)


def add_external(design):
    # Standalone evidence attachment, explicitly synthetic. Never used as a B5 limit.
    evidence = {"revision": "fixture-v1", "sha256": sha256(MODEL_EVIDENCE).hexdigest()}
    design["registry"]["documents"]["model_trace"] = dict(
        evidence, evidence_type="synthetic", identity="Synthetic model trace", origin="fixture:synthetic",
        language="en", limitations="Plumbing test only")
    design["source_pins"]["model_trace"] = evidence
    repin(design)
    design["external_models"]["model"] = {
        "schema_version": 1, "model": {"id": "synthetic", "version": "1", "sha256": "a" * 64},
        "inputs": {"load": "1"}, "conditions": {"mode": "fixture"}}
    return {"model_trace": MODEL_EVIDENCE}
