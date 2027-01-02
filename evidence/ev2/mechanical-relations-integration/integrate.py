"""Check and stage Track A/B integration without changing either source track."""
import argparse
from copy import deepcopy
from hashlib import file_digest
import json
from pathlib import Path
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EV2 = ROOT / "Engineering-Verification/EV2"
A = EV2 / "pilot/mechanical_relations_a"
B = EV2 / "pilot/electromechanical_relations_b"
sys.path.insert(0, str(EV2))
from index import Catalog, semantic_rule
from library import taxonomy as validate_taxonomy


def load(path):
    return json.loads(path.read_bytes())


def dump(path, data, *, sort_keys=True):
    path.write_text(json.dumps(data, indent=2, sort_keys=sort_keys, ensure_ascii=False) + "\n")


def fold(value):
    return " ".join(value.casefold().split())


def normalize(value):
    if isinstance(value, dict):
        return {key: normalize(item) for key, item in value.items()}
    if isinstance(value, list):
        return sorted(map(normalize, value), key=lambda x: json.dumps(x, sort_keys=True))
    return fold(value) if isinstance(value, str) else value


def merge_taxonomy(base, proposals):
    result = deepcopy(base)
    allowed = {"categories", "category_hints", "artifact_classification", "classification"}
    for proposal in proposals:
        if proposal.keys() - allowed:
            raise ValueError("Unknown taxonomy extension section")
        for section, records in proposal.items():
            target = result.setdefault(section, {})
            collision = target.keys() & records.keys()
            if collision:
                raise ValueError(f"Taxonomy {section} collision: {sorted(collision)}")
            target.update(records)
    duplicate = result["classification"].keys() & result.get("artifact_classification", {}).keys()
    if duplicate:
        raise ValueError(f"Cross-view classification collision: {sorted(duplicate)}")
    return result


def resolved_slot(catalog, slot):
    concept = catalog.records["concepts"][slot["concept"]]
    return normalize({key: value for key, value in slot.items() if key != "concept"} | {
        "type": {key: concept[key] for key in ("dimension", "unit", "semantic_role", "context")},
    })


def dependency_key(catalog, entry):
    return normalize({key: entry[key] for key in ("operator", "selector")} | {
        key: {role: resolved_slot(catalog, slot) for role, slot in entry[key].items()}
        for key in ("bindings", "outputs")
    })


def rule_key(catalog, entry):
    data = semantic_rule(entry)
    expr = data["expression"]
    expr["demand"] = resolved_slot(catalog, expr["demand"])
    limit = expr["limit"]
    if "slot" in limit:
        limit["slot"] = resolved_slot(catalog, limit["slot"])
    else:
        concept = catalog.records["concepts"][limit.pop("concept")]
        limit["type"] = {key: concept[key] for key in ("dimension", "unit", "semantic_role", "context")}
    return normalize(data)


def unique(catalog, table, key):
    seen = {}
    for pin, record in sorted(catalog.records[table].items()):
        signature = json.dumps(key(catalog, record), sort_keys=True)
        if signature in seen:
            raise ValueError(f"Equivalent normalized {table}: {seen[signature]}, {pin}")
        seen[signature] = pin
    return len(seen)


def compile_inventory():
    paths = sorted(EV2.glob("pilot/*/packs/*.json"))
    original = [p.read_bytes() for p in paths if p.parents[1] not in (A, B)]
    incoming = [p.read_bytes() for p in paths if p.parents[1] in (A, B)]
    old, new = Catalog(original), Catalog(original + incoming)
    for table, records in old.records.items():
        if any(new.records[table].get(key) != value for key, value in records.items()):
            raise ValueError(f"Original {table} changed")
    refs = new.records["terms"].keys() - old.records["terms"].keys()
    if any(new.records["terms"][pin]["state"] != "out_of_scope" for pin in refs):
        raise ValueError("Unexpected term counted as reference-only")
    return new, {
        "original": {"rules": len(old.records["rules"]), "dependencies": len(old.records["dependencies"])},
        "integrated": {"rules": unique(new, "rules", rule_key),
                       "dependencies": unique(new, "dependencies", dependency_key)},
        "additions": {"rules": len(new.records["rules"]) - len(old.records["rules"]),
                      "dependencies": len(new.records["dependencies"]) - len(old.records["dependencies"]),
                      "reference_only": len(refs),
                      "variant_profiles": len(new.records["variants"]) - len(old.records["variants"]),
                      "part_facts": {"NSK-6204": 4, "Thomson_HD24-B017_existing_fact_reprojected": 1}},
        "semantic_sha256": new.summary["semantic_sha256"],
    }


