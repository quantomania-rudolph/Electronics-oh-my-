"""EV1 B2 executable contract for declared physical component hyperedges.

This module validates topology, not causality, electrical behavior, or design safety.
The B1 snapshot owns components, scenarios, evidence, and requirements. A physical
net is one set of ports; no implicit clique, terminal-to-terminal component path,
or propagation relation is constructed. Only declared scenario incidence is indexed.
"""
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from types import MappingProxyType

from registry import RegistrySnapshot, quantity_evidence_status

DOMAINS = frozenset(("power", "signal", "mechanical", "shared_resource"))
ROLES = frozenset(("source", "load", "passive", "bidirectional", "return"))
POWERED = frozenset(("source", "load", "bidirectional"))
ORIENTATIONS = frozenset(("undirected", "bidirectional", "directed"))
MAX_RECORDS = 10_000
MAX_INCIDENCES = 40_000
ID_RE = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,127}\Z")
SECTIONS = ("subsystems", "part_classes", "port_inventory", "ports", "nets")


class GraphError(ValueError):
    """Stable code and location for a rejected graph or query."""

    def __init__(self, code, at):
        self.code = code
        self.at = at
        super().__init__(f"{code}: {at}")


def _need(condition, code, at):
    if not condition:
        raise GraphError(code, at)


def _shape(obj, required, optional, at):
    _need(type(obj) is dict, "SHAPE", at)
    _need(set(required) <= obj.keys() <= set(required) | set(optional), "FIELDS", at)


def _id(value, at):
    _need(type(value) is str and ID_RE.fullmatch(value) is not None, "ID", at)


def _text(value, at):
    _need(type(value) is str and 0 < len(value) <= 4096 and bool(value.strip())
          and not any(0xD800 <= ord(c) <= 0xDFFF for c in value), "TEXT", at)


def _choice(value, choices, code, at):
    _need(type(value) is str and value in choices, code, at)


def _records(obj, at):
    _need(type(obj) is dict, "SHAPE", at)
    for key in obj:
        _id(key, at)


def _ref(value, records, at):
    _need(type(value) is str and value in records, "REFERENCE", at)


def _members(value, records, at, minimum=1):
    _need(type(value) is list and minimum <= len(value) <= MAX_INCIDENCES,
          "CARDINALITY", at)
    for key in value:
        _ref(key, records, at)
    _need(len(value) == len(set(value)), "DUPLICATE_MEMBER", at)
    return set(value)


def _detached(value, budget, depth=0):
    """Copy only plain graph JSON types; reject cycles and excess size before indexing."""
    budget[0] -= 1
    _need(budget[0] >= 0 and depth <= 8, "GRAPH_BUDGET", "graph")
    if type(value) is dict:
        result = {}
        for key, item in value.items():
            _need(type(key) is str, "SHAPE", "graph.key")
            result[key] = _detached(item, budget, depth + 1)
        return result
    if type(value) is list:
        return [_detached(item, budget, depth + 1) for item in value]
    _need(type(value) in (str, int, bool, type(None)), "SHAPE", "graph")
    return value


def _freeze(value):
    if type(value) is dict:
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if type(value) is list:
        return tuple(_freeze(item) for item in value)
    return value


