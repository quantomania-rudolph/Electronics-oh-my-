"""Phase B executable registry contract. Validation is local and side-effect free."""

from copy import deepcopy
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from hashlib import sha256
import json
import re
from types import MappingProxyType
from collections.abc import Mapping


REGISTRY_SECTIONS = (
    "quantities", "documents", "facts", "components", "requirements",
    "scenarios", "definitions", "information_requests",
)
UNIT_DIMENSIONS = MappingProxyType({
    "1": "dimensionless", "V": "voltage", "A": "current", "W": "power",
    "Ohm": "resistance", "F": "capacitance", "H": "inductance", "J": "energy",
    "K": "temperature", "s": "time", "Hz": "frequency", "m": "length",
    "kg": "mass", "N": "force", "N*m": "torque", "Pa": "pressure",
    "rad": "angle", "rad/s": "angular_velocity", "m/s": "velocity",
})
_ORIGINAL_UNITS = {
    "%": ("1", "0.01"), "mV": ("V", "0.001"), "mA": ("A", "0.001"),
    "mW": ("W", "0.001"), "kOhm": ("Ohm", "1000"), "uF": ("F", "0.000001"),
    "ms": ("s", "0.001"), "kHz": ("Hz", "1000"), "mm": ("m", "0.001"),
    "g": ("kg", "0.001"), "degC": ("K", "1"),
}
_ID = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,127}\Z")
_DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")
_QUANTITY_KINDS = {"absolute", "delta", "signed"}
_RATINGS = {"guaranteed", "recommended", "absolute_maximum", "typical",
            "observed", "model_derived", "synthetic"}
_EVIDENCE_RATINGS = {
    "manufacturer": {"guaranteed", "recommended", "absolute_maximum", "typical"},
    "engineering_paper": {"observed", "model_derived"},
    "measurement": {"observed"},
    "software_output": {"model_derived"},
    "synthetic": {"synthetic"},
}


def _fail(path, message):
    raise ValueError(f"{path}: {message}")


def _object(value, path, required=(), optional=()):
    if type(value) is not dict or any(type(key) is not str for key in value):
        _fail(path, "expected object with string keys")
    missing = set(required) - value.keys()
    extra = value.keys() - set(required) - set(optional)
    if missing or extra:
        _fail(path, f"invalid fields (missing {sorted(missing)}, extra {sorted(extra)})")
    return value


def _table(value, path):
    if type(value) is not dict:
        _fail(path, "expected an ID-keyed object")
    for key in value:
        _identifier(key, path)
    return value


def _text(value, path):
    if type(value) is not str or not value.strip():
        _fail(path, "expected nonblank text")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        _fail(path, "expected valid UTF-8 text")
    return value


def _identifier(value, path):
    if type(value) is not str or not _ID.fullmatch(value):
        _fail(path, "invalid identifier")
    return value


def _choice(value, choices, path):
    if type(value) is not str or value not in choices:
        _fail(path, f"expected one of {sorted(choices)}")
    return value


def _hash_text(value, path):
    if type(value) is not str or not _DIGEST.fullmatch(value):
        _fail(path, "expected lowercase SHA-256 digest")
    return value


def _decimal(value, path):
    if type(value) is not str or len(value) > 128 or not _DECIMAL.fullmatch(value):
        _fail(path, "expected a fixed-point decimal string (up to 128 characters)")
    return Decimal(value)


def _ids(value, path, entries=None, *, required=False):
    if type(value) is not list or (required and not value):
        _fail(path, "expected a list of unique IDs" + (" with at least one entry" if required else ""))
    seen = set()
    for item in value:
        _identifier(item, path)
        if item in seen:
            _fail(path, f"duplicate ID {item}")
        if entries is not None and item not in entries:
            _fail(path, f"unknown reference {item}")
        seen.add(item)
    return seen


def _ref(value, entries, path):
    value = _identifier(value, path)
    if value not in entries:
        _fail(path, f"unknown reference {value}")
    return entries[value]


def _revision(value, path):
    if type(value) is not int or value < 1:
        _fail(path, "expected a positive integer revision")


def _bounds(lower, upper, path):
    low = _decimal(lower, f"{path}.lower")
    high = _decimal(upper, f"{path}.upper")
    if low > high:
        _fail(path, "lower bound exceeds upper bound")
    return low, high


def quantity_bounds(record: dict) -> tuple[Decimal, Decimal] | None:
    """Read the explicit interval from a validated quantity (including exploration)."""
    if not isinstance(record, Mapping) or not {"lower", "upper"}.issubset(record):
        _fail("quantity", "both bounds required")
    if record["lower"] is None and record["upper"] is None:
        return None
    return _bounds(record["lower"], record["upper"], "quantity")


