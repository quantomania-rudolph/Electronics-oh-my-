"""Shape validation for the JSON-only EV2 per-design semantic overlay."""
from jsonschema import Draft202012Validator

from catalog import SCHEMA


def _ref(name):
    return {"$ref": f"#/$defs/{name}"}


def _object(required, optional=None):
    return {"type": "object", "required": list(required), "additionalProperties": False,
            "properties": required | (optional or {})}


def _list(item):
    return {"type": "array", "uniqueItems": True, "items": item}


_id, _pin, _sha, _text = map(_ref, ("id", "pin", "sha256", "text"))
_scope = {"enum": ["design", "component", "port", "net", "relation"]}
_subject = {"scope": _scope, "subject": _id}
_OBSERVATION = _object(_subject | {
    "source": _ref("source"), "token": _text, "language": _text,
    "context": _ref("context"), "scenario": _id, "unit": _text,
    "lo": _ref("exact"), "hi": _ref("exact"), "uncertainty": {"enum": ["enclosed", "unknown"]},
    "cells": _list({"type": "integer", "minimum": 0}) | {"minItems": 1},
})
_REVERSE_FLOW = {"oneOf": [
    _object({"state": {"enum": ["inactive", "unknown"]}}),
    _object({"state": {"const": "active"}, "driver": _id, "absorber": _id,
             "participants": {"type": "object", "propertyNames": _id,
                              "additionalProperties": {"enum": ["driving", "absorbing", "inactive"]}},
             "drive_value": _id, "lineage_sha256": _sha}),
]}
_OVERLAY = _object({}, {
    "policies": _list(_pin),
    "classifications": _list(_object(_subject, {
        "roles": _list(_id), "classes": _list(_id),
        "conditions": {"type": "object", "propertyNames": _id, "additionalProperties": _text},
        "reverse_flow": _REVERSE_FLOW,
    })),
    "rule_conditions": _list(_object(_subject | {
        "pin": _pin, "conditions": {"type": "object", "minProperties": 1,
                                    "propertyNames": _id, "additionalProperties": _text},
    })),
    "bindings": _list(_object(_subject | {
        "value": _id, "role": _id, "concept": _pin, "context": _ref("context"),
        "origin": {"enum": ["source_fact", "reviewed_derived"]},
    }, {"observation": _OBSERVATION, "property": _id, "lineage_sha256": _sha})),
})
_VALIDATOR = Draft202012Validator(_OVERLAY | {"$defs": SCHEMA["$defs"]})
_OBSERVATION_VALIDATOR = Draft202012Validator(_OBSERVATION | {"$defs": SCHEMA["$defs"]})


def _validate(validator, obj):
    error = next(validator.iter_errors(obj), None)
    if error is not None:
        raise ValueError(f"{error.json_path}: {error.message}")


def validate_overlay(overlay):
    _validate(_VALIDATOR, overlay)
    for entry in overlay.get("bindings", ()):
        derived = entry["origin"] == "reviewed_derived"
        expected = {"lineage_sha256"} if derived else {"observation", "property"}
        actual = entry.keys() & {"lineage_sha256", "observation", "property"}
        if actual != expected:
            raise ValueError(f"{entry['value']}: wrong provenance fields for {entry['origin']}")


def validate_observation(observation):
    _validate(_OBSERVATION_VALIDATOR, observation)
