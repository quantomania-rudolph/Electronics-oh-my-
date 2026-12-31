"""Validate and import versioned EV2 catalog packs as inert JSON."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent
SCHEMA_VERSION = "ev2.catalog@1"
MAX_PACK_BYTES = 4 * 1024 * 1024
TABLES = {
    "vocabulary": ("concepts", "terms"),
    "component": ("rules", "policies"),
    "dependency": ("dependencies",),
    "variant": ("variants",),
}
DECISIONS = ("accepted", "rejected", "duplicate", "quarantined")
SCHEMA = json.loads((ROOT / "catalog.schema.json").read_bytes())
VALIDATORS = {
    schema["properties"]["library"]["const"]: Draft202012Validator(
        schema | {"$defs": SCHEMA["$defs"]}
    )
    for schema in SCHEMA["oneOf"]
}


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _invalid_number(token):
    raise ValueError(f"use exact strings for numbers: {token}")


def _fail(condition, message):
    if not condition:
        raise ValueError(message)


def load_pack(blob: bytes) -> dict:
    """Decode and validate the local shape of one UTF-8 pack."""
    _fail(len(blob) <= MAX_PACK_BYTES, "catalog pack byte limit exceeded")
    try:
        pack = json.loads(blob.decode("utf-8"), object_pairs_hook=_pairs,
                          parse_float=_invalid_number, parse_constant=_invalid_number)
    except RecursionError as error:
        raise ValueError("catalog JSON nesting limit exceeded") from error
    library = pack.get("library") if isinstance(pack, dict) else None
    _fail(isinstance(library, str) and library in VALIDATORS, "unknown catalog library")
    error = next(VALIDATORS[library].iter_errors(pack), None)
    if error is not None:
        raise ValueError(f"{error.json_path}: {error.message}")
    # Reject lone surrogate escapes before serialization or term indexing.
    _canonical(pack).encode("utf-8")
    return pack


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _normalized(value):
    if isinstance(value, dict):
        return {key: _normalized(child) for key, child in value.items()}
    if isinstance(value, list):
        return sorted(map(_normalized, value), key=_canonical)
    return value


def _trace_key(source):
    return tuple(source[key] for key in ("uri", "revision", "sha256", "locator", "native_id"))


def _validate_trace(pack, records, local):
    counts = Counter()
    sources = set()
    accepted = set()
    for trace in pack["import"]["trace"]:
        decision = trace["decision"]
        target = trace.get("target")
        key = _trace_key(trace["source"])
        _fail(key not in sources, f"{pack['pack']}: repeated source candidate {key}")
        sources.add(key)
        _fail((target is None) == (decision == "rejected"),
              f"{pack['pack']}: inconsistent target for import decision {decision}")
        if target is not None:
            _fail(target in records, f"{pack['pack']}: unresolved trace target {target}")
            _fail(pack["purpose"] == records[target][2],
                  f"{pack['pack']}: import trace crosses catalog and synthetic purposes")
        if decision in ("accepted", "quarantined"):
            _fail(target in local, f"{pack['pack']}: {decision} target must be local")
            record = records[target][1]
            _fail((decision == "quarantined") == (record.get("review", {}).get("state") == "quarantined"),
                  f"{target}: trace and review quarantine states differ")
            _fail(trace["source"] in record["sources"], f"{target}: primary source missing from target")
            accepted.add(target)
        counts[decision] += 1
    _fail(local == accepted, f"{pack['pack']}: missing import trace for {sorted(local - accepted)}")
    return {decision: counts[decision] for decision in DECISIONS}


def _validate_record(table, record, resolve):
    pin = record["pin"]
    if table == "concepts":
        if "variant" in record["context"]:
            resolve(record["context"]["variant"], "variants")
    elif table == "terms":
        state = record["state"]
        candidates = [resolve(candidate, "concepts") for candidate in record["candidates"]]
        if "variant" in record.get("context", {}):
            resolve(record["context"]["variant"], "variants")
        if state == "mapped":
            _fail(len(candidates) == 1 and "context" in record and "reviewer" in record,
                  f"{pin}: mapping requires one concept, context and a reviewer")
            context = record["context"]
            for key, value in candidates[0]["context"].items():
                _fail(context.get(key) == value, f"{pin}: mapped concept context differs for {key}")
        elif state == "ambiguous":
            _fail(len(candidates) >= 2, f"{pin}: ambiguity requires multiple candidate concepts")
        else:
            _fail(not candidates, f"{pin}: unexpected candidate concepts")
            if state == "out_of_scope":
                _fail("reviewer" in record, f"{pin}: out-of-scope terms require review")
    elif table in ("rules", "dependencies"):
        review = record["review"]
        _fail(review["state"] != "reviewed" or {"reviewer", "receipt_sha256"} <= review.keys(),
              f"{pin}: reviewed state requires reviewer and receipt")
        for variant in record["selector"].get("variants", ()):
            resolve(variant, "variants")
        for binding in (*record["bindings"].values(), *record.get("outputs", {}).values()):
            resolve(binding["concept"], "concepts")
            if "variant" in binding:
                resolve(binding["variant"], "variants")
        if table == "rules":
            _validate_rule(record, resolve)


def _validate_rule(record, resolve):
    pin, expr, bindings = record["pin"], record["expression"], record["bindings"]
    _fail(("policy" in record) == (record["activation"] == "policy"),
          f"{pin}: policy activation requires exactly one policy pin")
    if "policy" in record:
        resolve(record["policy"], "policies")
    if record["activation"] == "universal":
        _fail(record["selector"] == {"scope": "design"}, f"{pin}: universal rules cannot filter designs")
    demand = expr["demand"]
    _fail(demand in bindings, f"{pin}: undeclared demand binding")
    limit = expr["limit"]
    if "binding" in limit:
        name = limit["binding"]
        _fail(name in bindings and name != demand, f"{pin}: limit requires a distinct declared binding")
        limit_concept = bindings[name]["concept"]
        used = {demand, name}
    else:
        _fail(Fraction(limit["lo"]) <= Fraction(limit["hi"]), f"{pin}: reversed exact bounds")
        limit_concept = limit["concept"]
        used = {demand}
    _fail(used == bindings.keys(), f"{pin}: unconsumed rule bindings")
    left = resolve(bindings[demand]["concept"], "concepts")
    right = resolve(limit_concept, "concepts")
    _fail(all(left[key] == right[key] for key in ("dimension", "unit"))
          and left["context"]["kind"] == right["context"]["kind"],
          f"{pin}: incompatible comparison quantity types")


def import_packs(blobs, *, allow_synthetic=False) -> dict:
    """Return validated pack pins, content digests and import counts. No activation."""
    packs = {}
    records = {}
    local = {}
    for blob in blobs:
        pack = load_pack(blob)
        pin = pack["pack"]
        _fail(pin not in packs and pin not in records, f"duplicate catalog pin: {pin}")
        _fail(allow_synthetic or pack["purpose"] == "catalog", f"{pin}: synthetic pack needs opt-in")
        packs[pin] = (pack, sha256(blob).hexdigest())
        local[pin] = set()
        for table in TABLES[pack["library"]]:
            for record in pack[table]:
                key = record["pin"]
                _fail(key not in records and key not in packs, f"duplicate catalog pin: {key}")
                records[key] = table, record, pack["purpose"]
                local[pin].add(key)

    _fail(bool(packs), "expected at least one catalog pack")
    for table, record, purpose in records.values():
        def resolve(pin, expected):
            item = records.get(pin)
            _fail(item is not None and item[0] == expected and item[2] == purpose,
                  f"{record['pin']}: unresolved {expected} reference {pin}")
            return item[1]

        _validate_record(table, record, resolve)

    summaries = {}
    pack_documents = []
    for pin, (pack, digest) in sorted(packs.items()):
        if pack["purpose"] == "catalog":
            _fail(all(source["method"] != "synthetic" for source in _sources(pack)),
                  f"{pin}: synthetic source in catalog pack")
        counts = _validate_trace(pack, records, local[pin])
        summaries[pin] = {"library": pack["library"], "sha256": digest,
                          "count": len(local[pin]), "import": counts}
        pack_documents.append(_normalized(pack))
    return {"schema_version": SCHEMA_VERSION, "packs": summaries,
            "semantic_sha256": sha256(_canonical(pack_documents).encode("utf-8")).hexdigest()}


def _sources(pack):
    for trace in pack["import"]["trace"]:
        yield trace["source"]
    for table in TABLES[pack["library"]]:
        for record in pack[table]:
            yield from record["sources"]
            for alias in record.get("aliases", ()):
                yield from alias["sources"]


def _read(path):
    with Path(path).open("rb") as handle:
        return handle.read(MAX_PACK_BYTES + 1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "import"):
        command = subcommands.add_parser(name)
        command.add_argument("--allow-synthetic", action="store_true")
        command.add_argument("paths", nargs="+")
    args = parser.parse_args(argv)
    try:
        result = import_packs(map(_read, args.paths), allow_synthetic=args.allow_synthetic)
    except (OSError, ValueError) as error:
        parser.exit(2, f"catalog: {error}\n")
    print(_canonical(result if args.command == "import" else {"valid": True, "packs": sorted(result["packs"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