def _original_quantity(original, unit, bounds, kind, path):
    _object(original, path, ("unit", "lower", "upper"))
    original_unit = _choice(original["unit"], UNIT_DIMENSIONS.keys() | _ORIGINAL_UNITS.keys(), path)
    target, factor = _ORIGINAL_UNITS.get(original_unit, (original_unit, "1"))
    if target != unit:
        _fail(path, "original and canonical units are incompatible")
    raw = _bounds(original["lower"], original["upper"], path)
    offset = Decimal("273.15") if original_unit == "degC" and kind == "absolute" else Decimal(0)
    with localcontext(Context(prec=300, Emin=-999999, Emax=999999)):
        converted = tuple(value * Decimal(factor) + offset for value in raw)
    if original_unit == "degC" and kind == "signed":
        _fail(path, "Celsius requires absolute or delta semantics")
    if converted != bounds:
        _fail(path, "original and canonical bounds differ under the specified unit conversion")


def _quantities(data):
    uncertainties = {}
    for key, quantity in data["quantities"].items():
        path = f"quantities.{key}"
        _object(quantity, path, ("unit", "lower", "upper", "kind", "source"),
                ("original", "uncertainty", "availability"))
        unit = _choice(quantity["unit"], UNIT_DIMENSIONS, f"{path}.unit")
        kind = _choice(quantity["kind"], _QUANTITY_KINDS, f"{path}.kind")
        source = _object(quantity["source"], f"{path}.source", ("type", "id"), ("rationale",))
        source_type = _choice(source["type"], {"fact", "assumption", "request", "model"},
                              f"{path}.source.type")
        source_id = _identifier(source["id"], f"{path}.source.id")
        if source_type in {"assumption", "model"}:
            _text(source.get("rationale"), f"{path}.source.rationale")
        elif "rationale" in source:
            _fail(f"{path}.source", "fact and request sources have their own provenance")
        bounds = quantity_bounds(quantity)
        if (bounds is None) != (source_type == "request"):
            _fail(path, "unknown bounds must be null with a request source")
        if source_type == "model":
            _ref(source_id, data["documents"], f"{path}.source.id")
            if data["documents"][source_id]["evidence_type"] != "software_output":
                _fail(path, "a model source requires software-output evidence")
        if source_type == "fact":
            fact = _ref(source_id, data["facts"], f"{path}.source.id")
            if fact["quantity_id"] != key:
                _fail(path, "fact and quantity must refer to each other")
        if bounds is None:
            request = _ref(source_id, data["information_requests"], f"{path}.source.id")
            if key not in request["quantity_ids"]:
                _fail(path, "unknown quantity must appear on its request")
            if request["status"] == "closed":
                _fail(path, "closed request cannot be the source of a current unknown")
        if "availability" in quantity:
            availability = _object(quantity["availability"], f"{path}.availability",
                                   ("state", "rationale"), ("request_id", "candidate_source"))
            state = _choice(availability["state"], {"present", "available_unbound",
                "missing_request_needed", "request_sent_pending"}, f"{path}.availability.state")
            _text(availability["rationale"], f"{path}.availability.rationale")
            if state == "present":
                if bounds is None or "request_id" in availability or "candidate_source" in availability:
                    _fail(path, "present requires a registered value, not an unresolved request")
            else:
                if source_type not in {"request", "assumption"}:
                    _fail(path, "unresolved availability requires unknown or provisional assumption")
                request = _ref(availability.get("request_id"), data["information_requests"], path)
                if key not in request["quantity_ids"] or (source_type == "request" and source_id != availability["request_id"]):
                    _fail(path, "availability request does not cover this quantity")
                allowed = {"sent", "replied"} if state == "request_sent_pending" else {"open"}
                if request["status"] not in allowed:
                    _fail(path, "availability and request states disagree")
                if state == "available_unbound":
                    _text(availability.get("candidate_source"), path)
                elif "candidate_source" in availability:
                    _fail(path, "candidate_source is for available_unbound only")
        if kind == "absolute" and unit == "K" and bounds is not None and bounds[0] < 0:
            _fail(path, "absolute temperature below zero kelvin")
        if "original" in quantity:
            if bounds is None:
                _fail(path, "unknown value cannot have original numeric bounds")
            _original_quantity(quantity["original"], unit, bounds, kind, f"{path}.original")
        ranged = bounds is not None and bounds[0] < bounds[1]
        if ranged != ("uncertainty" in quantity):
            _fail(path, "uncertainty identity is required exactly for non-degenerate intervals")
        if ranged:
            uncertainty = _object(quantity["uncertainty"], f"{path}.uncertainty",
                                  ("symbol", "realization", "basis"))
            symbol = _identifier(uncertainty["symbol"], f"{path}.uncertainty.symbol")
            realization = _identifier(uncertainty["realization"], f"{path}.uncertainty.realization")
            basis = _text(uncertainty["basis"], f"{path}.uncertainty.basis")
            signature = (realization, basis, unit, kind, bounds, source)
            if uncertainties.setdefault(symbol, signature) != signature:
                _fail(path, f"uncertainty symbol {symbol} has conflicting provenance or realization")


