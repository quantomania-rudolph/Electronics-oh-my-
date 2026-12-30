"""External evidence envelopes. These records never inject B1 facts or B5 results."""
from hashlib import sha256

from checks import canonical_json, digest
from interchange import identifier, label, loads, sha, shape, version, MAX_INPUT


def requests(specs, subject):
    if type(specs) is not dict or len(specs) > 128:
        raise ValueError("EXTERNAL_REQUESTS")
    result = {}
    for name, spec in sorted(specs.items()):
        identifier(name, "external request")
        shape(spec, ("schema_version", "model", "inputs", "conditions"), at=name)
        version(spec["schema_version"], name)
        model = spec["model"]
        shape(model, ("id", "version", "sha256"), at=name)
        identifier(model["id"], name)
        label(model["version"], name)
        sha(model["sha256"], name)
        for field in ("inputs", "conditions"):
            if type(spec[field]) is not dict or not spec[field]:
                raise ValueError(f"EXTERNAL_{field.upper()}: {name}")
        envelope = dict(spec, request_id=name, design_context=subject,
                        input_sha256=sha256_payload(spec["inputs"]))
        result[name] = dict(envelope, request_digest=digest("ev1-b6-external-request-v1", envelope))
    return result


def sha256_payload(value):
    return sha256(canonical_json(value).encode("ascii")).hexdigest()


def _pinned(pin, blob, limit, at):
    sha(pin, at)
    if blob is None:
        return "missing"
    if type(blob) is not bytes or len(blob) > limit:
        return "invalid_bytes"
    return "verified" if sha256(blob).hexdigest() == pin else "hash_mismatch"


def assess(request, submission, source_states):
    if submission is None:
        return {"state": "missing"}
    try:
        if type(submission) is not tuple or len(submission) != 2:
            raise ValueError("EXTERNAL_SUBMISSION_SHAPE")
        pin, blob = submission
        state = _pinned(pin, blob, MAX_INPUT, request["request_id"])
    except (ValueError, TypeError):
        return {"state": "invalid_submission"}
    entry = {"result_sha256": pin, "state": state}
    if state != "verified":
        return entry
    try:
        result = loads(blob)
        shape(result, ("schema_version", "request_digest", "model", "input_sha256",
                       "conditions", "status", "evidence", "outputs"), at="external result")
        version(result["schema_version"], "external result")
        sha(result["request_digest"], "request digest")
        sha(result["input_sha256"], "input digest")
        shape(result["model"], ("id", "version", "sha256"), at="external model")
        identifier(result["model"]["id"], "external model ID")
        label(result["model"]["version"], "external model version")
        sha(result["model"]["sha256"], "external model pin")
        if type(result["conditions"]) is not dict:
            raise ValueError("EXTERNAL_CONDITIONS")
        if result["model"] != request["model"]:
            return dict(entry, state="model_mismatch")
        if (result["request_digest"] != request["request_digest"]
                or result["input_sha256"] != request["input_sha256"]
                or sha256_payload(result["conditions"]) != sha256_payload(request["conditions"])):
            return dict(entry, state="stale")
        if result["status"] not in ("complete", "failed", "unavailable") or type(result["outputs"]) is not dict:
            raise ValueError("EXTERNAL_STATUS_OR_OUTPUTS")
        if result["status"] == "complete" and not result["outputs"]:
            raise ValueError("EXTERNAL_OUTPUTS_REQUIRED")
        if result["status"] != "complete" and result["outputs"]:
            raise ValueError("EXTERNAL_INCOMPLETE_OUTPUTS")
        evidence = result["evidence"]
        if type(evidence) is not dict or (result["status"] == "complete" and not evidence):
            raise ValueError("EXTERNAL_EVIDENCE_REQUIRED")
        for doc, link in evidence.items():
            shape(link, ("sha256", "revision", "locator"), at=doc)
            sha(link["sha256"], doc)
            label(link["locator"], doc)
            source = source_states.get(doc)
            if (not source or source["state"] != "verified" or
                    any(source[key] != link[key] for key in ("sha256", "revision"))):
                return dict(entry, state="invalid_evidence")
    except ValueError as error:
        return dict(entry, state="invalid_result", diagnostic=str(error))
    return dict(entry, state=result["status"], result=result)
