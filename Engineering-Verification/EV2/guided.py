"""Explicit application requests and their independent review subjects."""
import re

from index import digest
from review import validate_overlay

_ID = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,127}")
_MAX = 200


def _shape(value, keys):
    if type(value) is not dict or value.keys() != set(keys):
        raise ValueError(f"expected exactly {', '.join(keys)}")


def selections(catalog, design, request):
    _shape(request, ("version", "applications", "open_requirements"))
    if request["version"] != "ev2.guided@1":
        raise ValueError("unsupported guided request version")
    items, gaps = request["applications"], request["open_requirements"]
    if type(items) is not list or type(gaps) is not list or len(items) + len(gaps) > _MAX or not (items or gaps):
        raise ValueError("request needs 1–200 selections and/or open requirements")
    if any(type(gap) is not str or not gap.strip() or len(gap) > 400 for gap in gaps):
        raise ValueError("each open requirement needs a short explanation")
    records = catalog.records["rules"] | catalog.records["dependencies"]
    values = design["dependency_graph"]["values"]
    selected = {}
    for item in items:
        _shape(item, ("pin", "scope", "subject", "scenario", "bindings"))
        pin, scope, subject = item["pin"], item["scope"], item["subject"]
        if type(pin) is not str or pin not in records or scope != records[pin]["selector"]["scope"]:
            raise ValueError("selection requires an exact rule/dependency revision and matching scope")
        if type(subject) is not str or not _ID.fullmatch(subject) or item["scenario"] != design["scenario"]:
            raise ValueError("selection requires an explicit subject in the design scenario")
        record = records[pin]
        binding = item["bindings"]
        required = record["bindings"].keys() | record.get("outputs", {}).keys()
        _shape(binding, sorted(required))
        for name, value in binding.items():
            if value is None:
                continue
            if type(value) is not str or value not in values or design["scenario"] not in values[value]["scenarios"]:
                raise ValueError(f"{pin} {name}: invalid or out-of-scenario B3 value")
            entry = values[value]
            slot = (record["bindings"] | record.get("outputs", {}))[name]
            concept = catalog.records["concepts"][slot["concept"]]
            if (entry["unit"], entry["kind"]) != (concept["unit"], concept["context"]["kind"]):
                raise ValueError(f"{pin} {name}: incompatible unit or quantity kind")
        key = pin, scope, subject
        if key in selected:
            raise ValueError(f"repeated application of {pin} to {subject}")
        selected[key] = binding
    return selected


def approval_subject(catalog, ev1_lock, request, overlay):
    from runtime import engine_pin, overlay_receipt

    normalized = {"version": request["version"],
                  "applications": sorted(request["applications"], key=digest),
                  "open_requirements": sorted(set(request["open_requirements"]))}
    packs = {pin: entry["sha256"] for pin, entry in catalog.summary["packs"].items()}
    return digest(["ev2-guided-review@1", engine_pin(), ev1_lock, packs, normalized,
                   overlay_receipt(catalog, ev1_lock, overlay)])


def plan(catalog, design, request, *, artifacts=None, overlay=None):
    """Validate through B6 and prepare a review subject for exact authored data."""
    from verification import validate
    from runtime import _subjects, overlay_receipt, record_receipt

    decisions = selections(catalog, design, request)
    manifest = validate(design, artifacts=artifacts)
    overlay = {} if overlay is None else overlay
    validate_overlay(overlay)
    subjects = _subjects(design, catalog, {})
    for _, scope, key in decisions:
        if (scope, key) not in subjects:
            raise ValueError(f"selection requires an active graph subject: {scope}/{key}")
    records = catalog.records["rules"] | catalog.records["dependencies"]
    return {"approval_subject": approval_subject(catalog, manifest["lock_sha256"], request, overlay),
            "overlay_review_subject": overlay_receipt(catalog, manifest["lock_sha256"], overlay),
            "catalog_packs": {pin: entry["sha256"] for pin, entry in catalog.summary["packs"].items()},
            "review_subjects": {
                pin: {"review_sha256": record_receipt(records[pin]), "sources": records[pin]["sources"]}
                for pin in sorted({key[0] for key in decisions})
            },
            "ev1_lock": manifest["audit_lock"], "ev1_lock_sha256": manifest["lock_sha256"],
            "source_artifacts": manifest["source_artifacts"], "open_requirements": request["open_requirements"],
            "applications": len(decisions), "status": manifest["status"]}


def export(catalog, design, request, *, artifacts=None, overlay=None, trusted_receipts=()):
    """Release the exact B6 design under an independently approved application pin."""
    checked = plan(catalog, design, request, artifacts=artifacts, overlay=overlay)
    if checked["approval_subject"] not in trusted_receipts:
        raise ValueError("guided application approval missing or stale")
    return {"plan": checked, "design": design, "application": request, "overlay": overlay or {}}