def _documents(documents):
    identities = set()
    for key, document in documents.items():
        path = f"documents.{key}"
        _object(document, path, (
            "evidence_type", "identity", "revision", "sha256", "origin",
            "language", "limitations",
        ), ("part", "variant", "model_context"))
        evidence_type = _choice(document["evidence_type"], _EVIDENCE_RATINGS, path)
        for field in ("identity", "revision", "origin", "language", "limitations"):
            _text(document[field], f"{path}.{field}")
        _hash_text(document["sha256"], f"{path}.sha256")
        if evidence_type == "manufacturer" or "part" in document or "variant" in document:
            _identifier(document.get("part"), f"{path}.part")
            _identifier(document.get("variant"), f"{path}.variant")
        identity = (evidence_type, document["identity"], document.get("part"),
                    document.get("variant"), document["revision"])
        if identity in identities:
            _fail(path, "duplicate document identity and revision")
        identities.add(identity)
        if evidence_type == "software_output":
            context = _object(document.get("model_context"), f"{path}.model_context",
                              ("software", "version", "input_sha256", "scenario_id"))
            _text(context["software"], f"{path}.model_context.software")
            _text(context["version"], f"{path}.model_context.version")
            _hash_text(context["input_sha256"], f"{path}.model_context.input_sha256")
            _identifier(context["scenario_id"], f"{path}.model_context.scenario_id")
        elif "model_context" in document:
            _fail(path, "model context is reserved for software-output evidence")


def verify_evidence_blob(document: Mapping, blob: bytes) -> None:
    """Check supplied bytes against the recorded digest without performing I/O."""
    if type(blob) is not bytes:
        _fail("document.blob", "expected bytes")
    expected = _hash_text(document.get("sha256"), "document.sha256")
    if sha256(blob).hexdigest() != expected:
        _fail("document.blob", "bytes differ from the locked digest")


def _definitions(definitions):
    for key, definition in definitions.items():
        path = f"definitions.{key}"
        _object(definition, path, (
            "kind", "revision", "author", "description", "roles",
            "relationships", "invariants",
        ))
        kind = _choice(definition["kind"],
                       {"component_type", "relation", "invariant", "requirement_type"}, path)
        _revision(definition["revision"], f"{path}.revision")
        _identifier(definition["author"], f"{path}.author")
        _text(definition["description"], f"{path}.description")
        roles = _table(definition["roles"], f"{path}.roles")
        required_inputs = required_outputs = 0
        for role, fields in roles.items():
            role_path = f"{path}.roles.{role}"
            _object(fields, role_path, ("dimension", "kind", "direction", "required"))
            _choice(fields["dimension"], set(UNIT_DIMENSIONS.values()), role_path)
            _choice(fields["kind"], _QUANTITY_KINDS, role_path)
            direction = _choice(fields["direction"], {"input", "output"}, role_path)
            if type(fields["required"]) is not bool:
                _fail(role_path, "required must be boolean")
            required_inputs += direction == "input" and fields["required"]
            required_outputs += direction == "output" and fields["required"]
        if not roles or not required_inputs:
            _fail(path, "definition needs a required input role")
        if (kind == "relation") != bool(required_outputs):
            _fail(path, "only relations declare a required output role")
        if kind != "relation" and any(r["direction"] == "output" for r in roles.values()):
            _fail(path, "only relations can have output roles")
        if kind == "requirement_type" and len(roles) != 1:
            _fail(path, "requirement type needs one quantity role")
        for field in ("relationships", "invariants"):
            _ids(definition[field], f"{path}.{field}", definitions,
                 required=kind in {"component_type", "requirement_type"})
    for key, definition in definitions.items():
        for field, expected in (("relationships", "relation"), ("invariants", "invariant")):
            for dependency in definition[field]:
                if dependency == key or definitions[dependency]["kind"] != expected:
                    _fail(f"definitions.{key}.{field}", "wrong obligation definition kind or self-reference")


def _definition_ref(value, definitions, kind, path):
    _object(value, path, ("id", "revision"))
    _revision(value["revision"], f"{path}.revision")
    definition = _ref(value["id"], definitions, f"{path}.id")
    if (definition["kind"], definition["revision"]) != (kind, value["revision"]):
        _fail(path, "definition kind or revision mismatch")
    return definition


