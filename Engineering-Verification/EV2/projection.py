"""Independent review subjects for shipped numeric source projections."""
from catalog_text import digest

_POLICY_RULE = "EOM-R-500076"
POLICY = "lact_one_minute_on_in_four"
_FIELDS = ("source_sha256", "row", "column", "original_value", "original_unit", "transform", "conditions")


def required(catalog, record):
    # EV2 v1 source records do not carry a trustworthy manufacturer type.
    # Require a separate projection for every catalog literal, regardless of
    # rule/pack namespace or editable source labels. Bound operands use the
    # separate binding/evidence path; synthetic records cannot be admitted.
    limit = record.get("expression", {}).get("limit", {})
    if "lo" not in limit and "hi" not in limit:
        return False
    return catalog.packs[catalog.owners[record["pin"]]]["purpose"] == "catalog"

def subject(catalog, record, claim):
    if type(claim) is not dict or claim.keys() != set(_FIELDS):
        raise ValueError("projection requires exact source, row, column, original value/unit, transform and conditions")
    if any(type(claim[field]) is not str or not claim[field].strip() or len(claim[field]) > 600
           for field in _FIELDS):
        raise ValueError("invalid projection field")
    # The checked literal's canonical concept and all selector/operand
    # conditions are part of this distinct review, including after repacking.
    from runtime import record_receipt

    citation = [item for item in record["sources"] if item["sha256"] == claim["source_sha256"]]
    if not citation:
        raise ValueError("projection requires an exact cited source digest")
    limit = catalog.records["concepts"][record["expression"]["limit"]["concept"]]
    concepts = {slot["concept"]: catalog.records["concepts"][slot["concept"]]
                for slot in record["bindings"].values()}
    variants = {pin: catalog.records["variants"][pin] for pin in record["selector"].get("variants", ())}
    return digest(["ev2-source-projection@1", record_receipt(record), limit, concepts, variants, claim])


def prepare(catalog, claims=None):
    if claims is None:
        return {}
    if type(claims) is not dict or len(claims) > 200:
        raise ValueError("projection input requires up to 200 exact rule claims")
    subjects = {}
    for pin, claim in sorted(claims.items()):
        record = catalog.records["rules"].get(pin)
        if record is None or not required(catalog, record):
            raise ValueError("projection claim requires a supported literal rule pin")
        subjects[pin] = subject(catalog, record, claim)
    return subjects


def requires_cycle_policy(pin):
    return pin.split("@")[0] == _POLICY_RULE


def policy_subject(application, pin, scope, subject_id):
    if application is None or not requires_cycle_policy(pin):
        return None
    return digest(["ev2-named-cycle-policy@1", POLICY, application, pin, scope, subject_id])
