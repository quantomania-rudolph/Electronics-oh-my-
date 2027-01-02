"""Explicit application requests and their independent review subjects."""
import re

from index import digest
import census
import projection
from review import validate_overlay

_ID = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,127}")
_MAX = 200


def _shape(value, keys):
    if type(value) is not dict or value.keys() != set(keys):
        raise ValueError(f"expected exactly {', '.join(keys)}")


def selections(catalog, design, request):
    _shape(request, ("version", "applications", "open_requirements",
                     *(("coverage",) if type(request) is dict and "coverage" in request else ())))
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
    inventory(design, request, selected)
    return selected


def inventory(design, request, selected, subjects=None):
    """Validate the agent's exact disclosed census, including exclusions and gaps."""
    rows = request.get("coverage", [])
    if type(rows) is not list or len(rows) > _MAX:
        raise ValueError("coverage inventory accepts up to 200 family/subject rows")
    seen, covered = set(), set()
    for row in rows:
        _shape(row, ("family", "scope", "subject", "scenario", "critical", "state", "reason", "pins"))
        family, scope, subject = (row[k] for k in ("family", "scope", "subject"))
        if (any(type(label) is not str or not _ID.fullmatch(label) for label in (family, scope, subject))
                or scope not in {"design", "component", "port", "net", "relation"}
                or row["scenario"] != design["scenario"] or type(row["critical"]) is not bool
                or (subjects is not None and (scope, subject) not in subjects)):
            raise ValueError("coverage requires a family and exact active graph subject")
        if (type(row["reason"]) is not str or not row["reason"].strip() or len(row["reason"]) > 400
                or row["state"] not in ("selected", "excluded", "unresolved")):
            raise ValueError("coverage requires a disposition and reason")
        keys = row["pins"]
        if (type(keys) is not list or any(type(pin) is not str for pin in keys)
                or len(set(keys)) != len(keys) or bool(keys) != (row["state"] == "selected")):
            raise ValueError("selected coverage alone references selected exact pins")
        links = {(pin, scope, subject) for pin in keys}
        if links - selected.keys() or (family, scope, subject) in seen:
            raise ValueError("duplicate coverage row or coverage references an unselected application")
        seen.add((family, scope, subject))
        covered.update(links)
    if "coverage" in request and covered != selected.keys():
        raise ValueError("coverage inventory must account for all selected applications")
    return sorted((row | {"pins": sorted(row["pins"])} for row in rows), key=digest)


def approval_subject(catalog, ev1_lock, request, overlay, census_pin=None):
    from runtime import engine_pin, overlay_receipt

    normalized = {"version": request["version"],
                  "applications": sorted(request["applications"], key=digest),
                  "open_requirements": sorted(set(request["open_requirements"]))}
    if "coverage" in request:
        normalized["coverage"] = sorted((row | {"pins": sorted(row["pins"])} for row in request["coverage"]), key=digest)
    packs = {pin: entry["sha256"] for pin, entry in catalog.summary["packs"].items()}
    return digest(["ev2-guided-review@2", engine_pin(), ev1_lock, packs, normalized,
                   overlay_receipt(catalog, ev1_lock, overlay), census_pin])


def plan(catalog, design, request, *, artifacts=None, overlay=None, expected_census=None, census_receipt=None, projection_claims=None):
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
    coverage = inventory(design, request, decisions, subjects)
    pin, verified, expected = census.prepare(catalog, manifest["lock_sha256"], design["scenario"],
                                              subjects, expected_census, census_receipt)
    diagnostics, _ = census.reconcile(expected, coverage, verified)
    evidence = census.evidence_states(expected, coverage, verified, decisions,
                                      semantic=bool(expected_census and expected_census["version"] == "ev2.census@2"))
    records = catalog.records["rules"] | catalog.records["dependencies"]
    approval = approval_subject(catalog, manifest["lock_sha256"], request, overlay, pin if verified else None)
    cycle_policies = [{"policy": projection.POLICY, "pin": rule, "scope": scope, "subject": subject,
                       "review_sha256": receipt} for rule, scope, subject in sorted(decisions)
                      if (receipt := projection.policy_subject(approval, rule, scope, subject)) is not None]
    return {"expected_census_subject": pin, "census_verified": verified, "census_diagnostics": diagnostics,
            "coverage_inventory": coverage, "family_evidence": evidence,
            "semantic_coverage_status": census.evidence_status(evidence, verified and expected_census["version"] == "ev2.census@2"),
            "coverage_status": ("unassessed" if not verified else "mismatch" if any(diagnostics.values())
                                else "reconciled_census_scope"),
            "approval_subject": approval, "projection_review_subjects": projection.prepare(catalog, projection_claims),
            "cycle_policy_review_subjects": cycle_policies,
            "overlay_review_subject": overlay_receipt(catalog, manifest["lock_sha256"], overlay),
            "catalog_packs": {pin: entry["sha256"] for pin, entry in catalog.summary["packs"].items()},
            "review_subjects": {
                pin: {"review_sha256": record_receipt(records[pin]), "sources": records[pin]["sources"]}
                for pin in sorted({key[0] for key in decisions})
            },
            "ev1_lock": manifest["audit_lock"], "ev1_lock_sha256": manifest["lock_sha256"],
            "source_artifacts": manifest["source_artifacts"], "open_requirements": request["open_requirements"],
            "applications": len(decisions), "status": manifest["status"]}


def export(catalog, design, request, *, artifacts=None, overlay=None, trusted_receipts=(),
           expected_census=None, census_receipt=None, projection_claims=None):
    """Release the exact B6 design under an independently approved application pin."""
    checked = plan(catalog, design, request, artifacts=artifacts, overlay=overlay,
                   expected_census=expected_census, census_receipt=census_receipt, projection_claims=projection_claims)
    if checked["status"] != "valid" or any(item["state"] != "verified" for item in checked["source_artifacts"].values()):
        raise ValueError("reviewed export requires all declared B6 source bytes verified")
    if checked["approval_subject"] not in trusted_receipts:
        raise ValueError("guided application approval missing or stale")
    if checked["census_verified"] and any(checked["census_diagnostics"].values()):
        raise ValueError("reviewed export has an unreconciled expected census")
    return {"export_kind": "native_structural", "guided_outcomes_evaluated": False,
            "plan": checked, "design": design, "application": request, "overlay": overlay or {}}