def _scenarios(data):
    for key, scenario in data["scenarios"].items():
        path = f"scenarios.{key}"
        _object(scenario, path, ("label", "mode", "condition_ids", "component_ids"))
        _text(scenario["label"], f"{path}.label")
        _identifier(scenario["mode"], f"{path}.mode")
        _ids(scenario["condition_ids"], f"{path}.condition_ids", data["quantities"])
        for condition_id in scenario["condition_ids"]:
            source = data["quantities"][condition_id]["source"]
            if source["type"] == "model":
                model = _ref(source["id"], data["documents"], path)
                if model.get("model_context", {}).get("scenario_id") != key:
                    _fail(path, "model condition belongs to another scenario")
            if source["type"] == "fact":
                fact = _ref(source["id"], data["facts"], path)
                if key not in fact["scenario_ids"]:
                    _fail(path, "fact condition lacks scenario applicability")
        _ids(scenario["component_ids"], f"{path}.component_ids", data["components"])
    for key, document in data["documents"].items():
        if "model_context" in document:
            _ref(document["model_context"]["scenario_id"], data["scenarios"],
                 f"documents.{key}.model_context.scenario_id")


def _information_requests(data):
    deduplication = set()
    for key, request in data["information_requests"].items():
        path = f"information_requests.{key}"
        _object(request, path, ("question", "owner", "severity", "status", "quantity_ids",
                                "blocked_ids", "dedupe_key"),
                ("component_id", "document_id", "contact", "resolution"))
        _text(request["question"], f"{path}.question")
        _identifier(request["owner"], f"{path}.owner")
        _choice(request["severity"], {"critical", "material", "advisory"}, f"{path}.severity")
        status = _choice(request["status"], {"open", "sent", "replied", "closed"}, f"{path}.status")
        _ids(request["quantity_ids"], f"{path}.quantity_ids", data["quantities"])
        _ids(request["blocked_ids"], f"{path}.blocked_ids", required=True)
        dedupe = _identifier(request["dedupe_key"], f"{path}.dedupe_key")
        if dedupe in deduplication:
            _fail(path, "duplicate information request key")
        deduplication.add(dedupe)
        for field, section in (("component_id", "components"), ("document_id", "documents")):
            if field in request:
                _ref(request[field], data[section], f"{path}.{field}")
        if "contact" in request:
            _text(request["contact"], f"{path}.contact")
        if status in {"replied", "closed"}:
            _text(request.get("resolution"), f"{path}.resolution")
        elif "resolution" in request:
            _fail(path, "resolution requires a replied or closed request")


def _facts(data):
    for key, fact in data["facts"].items():
        path = f"facts.{key}"
        _object(fact, path, (
            "revision", "document_id", "locator", "original_text", "property",
            "quantity_id", "part", "variant", "rating", "conditions", "scenario_ids",
            "author",
        ), ("admission",))
        _revision(fact["revision"], f"{path}.revision")
        document = _ref(fact["document_id"], data["documents"], f"{path}.document_id")
        _ref(fact["quantity_id"], data["quantities"], f"{path}.quantity_id")
        for field in ("property", "part", "variant", "author"):
            _identifier(fact[field], f"{path}.{field}")
        if "part" in document and (fact["part"], fact["variant"]) != (document["part"], document["variant"]):
            _fail(path, "assertion part or variant conflicts with the original evidence")
        for field in ("locator", "original_text", "conditions"):
            _text(fact[field], f"{path}.{field}")
        _choice(fact["rating"], _EVIDENCE_RATINGS[document["evidence_type"]], f"{path}.rating")
        scenarios = _ids(fact["scenario_ids"], f"{path}.scenario_ids", data["scenarios"], required=True)
        if "model_context" in document and scenarios != {document["model_context"]["scenario_id"]}:
            _fail(path, "model evidence is bound to the recorded scenario")
        if "admission" in fact:
            admission = _object(fact["admission"], f"{path}.admission",
                                ("status", "reviewer", "rationale", "assertion_digest"))
            _choice(admission["status"], {"admitted", "rejected"}, f"{path}.admission.status")
            reviewer = _identifier(admission["reviewer"], f"{path}.admission.reviewer")
            if reviewer == fact["author"]:
                _fail(path, "assertion author cannot make its admission decision")
            _text(admission["rationale"], f"{path}.admission.rationale")
            _hash_text(admission["assertion_digest"], f"{path}.admission.assertion_digest")