def requests():
    rows = []
    for item in load(A / "supplier-requests.json")["requests"]:
        rows.append({
            "track": "A", "manufacturer": item["manufacturer"], "sku": item["sku"],
            "missing_field": item["missing_field"], "units": item["units"], "conditions": item["conditions"],
            "citation_or_gap": item["existing_citation"], "blocked_decision": item["decision_blocked"],
            "support_url": item["support_url"], "draft_question": item["question"], "status": item["status"],
        })
    for item in load(B / "evidence-requests.json"):
        rows.append({
            "track": "B", "manufacturer": item["manufacturer"], "sku": item["component_sku"],
            "missing_field": item["missing_field"], "units": None,
            "conditions": item["missing_field"], "citation_or_gap": item["existing_citation_or_gap"],
            "blocked_decision": item["blocks_decision"], "support_url": item["public_support_link"],
            "draft_question": item["draft_question"], "status": item["status"],
        })
    seen = set()
    for row in rows:
        sku = fold(row["sku"])
        if "hd24-b017" in sku:
            sku = "hd24-b017"
        key = (sku, fold(row["missing_field"]), fold(row["conditions"]))
        if key in seen or row["status"] != "not_contacted":
            raise ValueError(f"Duplicate or non-draft supplier request: {key}")
        seen.add(key)
    return {"version": "ev2.integrated.supplier-requests@1",
            "requests": sorted(rows, key=lambda row: (fold(row["sku"]), fold(row["missing_field"])))}


def private_cache(a_cache, b_cache, thomson_cache, output):
    entries = {}
    def check(slot, path, doc):
        if path.stat().st_size != doc["bytes"]:
            raise ValueError(f"Source size mismatch: {slot}")
        with path.open("rb") as source:
            digest = file_digest(source, "sha256").hexdigest()
        if digest != doc["sha256"]:
            raise ValueError(f"Source byte mismatch: {slot}")
        entry, _ = entries.setdefault(digest, ({"bytes": doc["bytes"], "uses": []}, path))
        entry["uses"].append({"slot": slot, "filename": path.name, "uri": doc["uri"], "revision": doc["revision"]})

    for key, doc in load(A / "sources.json").items():
        check("track-a/" + key, a_cache / doc["file"], doc)
    for key, doc in load(B / "sources.json")["sources"].items():
        location = ROOT if doc["base"] == "repo" else b_cache
        check("track-b/" + key, location / doc["path"], doc)
    doc = load(A / "part-facts.json")["thomson"]["source"]
    check("track-a/thomson", thomson_cache / doc["file"], doc)
    if not output.is_dir() or output.stat().st_mode & 0o077:
        raise ValueError("Bundle output must be an existing private directory")
    index = {digest: entry for digest, (entry, _) in sorted(entries.items())}
    dump(output / "source-cache-inventory.json", index)
    archives = {}
    for name, large in (("small-sources.tar", False), ("large-nsk.tar", True)):
        target = output / name
        with tarfile.open(target, "w") as archive:
            for digest, (entry, path) in sorted(entries.items()):
                if (entry["bytes"] > 100_000_000) != large:
                    continue
                header = tarfile.TarInfo(digest + "/" + path.name)
                header.size = entry["bytes"]
                header.mode = 0o600
                with path.open("rb") as source:
                    archive.addfile(header, source)
        target.chmod(0o600)
        with target.open("rb") as stream:
            archives[name] = {"sha256": file_digest(stream, "sha256").hexdigest(),
                              "bytes": target.stat().st_size}
    return {"sources": len(index), "uses": sum(len(x["uses"]) for x in index.values()),
            "archives": archives}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base-taxonomy", "out", "a-cache", "b-cache", "thomson-cache", "private-output"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    catalog, inventory = compile_inventory()
    proposals = [load(A / "taxonomy-extension.json"), load(B / "taxonomy-proposal.json")]
    merged = merge_taxonomy(load(args.base_taxonomy), proposals)
    for proposal in proposals:
        for table in ("classification", "artifact_classification"):
            for pin in proposal.get(table, {}):
                if pin not in catalog.owners:
                    raise ValueError(f"Taxonomy proposal targets missing record: {pin}")
    dump(args.out / "taxonomy.json", merged, sort_keys=False)
    validate_taxonomy(args.out / "taxonomy.json")
    dump(args.out / "supplier-requests.json", requests())
    inventory["source_cache"] = private_cache(args.a_cache, args.b_cache, args.thomson_cache, args.private_output)
    dump(args.out / "inventory.json", inventory)
    print(json.dumps(inventory, sort_keys=True))


if __name__ == "__main__":
    main()
