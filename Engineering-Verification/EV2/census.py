"""Independent expected coverage authorization and exact inventory comparison."""
import re

from catalog_text import digest

_ID = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,127}")
KEYS = ("family", "scope", "subject", "scenario")
_FIELDS = set(KEYS) | {"critical"}


def key(row):
    return tuple(row[field] for field in KEYS)


def prepare(catalog, ev1_lock, scenario, subjects, expected=None, receipt=None):
    """Validate distinct expected rows and verify the independently supplied digest."""
    if expected is None:
        if receipt is not None:
            raise ValueError("census receipt requires an expected census document")
        return None, False, []
    if (type(expected) is not dict or expected.keys() != {"version", "rows"}
            or expected["version"] not in ("ev2.census@1", "ev2.census@2") or type(expected["rows"]) is not list
            or not 1 <= len(expected["rows"]) <= 200):
        raise ValueError("invalid expected census document")
    version = expected["version"]
    optional = {"exclusion_reason"}
    if version == "ev2.census@2":
        optional.add("any_of")
    rows = {}
    for row in expected["rows"]:
        if (type(row) is not dict or row.keys() - optional != _FIELDS
                or any(type(row[field]) is not str or not _ID.fullmatch(row[field]) for field in KEYS)
                or type(row["critical"]) is not bool or row["scenario"] != scenario
                or (row["scope"], row["subject"]) not in subjects):
            raise ValueError("expected census requires an exact active family/subject/scenario")
        if "exclusion_reason" in row:
            reason = row["exclusion_reason"]
            if type(reason) is not str or not reason.strip() or len(reason) > 400:
                raise ValueError("invalid independently reviewed exclusion reason")
        if "any_of" in row:
            row = row | {"any_of": _requirements(catalog, row)}
        identity = key(row)
        if identity in rows:
            raise ValueError("duplicate expected census key")
        rows[identity] = row
    canonical = [rows[identity] for identity in sorted(rows)]
    packs = {pin: item["sha256"] for pin, item in catalog.summary["packs"].items()}
    domain = "ev2-expected-coverage@" + version.rsplit("@", 1)[1]
    pin = digest([domain, ev1_lock, scenario, packs, canonical])
    if receipt is not None and receipt != pin:
        raise ValueError("independent census receipt mismatch or stale scope")
    return pin, receipt is not None, canonical


def reconcile(expected, provided, verified):
    diagnostics = {"missing": [], "unexpected": [], "criticality_mismatch": [], "exclusion_unreviewed": []}
    if not verified:
        return diagnostics, []
    authored = {key(row): row for row in provided}
    required = {key(row): row for row in expected}
    diagnostics["missing"] = [required[item] for item in sorted(required.keys() - authored.keys())]
    diagnostics["unexpected"] = [authored[item] for item in sorted(authored.keys() - required.keys())]
    for item in sorted(required.keys() & authored.keys()):
        wanted, submitted = required[item], authored[item]
        if wanted["critical"] != submitted["critical"]:
            diagnostics["criticality_mismatch"].append({"expected": wanted, "submitted": submitted})
        if submitted["state"] == "excluded" and wanted.get("exclusion_reason") != submitted["reason"]:
            diagnostics["exclusion_unreviewed"].append({"expected": wanted, "submitted": submitted})
    open_rows = list(diagnostics["missing"])
    open_rows.extend(row["expected"] for group in ("criticality_mismatch", "exclusion_unreviewed")
                     for row in diagnostics[group])
    return diagnostics, [row for row in {key(row): row for row in open_rows}.values() if row["critical"]]


def _requirements(catalog, row):
    """Canonical OR of nonempty AND clauses over exact selected evidence."""
    clauses = row["any_of"]
    if type(clauses) is not list or not 1 <= len(clauses) <= 16:
        raise ValueError("census any_of requires 1–16 alternatives")
    records = catalog.records["rules"] | catalog.records["dependencies"]
    normalized = []
    for clause in clauses:
        if type(clause) is not list or not 1 <= len(clause) <= 16:
            raise ValueError("census alternative requires 1–16 simultaneous evidence identities")
        seen = set()
        for item in clause:
            if type(item) is not dict or item.keys() != {"pin", "bindings"} or type(item["pin"]) is not str:
                raise ValueError("invalid census evidence identity")
            pin = item["pin"]
            record = records.get(pin)
            if record is None or record["selector"]["scope"] != row["scope"] or pin in seen:
                raise ValueError("census evidence requires unique exact pins in the family scope")
            bindings = item["bindings"]
            if (type(bindings) is not dict or bindings.keys() !=
                    record["bindings"].keys() | record.get("outputs", {}).keys()
                    or any(type(value) is not str or not _ID.fullmatch(value) for value in bindings.values())):
                raise ValueError("census evidence requires exact complete B3 bindings")
            seen.add(pin)
        normalized.append(sorted(clause, key=digest))
    if len({digest(clause) for clause in normalized}) != len(normalized):
        raise ValueError("duplicate census evidence alternative")
    return sorted(normalized, key=digest)


def evidence_states(expected, provided, verified, selected, outcomes=None, *, semantic=False):
    """Keep inventory reconciliation and independently authorized discharge separate."""
    authored = {key(row): row for row in provided}
    reviewed = {key(row): row for row in expected} if verified else {}
    results = []
    for identity in sorted(authored.keys() | reviewed.keys()):
        wanted, row = reviewed.get(identity), authored.get(identity)
        state = "unassessed"
        unapproved = []
        if wanted is not None:
            if row is None:
                state = "missing"
            elif wanted["critical"] != row["critical"]:
                state = "criticality_mismatch"
            elif row["state"] == "excluded":
                if wanted.get("exclusion_reason") != row["reason"]:
                    state = "exclusion_unreviewed"
                elif semantic:
                    state = "excluded"
            elif row["state"] == "unresolved":
                state = "unresolved"
            elif semantic and "any_of" in wanted:
                def target(pin):
                    return (pin, row["scope"], row["subject"])

                supplied = {digest({"pin": pin, "bindings": selected[target(pin)]}): pin for pin in row["pins"]}
                clauses = [{digest(item) for item in clause} for clause in wanted["any_of"]]
                allowed = set().union(*clauses)
                unapproved = sorted(supplied[entry] for entry in supplied.keys() - allowed)
                if unapproved:
                    state = "unapproved_evidence"
                elif not any(clause <= supplied.keys() for clause in clauses):
                    state = "incomplete_evidence"
                elif outcomes is None:
                    state = "pending_outcomes"
                else:
                    passed = {entry for entry, pin in supplied.items() if outcomes.get(target(pin)) == "PASS"}
                    state = "discharged" if any(clause <= passed for clause in clauses) else "evidence_not_passing"
        source = wanted if wanted is not None else row
        results.append({**{field: source[field] for field in KEYS}, "critical": source["critical"],
                        "state": state, "unapproved_pins": unapproved})
    return results


def evidence_status(states, verified):
    if not verified or not states or all(row["state"] == "unassessed" for row in states):
        return "unassessed"
    if all(row["state"] in ("excluded", "discharged") for row in states):
        return "discharged"
    return "open"