def _fact_integrity(data):
    identities = set()
    scoped_facts = set()
    for key, fact in data["facts"].items():
        path = f"facts.{key}"
        quantity = data["quantities"][fact["quantity_id"]]
        if quantity["source"] != {"type": "fact", "id": key}:
            _fail(path, "fact and quantity must refer to each other")
        identity = (fact["document_id"], fact["part"], fact["variant"], fact["property"],
                    fact["rating"], fact["locator"], fact["revision"])
        if identity in identities:
            _fail(path, "duplicate assertion identity and revision")
        identities.add(identity)
        admission = fact.get("admission")
        if admission is not None and admission["assertion_digest"] != assertion_digest(data, key):
            _fail(path, "admission refers to a different assertion or document revision")
        if admission is not None and admission["status"] == "admitted":
            for scenario in fact["scenario_ids"]:
                scope = (fact["document_id"], fact["part"], fact["variant"], fact["property"],
                         fact["rating"], scenario)
                if scope in scoped_facts:
                    _fail(path, "competing admitted facts in the same document/property/rating/scenario")
                scoped_facts.add(scope)


def _role_quantity(roles, role, quantity, path):
    specification = _ref(role, roles, path)
    if (UNIT_DIMENSIONS[quantity["unit"]], quantity["kind"]) != (
        specification["dimension"], specification["kind"],
    ):
        _fail(path, "quantity dimension or kind conflicts with the role")


def _locks(data, component, path):
    for document_id, lock in _table(component["locks"], f"{path}.locks").items():
        lock_path = f"{path}.locks.{document_id}"
        _object(lock, lock_path, ("revision", "sha256", "facts"))
        document = _ref(document_id, data["documents"], lock_path)
        _text(lock["revision"], f"{lock_path}.revision")
        _hash_text(lock["sha256"], f"{lock_path}.sha256")
        if (lock["revision"], lock["sha256"]) != (document["revision"], document["sha256"]):
            _fail(lock_path, "stale document revision or hash")
        facts = _table(lock["facts"], f"{lock_path}.facts")
        if not facts:
            _fail(lock_path, "a lock must pin at least one admitted fact")
        for fact_id, digest in facts.items():
            fact = _ref(fact_id, data["facts"], lock_path)
            _hash_text(digest, f"{lock_path}.facts.{fact_id}")
            if fact["document_id"] != document_id:
                _fail(lock_path, "fact belongs to a different document")
            if (fact["part"], fact["variant"]) != (component["part"], component["variant"]):
                _fail(lock_path, "wrong part or variant for locked fact")
            admission = fact.get("admission")
            if not admission or admission["status"] != "admitted" or admission["assertion_digest"] != digest:
                _fail(lock_path, "fact admission or assertion digest is stale")
            yield fact_id


def _obligations(obligations, definition, data, path):
    _object(obligations, path, ("relationships", "invariants"))
    for category in ("relationships", "invariants"):
        entries = _table(obligations[category], f"{path}.{category}")
        expected = set(definition[category]) if definition is not None else set()
        if entries.keys() != expected:
            _fail(path, f"{category} must enumerate all definition obligations exactly")
        for identifier, entry in entries.items():
            entry_path = f"{path}.{category}.{identifier}"
            _object(entry, entry_path, ("revision", "status", "target_id"))
            _revision(entry["revision"], f"{entry_path}.revision")
            if entry["revision"] != data["definitions"][identifier]["revision"]:
                _fail(entry_path, "obligation definition revision mismatch")
            status = _choice(entry["status"], {"bound", "blocked"}, f"{entry_path}.status")
            if status == "blocked":
                request = _ref(entry["target_id"], data["information_requests"], entry_path)
                if request["status"] == "closed":
                    _fail(entry_path, "closed request cannot block an obligation")
            else:
                _identifier(entry["target_id"], f"{entry_path}.target_id")


def _component_states(key, component, definition, data, locked_ids, path):
    states = _table(component["states"], f"{path}.states")
    scenarios = {scenario for scenario, record in data["scenarios"].items()
                 if key in record["component_ids"]}
    if states.keys() != scenarios:
        _fail(path, "require one state for every scenario with this component")
    for scenario_id, state in states.items():
        state_path = f"{path}.states.{scenario_id}"
        _object(state, state_path, ("fact_ids", "quantity_ids", "bindings", "obligations"))
        facts = _ids(state["fact_ids"], f"{state_path}.fact_ids", locked_ids)
        for fact_id in facts:
            if scenario_id not in data["facts"][fact_id]["scenario_ids"]:
                _fail(state_path, "fact lacks this scenario's applicability")
        quantities = _ids(state["quantity_ids"], f"{state_path}.quantity_ids", data["quantities"])
        roles = definition["roles"] if definition is not None else {}
        bindings = _table(state["bindings"], f"{state_path}.bindings")
        required_roles = {role for role, fields in roles.items() if fields["required"]}
        if not required_roles.issubset(bindings):
            _fail(state_path, "missing required quantity binding")
        for role, quantity_id in bindings.items():
            quantity = _ref(quantity_id, data["quantities"], f"{state_path}.bindings.{role}")
            if quantity_id not in quantities:
                _fail(state_path, "bound quantity missing from state's quantities")
            _role_quantity(roles, role, quantity, f"{state_path}.bindings.{role}")
        for quantity_id in quantities:
            source = data["quantities"][quantity_id]["source"]
            if source["type"] == "fact" and source["id"] not in facts:
                _fail(state_path, "state quantity bypasses its locked, applicable fact")
            if source["type"] == "model" and data["documents"][source["id"]]["model_context"]["scenario_id"] != scenario_id:
                _fail(state_path, "model quantity belongs to another scenario")
        _obligations(state["obligations"], definition, data, f"{state_path}.obligations")


