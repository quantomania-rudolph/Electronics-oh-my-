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
            or expected["version"] != "ev2.census@1" or type(expected["rows"]) is not list
            or not 1 <= len(expected["rows"]) <= 200):
        raise ValueError("invalid expected census document")
    rows = {}
    for row in expected["rows"]:
        if (type(row) is not dict or row.keys() - {"exclusion_reason"} != _FIELDS
                or any(type(row[field]) is not str or not _ID.fullmatch(row[field]) for field in KEYS)
                or type(row["critical"]) is not bool or row["scenario"] != scenario
                or (row["scope"], row["subject"]) not in subjects):
            raise ValueError("expected census requires an exact active family/subject/scenario")
        if "exclusion_reason" in row:
            reason = row["exclusion_reason"]
            if type(reason) is not str or not reason.strip() or len(reason) > 400:
                raise ValueError("invalid independently reviewed exclusion reason")
        identity = key(row)
        if identity in rows:
            raise ValueError("duplicate expected census key")
        rows[identity] = row
    canonical = [rows[identity] for identity in sorted(rows)]
    packs = {pin: item["sha256"] for pin, item in catalog.summary["packs"].items()}
    pin = digest(["ev2-expected-coverage@1", ev1_lock, scenario, packs, canonical])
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