def _canonical(value):
    if isinstance(value, Mapping):
        return {key: _canonical(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        # Every accepted collection is exclusively a set of string IDs.
        return sorted(value)
    return value


def _digest(data):
    encoded = json.dumps({"domain": "ev1-component-graph-v1", "graph": _canonical(data)},
                         ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(encoded.encode("utf-8")).hexdigest()


def _header(snapshot, data):
    _need(type(snapshot) is RegistrySnapshot, "REGISTRY_SNAPSHOT", "graph")
    _shape(data, ("schema_version", "registry_digest", "project_id", *SECTIONS), (), "graph")
    _need(type(data["schema_version"]) is int and data["schema_version"] == 1,
          "SCHEMA_VERSION", "graph")
    _need(data["registry_digest"] == snapshot.digest, "REGISTRY_DIGEST", "graph")
    _id(data["project_id"], "project_id")
    for name in SECTIONS:
        _records(data[name], name)
    _need(sum(len(data[name]) for name in SECTIONS) <= MAX_RECORDS, "RECORD_BUDGET", "graph")


def _groups(data, components):
    for name in ("subsystems", "part_classes"):
        for key, component_ids in data[name].items():
            at = f"{name}.{key}"
            members = _members(component_ids, components, at)
            if name == "part_classes":
                # B1 refinements identify the class by exact part ID.
                _need(members == {member for member, component in components.items()
                                  if component["part"] == key},
                      "PART_CLASS", at)


def _ports(data, components, scenarios, active):
    inventory, ports = data["port_inventory"], data["ports"]
    _need(set(inventory) == set(components), "INVENTORY_COVERAGE", "port_inventory")
    for key, item in inventory.items():
        at = f"port_inventory.{key}"
        _shape(item, ("status", "rationale"), (), at)
        _choice(item["status"], ("declared", "unknown"), "INVENTORY_STATUS", at)
        _text(item["rationale"], at)
    component_ports = {key: set() for key in components}
    active_ports = {}
    for key, port in ports.items():
        at = f"ports.{key}"
        _shape(port, ("component", "domain", "role", "scenarios", "required"),
               ("return_port",), at)
        _ref(port["component"], components, at)
        _choice(port["domain"], DOMAINS, "PORT_DOMAIN", at)
        _choice(port["role"], ROLES, "PORT_ROLE", at)
        _need(type(port["required"]) is bool, "BOOLEAN", at)
        port_scenarios = _members(port["scenarios"], scenarios, at)
        for scenario in port_scenarios:
            _need(port["component"] in active[scenario], "PORT_SCENARIO", at)
            active_ports.setdefault((port["component"], scenario), set()).add(key)
        component_ports[port["component"]].add(key)
        powered = port["domain"] == "power" and port["role"] in POWERED
        _need(("return_port" in port) == powered, "RETURN_DECLARATION", at)
        if powered:
            _ref(port["return_port"], ports, at)
        if port["role"] == "return":
            _need(port["domain"] == "power", "RETURN_DOMAIN", at)
    for key, port in ports.items():
        if "return_port" in port:
            returned = ports[port["return_port"]]
            _need(returned["component"] == port["component"] and returned["role"] == "return"
                  and returned["domain"] == "power"
                  and set(port["scenarios"]) <= set(returned["scenarios"]),
                  "RETURN_TYPE", f"ports.{key}")
    for key, item in inventory.items():
        if item["status"] == "declared":
            _need(bool(component_ports[key]), "EMPTY_DECLARED_INVENTORY", f"port_inventory.{key}")
            for scenario, component_ids in active.items():
                if key in component_ids:
                    _need(bool(active_ports.get((key, scenario))), "MISSING_ACTIVE_PORTS",
                          f"port_inventory.{key}.{scenario}")


def _source(snapshot, source, incident_components, scenarios, assumptions, at):
    _shape(source, ("kind", "id"), ("rationale",), at)
    _choice(source["kind"], ("fact", "assumption"), "SOURCE_KIND", at)
    _id(source["id"], at)
    if "rationale" in source:
        _text(source["rationale"], at)
    if source["kind"] == "assumption":
        _need("rationale" in source, "ASSUMPTION_RATIONALE", at)
        previous = assumptions.setdefault(source["id"], source["rationale"])
        _need(previous == source["rationale"], "ASSUMPTION_CONFLICT", at)
        return "provisional"

    data = snapshot.data
    _ref(source["id"], data["facts"], at)
    fact = data["facts"][source["id"]]
    _need(fact.get("admission", {}).get("status") == "admitted", "FACT_ADMISSION", at)
    _need(quantity_evidence_status(snapshot, fact["quantity_id"])
          in ("admitted_supplier_rating", "admitted_limited_evidence"), "FACT_CONTEXT", at)
    _need(scenarios <= set(fact["scenario_ids"]), "FACT_SCOPE", at)
    for scenario in scenarios:
        _need(any(source["id"] in data["components"][component]["states"][scenario]["fact_ids"]
                  for component in incident_components), "FACT_NOT_INCIDENT", at)
    # A valid binding does not establish that this fact proves the proposed topology.
    return "fact_linked"


def _nets(snapshot, data, scenarios):
    ports, nets = data["ports"], data["nets"]
    membership, assumptions = {}, {}
    incidence_budget = 0
    source_status, model_status = {}, {}
    for key, net in nets.items():
        at = f"nets.{key}"
        _shape(net, ("domain", "orientation", "endpoints", "scenarios", "source"),
               ("tails", "heads", "source_model"), at)
        _choice(net["domain"], DOMAINS, "NET_DOMAIN", at)
        _choice(net["orientation"], ORIENTATIONS, "NET_ORIENTATION", at)
        endpoints = _members(net["endpoints"], ports, at, minimum=2)
        net_scenarios = _members(net["scenarios"], scenarios, at)
        incidence_budget += len(endpoints) * len(net_scenarios)
        _need(incidence_budget <= MAX_INCIDENCES, "INCIDENCE_BUDGET", at)
        roles = {port_key: ports[port_key]["role"] for port_key in endpoints}
        for port_key in endpoints:
            port = ports[port_key]
            _need(port["domain"] == net["domain"], "NET_ENDPOINT_DOMAIN", at)
            _need(net_scenarios <= set(port["scenarios"]), "NET_ENDPOINT_SCENARIO", at)
        if net["orientation"] == "directed":
            _need(net["domain"] != "power", "POWER_ORIENTATION", at)
            _need("tails" in net and "heads" in net, "DIRECTED_PARTITION", at)
            tails = _members(net["tails"], ports, at)
            heads = _members(net["heads"], ports, at)
            _need(not tails & heads and tails | heads == endpoints, "DIRECTED_PARTITION", at)
            _need(all(roles[p] in ("source", "bidirectional", "passive") for p in tails)
                  and all(roles[p] in ("load", "bidirectional", "passive") for p in heads),
                  "DIRECTED_ROLE", at)
        else:
            _need("tails" not in net and "heads" not in net, "UNDIRECTED_PARTITION", at)
        if "return" in roles.values():
            _need(set(roles.values()) <= {"return", "passive"}, "RETURN_MIX", at)
        incident_components = {ports[port]["component"] for port in endpoints}
        source_status[key] = _source(snapshot, net["source"], incident_components,
                                     net_scenarios, assumptions, f"{at}.source")
        if "source_model" in net:
            _need(net["domain"] == "power", "SOURCE_MODEL_DOMAIN", at)
            _source(snapshot, net["source_model"], incident_components,
                    net_scenarios, assumptions, f"{at}.source_model")
            # A cited rating is not a source coordination model. B3/EV2 must
            # establish actual capability before any source model is qualified.
            model_status[key] = "provisional"
        if net["domain"] == "power" and sum(role in ("source", "bidirectional")
                                             for role in roles.values()) > 1:
            _need("source_model" in net, "SOURCE_OVERLAP", at)
        for scenario in net_scenarios:
            for port in endpoints:
                _need((scenario, port) not in membership, "NET_MEMBERSHIP", at)
                membership[scenario, port] = key
    for key, port in ports.items():
        for scenario in port["scenarios"]:
            connected = (scenario, key) in membership
            if port["required"]:
                _need(connected, "PORT_UNCONNECTED", f"ports.{key}.{scenario}")
            if connected and "return_port" in port:
                _need((scenario, port["return_port"]) in membership,
                      "RETURN_UNCONNECTED", f"ports.{key}.{scenario}")
    return membership, source_status, model_status


def _requirements(data, registry, active):
    for key, requirement in registry["requirements"].items():
        at = f"requirements.{key}.scope"
        scope = requirement["scope"]
        level, identifier = scope["level"], scope["id"]
        if level == "project":
            _need(identifier == data["project_id"], "PROJECT_SCOPE", at)
            members = set(registry["components"])
        elif level == "subsystem":
            _ref(identifier, data["subsystems"], at)
            members = set(data["subsystems"][identifier])
        elif level == "part_class":
            _ref(identifier, data["part_classes"], at)
            members = set(data["part_classes"][identifier])
        else:
            _ref(identifier, registry["components"], at)
            members = {identifier}
            if level == "port":
                _ref(scope["port"], data["ports"], at)
                port = data["ports"][scope["port"]]
                _need(port["component"] == identifier, "PORT_SCOPE_OWNER", at)
                _need(set(requirement["scenario_ids"]) <= set(port["scenarios"]),
                      "PORT_SCOPE_SCENARIO", at)
        for scenario in requirement["scenario_ids"]:
            _need(bool(members & active[scenario]), "EMPTY_SCOPE_SCENARIO", f"{at}.{scenario}")
        if "refines" in requirement:
            default = registry["requirements"][requirement["refines"]]["scope"]["id"]
            _need(identifier in data["part_classes"][default], "REFINEMENT_MEMBERSHIP", at)


@dataclass(frozen=True, init=False)
class ComponentGraph:
    """Immutable, validated, scenario-indexed physical topology snapshot."""

    registry: RegistrySnapshot
    data: Mapping
    digest: str
    _membership: Mapping
    _source_status: Mapping
    _model_status: Mapping

    def __init__(self, snapshot: RegistrySnapshot, data: dict):
        if hasattr(self, "digest"):
            raise TypeError("component graph is already initialized")
        detached = _detached(data, [MAX_RECORDS * 16 + MAX_INCIDENCES * 4])
        _header(snapshot, detached)
        registry = snapshot.data
        components = registry["components"]
        scenarios = registry["scenarios"]
        active = {key: set(scenario["component_ids"]) for key, scenario in scenarios.items()}
        _groups(detached, components)
        _ports(detached, components, scenarios, active)
        membership, source_status, model_status = _nets(snapshot, detached, scenarios)
        _requirements(detached, registry, active)
        object.__setattr__(self, "registry", snapshot)
        object.__setattr__(self, "digest", _digest(detached))
        object.__setattr__(self, "data", _freeze(detached))
        object.__setattr__(self, "_membership", MappingProxyType(membership))
        object.__setattr__(self, "_source_status", MappingProxyType(source_status))
        object.__setattr__(self, "_model_status", MappingProxyType(model_status))

    @classmethod
    def from_data(cls, snapshot: RegistrySnapshot, data: dict):
        return cls(snapshot, data)

    def incident_ports(self, net_id, scenario):
        """Return sorted endpoint IDs of a net; an inactive net has no incidence."""
        _ref(net_id, self.data["nets"], "query.net_id")
        _ref(scenario, self.registry.data["scenarios"], "query.scenario")
        net = self.data["nets"][net_id]
        return tuple(sorted(net["endpoints"])) if scenario in net["scenarios"] else ()

    def port_net(self, port_id, scenario):
        """Return unique net ID, or None for a valid inactive / optional NC port."""
        _ref(port_id, self.data["ports"], "query.port_id")
        _ref(scenario, self.registry.data["scenarios"], "query.scenario")
        return self._membership.get((scenario, port_id))

    def coverage(self, scenario):
        """Report declaration coverage, never proof of topology or safety.

        A fact link establishes scope/provenance only. No PASS verdict is issued.
        The result is detached, so caller edits cannot change the graph.
        """
        _ref(scenario, self.registry.data["scenarios"], "query.scenario")
        active = self.registry.data["scenarios"][scenario]["component_ids"]
        port_status = {
            key: ("inactive" if scenario not in item["scenarios"] else
                  "connected" if (scenario, key) in self._membership else "optional_nc")
            for key, item in self.data["ports"].items()
        }
        inventory_status = {
            key: item["status"] if key in active else "inactive"
            for key, item in self.data["port_inventory"].items()
        }
        net_status = {
            key: self._source_status[key] if scenario in net["scenarios"] else "inactive"
            for key, net in self.data["nets"].items()
        }
        source_models = {
            key: self._model_status[key] for key in self._model_status
            if scenario in self.data["nets"][key]["scenarios"]
        }
        return {
            "ports": port_status, "inventory": inventory_status,
            "nets": net_status, "source_models": source_models,
            "qualification": "not_evaluated",
            "incomplete": ("unknown" in inventory_status.values()
                           or "provisional" in net_status.values()
                           or "provisional" in source_models.values()),
        }