def _components(data):
    for key, component in data["components"].items():
        path = f"components.{key}"
        _object(component, path, ("label", "part", "variant", "definition", "locks", "states"))
        _text(component["label"], f"{path}.label")
        _identifier(component["part"], f"{path}.part")
        _identifier(component["variant"], f"{path}.variant")
        definition = component["definition"]
        if definition is not None:
            definition = _definition_ref(definition, data["definitions"], "component_type",
                                         f"{path}.definition")
        locked_ids = set(_locks(data, component, path))
        _component_states(key, component, definition, data, locked_ids, path)


def _scope(scope, data, path):
    _object(scope, path, ("level", "id"), ("port",))
    level = _choice(scope["level"], {"project", "subsystem", "component", "port", "part_class"},
                    f"{path}.level")
    identifier = _identifier(scope["id"], f"{path}.id")
    if level in {"component", "port"}:
        _ref(identifier, data["components"], f"{path}.id")
    if level == "port":
        _identifier(scope.get("port"), f"{path}.port")
    elif "port" in scope:
        _fail(path, "port identifier only belongs in port scope")
    return level, identifier


def _requirements(data):
    for key, requirement in data["requirements"].items():
        path = f"requirements.{key}"
        _object(requirement, path, (
            "statement", "revision", "scope", "scenario_ids", "quantity_id", "comparator",
            "severity", "owner", "source", "definition", "obligations",
        ), ("margin_id", "refines"))
        _text(requirement["statement"], f"{path}.statement")
        _revision(requirement["revision"], f"{path}.revision")
        level, scope_id = _scope(requirement["scope"], data, f"{path}.scope")
        scenarios = _ids(requirement["scenario_ids"], f"{path}.scenario_ids", data["scenarios"],
                         required=True)
        if level in {"component", "port"}:
            for scenario in scenarios:
                if scope_id not in data["scenarios"][scenario]["component_ids"]:
                    _fail(path, "scope component is inactive in an applicable scenario")
        quantity = _ref(requirement["quantity_id"], data["quantities"], f"{path}.quantity_id")
        if quantity["source"]["type"] == "fact":
            _fail(path, "a sourced rating cannot stand in for a design requirement")
        if quantity["source"]["type"] == "model":
            model = data["documents"][quantity["source"]["id"]]["model_context"]
            if scenarios != {model["scenario_id"]}:
                _fail(path, "model requirement only applies to its recorded scenario")
        _choice(requirement["comparator"], {"at_most", "at_least", "within"}, f"{path}.comparator")
        _choice(requirement["severity"], {"critical", "material", "advisory"}, f"{path}.severity")
        _identifier(requirement["owner"], f"{path}.owner")
        _text(requirement["source"], f"{path}.source")
        if "margin_id" in requirement:
            margin = _ref(requirement["margin_id"], data["quantities"], f"{path}.margin_id")
            if (quantity["unit"], "delta") != (margin["unit"], margin["kind"]):
                _fail(path, "margin must use the requirement unit and delta semantics")
            bounds = quantity_bounds(margin)
            if bounds is not None and bounds[0] < 0:
                _fail(path, "margin cannot be negative")
        definition = requirement["definition"]
        if definition is not None:
            definition = _definition_ref(definition, data["definitions"], "requirement_type",
                                         f"{path}.definition")
            role = next(iter(definition["roles"]))
            _role_quantity(definition["roles"], role, quantity, f"{path}.quantity_id")
        _obligations(requirement["obligations"], definition, data, f"{path}.obligations")
    for key, requirement in data["requirements"].items():
        if "refines" not in requirement:
            continue
        path = f"requirements.{key}.refines"
        parent = _ref(requirement["refines"], data["requirements"], path)
        scope = requirement["scope"]
        if parent["scope"]["level"] != "part_class" or scope["level"] not in {"component", "port"}:
            _fail(path, "refinement links component or port scope to a part-class default")
        if data["components"][scope["id"]]["part"] != parent["scope"]["id"]:
            _fail(path, "refinement default is for another part class")
        if not set(requirement["scenario_ids"]).issubset(parent["scenario_ids"]):
            _fail(path, "refinement cannot widen scenario applicability")
        child_quantity = data["quantities"][requirement["quantity_id"]]
        parent_quantity = data["quantities"][parent["quantity_id"]]
        if (child_quantity["unit"], child_quantity["kind"]) != (
            parent_quantity["unit"], parent_quantity["kind"],
        ):
            _fail(path, "refinement quantity differs in unit or kind")


