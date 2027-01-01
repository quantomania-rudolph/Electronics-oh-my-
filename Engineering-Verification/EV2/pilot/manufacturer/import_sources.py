"""Replay bound source projections against privately staged, pinned originals."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parent
EV2 = ROOT.parents[1]
sys.path.insert(0, str(EV2))
from catalog import import_packs

INVENTORY = json.loads((ROOT / "sources.json").read_bytes())


def verify_bytes(path, doc, key):
    with path.open("rb") as stream:
        raw = stream.read(doc["bytes"] + 1)
    if len(raw) != doc["bytes"] or sha256(raw).hexdigest() != doc["sha256"]:
        raise ValueError(f"source pin mismatch: {key}")


def fetch(manufacturer, inventory=INVENTORY):
    """Stage pinned manufacturer references privately without accepting a changed revision."""
    manufacturer.mkdir(parents=True, exist_ok=True)
    for key, doc in inventory["documents"].items():
        if doc["cache"] != "manufacturer":
            continue
        target = manufacturer / doc["file"]
        if target.is_file():
            verify_bytes(target, doc, key)
            continue
        with NamedTemporaryFile(dir=manufacturer, delete=False) as handle:
            staged = Path(handle.name)
        try:
            subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location", "--proto", "=https",
                            "--proto-redir", "=https", "--max-time", "60", "--max-filesize", str(doc["bytes"]),
                            "-o", str(staged), doc["uri"]], check=True)
            verify_bytes(staged, doc, key)
            staged.replace(target)
        finally:
            staged.unlink(missing_ok=True)


def pdf_page(path, page):
    return subprocess.check_output(
        ["pdftotext", "-layout", "-f", str(page), "-l", str(page), str(path), "-"], timeout=30
    ).decode("utf-8")


def compile_packs(ev1, manufacturer, inventory=INVENTORY, *, base=400001, read_page=pdf_page, prior_blobs=()):
    roots = {"ev1": ev1, "manufacturer": manufacturer}
    paths, page_text = {}, {}
    for key, doc in inventory["documents"].items():
        path = roots[doc["cache"]] / doc["file"]
        verify_bytes(path, doc, key)
        paths[key] = path

    def citation(key, page, locator, anchor, identity):
        cache_key = key, page
        if cache_key not in page_text:
            page_text[cache_key] = read_page(paths[key], page)
        if not re.search(anchor, page_text[cache_key]):
            raise ValueError(f"pinned source anchor missing: {key} p{page} {locator}")
        doc = inventory["documents"][key]
        html = paths[key].suffix == ".html"
        section = "Web specification" if html else f"PDF p{page}"
        return {"uri": doc["uri"], "revision": doc["revision"], "sha256": doc["sha256"],
                "locator": f"{section}, {locator}", "native_id": identity,
                "license": ("Manufacturer reference only. Original web content withheld." if html
                            else "Manufacturer reference only. Original PDF withheld."), "method": "manual"}

    tables = {"component": {"rules": [], "policies": []},
              "variant": {"variants": []}, "vocabulary": {"concepts": [], "terms": []}}
    variants = {(entry["manufacturer"], entry["part"], entry["variant"]): entry["pin"]
                for blob in prior_blobs for entry in json.loads(blob).get("variants", ())}
    for row in inventory["rules"]:
        number = row["number"]
        sources = [citation(row["source"], row["page"], row["locator"], row["anchor"], row["role"])]
        sources.extend(citation(item["source"], item["page"], item["locator"], item["anchor"], row["role"] + ":support")
                       for item in row["support"])
        identity = row["manufacturer"], row["part"], row["subject"]
        if identity not in variants:
            variant = f"EOM-V-{number}@1"
            variants[identity] = variant
            tables["variant"]["variants"].append(
                {"pin": variant, "manufacturer": row["manufacturer"], "part": row["part"],
                 "variant": row["subject"], "sources": sources})
        variant = variants[identity]
        dimension = {"V": "voltage", "A": "current", "K": "temperature", "s": "time", "W": "power",
                     "Hz": "frequency", "1": "dimensionless", "F": "capacitance", "Ohm": "resistance", "N": "force", "m": "length"}[row["unit"]]
        context = {"kind": "absolute", "rating": "model_derived", "time_basis": row.get("time_basis", "steady_state"),
                   "variant": variant, "conditions": row["conditions"]}
        demand, limit = f"EOM-Q-{2 * number}@1", f"EOM-Q-{2 * number + 1}@1"
        concepts, bindings = tables["vocabulary"]["concepts"], {}
        for key, pin in (("demand", demand), ("limit", limit)):
            role = row["role"] + "." + key
            label = row["title"] + " " + key
            concept_context = context if key == "demand" or row["bounds"] is None else context | {"rating": row["rating"]}
            concepts.append({"pin": pin, "dimension": dimension, "unit": row["unit"], "semantic_role": role,
                             "label": label, "aliases": [], "context": concept_context, "sources": sources})
            bindings[key] = {"concept": pin, "scope": "component", "subject_role": role, "variant": variant,
                             "conditions": row["conditions"], "origin": "reviewed_derived"}
        if row["bounds"] is None:
            comparison = {"binding": "limit"}
        else:
            del bindings["limit"]
            comparison = dict(zip(("lo", "hi"), row["bounds"], strict=True), concept=limit)
        tables["component"]["rules"].append({
            "pin": f"EOM-R-{number}@1", "title": row["title"], "rationale": row["locator"],
            "sources": sources, "selector": {"scope": "component", "variants": [variant]},
            "bindings": bindings, "review": {"state": "candidate", "reason": "Source-pinned projection; independent review pending"},
            "activation": "automatic", "severity": "blocking", "quantifier": "each_matching_subject_scenario",
            "missing": "unknown", "expression": {"op": row["op"], "demand": "demand", "limit": comparison,
                                                "equality": "inclusive", "overlap": "unknown"},
            "cases": {kind: [f"manufacturer:{number}:{kind}"] for kind in ("gold", "poison", "boundary", "missing")},
        })
    output = {}
    for offset, (library, records) in enumerate(tables.items()):
        events = []
        for entries in records.values():
            for record in entries:
                source = record["sources"][0] | {"native_id": record["sources"][0]["native_id"] + ":" + record["pin"]}
                record["sources"] = [source, *record["sources"][1:]]
                events.append({"source": source, "decision": "accepted", "target": record["pin"],
                               "reason": "Auditable candidate projection"})
        if library == "component" and "cell-old" in inventory["documents"]:
            old = citation("cell-old", 1, "Cell characteristics, Temperature / Charge", r"Charge\s+0°C to 45°C",
                           "P42A.1.7.charge_temperature")
            events.append({"source": old, "decision": "rejected", "reason": "Different applicable revision; V3 condition must be confirmed independently."})
        pack = {"schema_version": "ev2.catalog@1", "pack": f"EOM-P-{base + offset}@1",
                "library": library, "purpose": "catalog",
                "import": {"adapter": f"EOM-A-{base}@1", "revision": "1", "trace": events}, **records}
        output[library + ".json"] = (json.dumps(pack, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()
    import_packs([*prior_blobs, *output.values()])
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ev1", type=Path, required=True)
    parser.add_argument("--manufacturer", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true", help="fetch only the new pinned manufacturer originals")
    args = parser.parse_args()
    if args.fetch:
        fetch(args.manufacturer)
    result = compile_packs(args.ev1, args.manufacturer)
    args.out.mkdir(parents=True, exist_ok=True)
    for filename, blob in result.items():
        (args.out / filename).write_bytes(blob)


if __name__ == "__main__":
    main()