def _profiles(data):
    for key, profile in data.get("profiles", {}).items():
        path = f"profiles.{key}"
        _object(profile, path, ("label", "revision", "scenario_ids", "requirement_ids"))
        _text(profile["label"], f"{path}.label")
        _revision(profile["revision"], f"{path}.revision")
        scenarios = _ids(profile["scenario_ids"], f"{path}.scenario_ids", data["scenarios"],
                         required=True)
        requirements = _ids(profile["requirement_ids"], f"{path}.requirement_ids", data["requirements"])
        for requirement_id in requirements:
            if not scenarios.intersection(data["requirements"][requirement_id]["scenario_ids"]):
                _fail(path, "profile requirement does not apply to its scenarios")


def _validate_registry(data: dict) -> None:
    """Reject an unsupported version, malformed record or inconsistent reference."""
    _object(data, "registry", ("schema_version", *REGISTRY_SECTIONS), ("profiles",))
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        _fail("registry.schema_version", "unsupported version; explicit migration required")
    for section in (*REGISTRY_SECTIONS, "profiles"):
        if section in data:
            records = _table(data[section], section)
            for key, row in records.items():
                if type(row) is not dict:
                    _fail(f"{section}.{key}", "expected record object")
    _documents(data["documents"])
    _definitions(data["definitions"])
    _scenarios(data)
    _information_requests(data)
    _facts(data)
    _quantities(data)
    _fact_integrity(data)
    _components(data)
    _requirements(data)
    _profiles(data)


def validate_registry(data: dict) -> None:
    """Reject malformed or inconsistent input, including malformed forward references."""
    try:
        _validate_registry(data)
    except (KeyError, TypeError, AttributeError, RecursionError) as error:
        raise ValueError(f"registry: malformed referenced record ({type(error).__name__}: {error})") from error


def _semantic(value, *, quantity=False):
    if isinstance(value, Mapping):
        return {
            key: (_decimal_key(item) if quantity and key in {"lower", "upper"} and item is not None
                  else _semantic(item, quantity=quantity and key == "original"))
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        # Every current list contract is an unordered set of unique string IDs.
        return sorted(value)
    return value


def _decimal_key(value):
    if not Decimal(value):
        return "0"
    return value.rstrip("0").rstrip(".") if "." in value else value


def _digest(value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(encoded.encode("utf-8")).hexdigest()


def assertion_digest(data: Mapping, fact_id: str) -> str:
    """Identify the source document, assertion and quantity being submitted for review."""
    fact = data["facts"][fact_id]
    assertion = {key: item for key, item in fact.items() if key != "admission"}
    quantity = data["quantities"][fact["quantity_id"]]
    contexts = {}
    for scenario_id in fact["scenario_ids"]:
        scenario = data["scenarios"][scenario_id]
        condition_records = {}
        for condition_id in scenario["condition_ids"]:
            condition = data["quantities"][condition_id]
            source = condition["source"]
            provenance = None
            if source["type"] == "fact":
                condition_fact = data["facts"][source["id"]]
                provenance = {
                    "fact": _semantic({k: v for k, v in condition_fact.items() if k != "admission"}),
                    "document": _semantic(data["documents"][condition_fact["document_id"]]),
                }
            elif source["type"] == "model":
                provenance = _semantic(data["documents"][source["id"]])
            elif source["type"] == "request":
                provenance = _semantic(data["information_requests"][source["id"]])
            condition_records[condition_id] = {"quantity": _semantic(condition, quantity=True),
                                                "provenance": provenance}
        contexts[scenario_id] = {"scenario": _semantic(scenario), "conditions": condition_records}
    return _digest({
        "domain": "ev1-registry-assertion-v1",
        "fact_id": fact_id,
        "assertion": _semantic(assertion),
        "quantity": _semantic(quantity, quantity=True),
        "document": _semantic(data["documents"][fact["document_id"]]),
        "scenario_context": contexts,
    })


def _validated_digest(data):
    semantic = _semantic(data)
    semantic["quantities"] = {key: _semantic(quantity, quantity=True)
                              for key, quantity in data["quantities"].items()}
    semantic.setdefault("profiles", {})
    return _digest({"domain": "ev1-registry-snapshot-v1", "registry": semantic})


def canonical_digest(data: dict) -> str:
    """Digest normalized bounds, set order and all semantic metadata."""
    validate_registry(data)
    return _validated_digest(data)


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            _fail("JSON", f"duplicate key {key}")
        result[key] = value
    return result


def _invalid_constant(value):
    _fail("JSON", f"unsupported numeric constant {value}")


def _freeze(value):
    if type(value) is dict:
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if type(value) is list:
        return tuple(_freeze(item) for item in value)
    return value


@dataclass(frozen=True, init=False)
class RegistrySnapshot:
    """Content-identified, read-only registry separated from the editing input."""

    digest: str
    data: Mapping

    def __init__(self, data: dict):
        if hasattr(self, "digest"):
            raise TypeError("registry snapshot is already initialized")
        try:
            detached = deepcopy(data)
        except (TypeError, RecursionError) as error:
            raise ValueError("registry: invalid editing data") from error
        validate_registry(detached)
        object.__setattr__(self, "digest", _validated_digest(detached))
        object.__setattr__(self, "data", _freeze(detached))

    @classmethod
    def from_data(cls, data: dict):
        return cls(data)

    @classmethod
    def from_yaml(cls, source: str):
        """Strict non-executable YAML subset; JSON remains the canonical interchange."""
        _text(source, "YAML")
        try:
            import yaml
        except ImportError as error:
            raise ValueError("YAML: optional PyYAML dependency missing") from error

        class StrictLoader(yaml.SafeLoader):
            def compose_node(self, parent, index):
                event = self.peek_event()
                if isinstance(event, yaml.AliasEvent) or getattr(event, "anchor", None):
                    _fail("YAML", "anchors and aliases are unsupported")
                if getattr(event, "tag", None) is not None:
                    _fail("YAML", "explicit tags are unsupported")
                return super().compose_node(parent, index)

            def construct_mapping(self, node, deep=False):
                pairs = []
                for key_node, value_node in node.value:
                    key = self.construct_object(key_node, deep=deep)
                    if type(key) is not str or key == "<<":
                        _fail("YAML", "mapping keys must be literal strings, no merges")
                    pairs.append((key, self.construct_object(value_node, deep=deep)))
                return _unique_pairs(pairs)

        try:
            data = yaml.load(source, Loader=StrictLoader)
        except (yaml.YAMLError, RecursionError) as error:
            raise ValueError(f"YAML: {error}") from error
        return cls.from_data(data)

    @classmethod
    def from_json(cls, source: str):
        _text(source, "JSON")
        try:
            data = json.loads(source, object_pairs_hook=_unique_pairs,
                              parse_constant=_invalid_constant)
        except (json.JSONDecodeError, RecursionError) as error:
            raise ValueError(f"JSON: {error}") from error
        return cls.from_data(data)


def quantity_evidence_status(snapshot: RegistrySnapshot, quantity_id: str) -> str:
    """Classify the provenance available to downstream policy without issuing a verdict."""
    data = snapshot.data
    quantity = data["quantities"][quantity_id]
    source = quantity["source"]
    if source["type"] == "request":
        return "unknown"
    if source["type"] != "fact":
        return "exploratory"
    fact = data["facts"][source["id"]]
    if not fact.get("admission") or fact["admission"]["status"] != "admitted":
        return "unadmitted"
    for scenario_id in fact["scenario_ids"]:
        for condition_id in data["scenarios"][scenario_id]["condition_ids"]:
            condition_source = data["quantities"][condition_id]["source"]
            if condition_source["type"] == "request":
                return "unresolved_context"
            if condition_source["type"] == "fact":
                condition_fact = data["facts"][condition_source["id"]]
                if condition_fact.get("admission", {}).get("status") != "admitted":
                    return "unadmitted_context"
    if fact["rating"] in {"guaranteed", "recommended"}:
        return "admitted_supplier_rating"
    return "admitted_limited_evidence"


def quantity_availability(snapshot: RegistrySnapshot, quantity_id: str) -> str:
    """Availability is separate from evidence validity and design acceptance."""
    data = snapshot.data
    quantity = data["quantities"][quantity_id]
    if "availability" in quantity:
        return quantity["availability"]["state"]
    source = quantity["source"]
    if source["type"] == "request":
        request = data["information_requests"][source["id"]]
        return ("request_sent_pending" if request["status"] in {"sent", "replied"}
                else "missing_request_needed")
    return "present"
