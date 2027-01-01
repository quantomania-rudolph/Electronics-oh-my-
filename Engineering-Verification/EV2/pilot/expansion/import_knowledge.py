"""Replay selected EDG relationships and mechanical source-only references."""
import argparse
import ast
from hashlib import sha256
import json
from pathlib import Path
import re

from import_modules import INVENTORY, read_page
from import_sources import verify_bytes

EDG = "ba2695cd835ef0c1797ebc546ebd2e99faa338d8"
MODERN = "cbd41fdf0bf75dbd5e986d832ae14226964ff0ac"
CASE = Path(__file__).with_name("knowledge.json")
DATA = json.loads(CASE.read_bytes())


def read_exact(path, digest):
    with path.open("rb") as stream:
        blob = stream.read(1024 * 1024 + 1)
    if len(blob) > 1024 * 1024 or sha256(blob).hexdigest() != digest:
        raise ValueError(f"source pin mismatch: {path}")
    return blob.decode("utf-8")


def code_cite(owner, revision, path, blob_pin, locator, native_id, license):
    return {"uri": f"https://github.com/{owner}/blob/{revision}/{path}", "revision": revision,
            "sha256": blob_pin, "locator": locator, "native_id": native_id, "license": license,
            "method": "adapted"}


def emit(library, number, records, rejected=()):
    trace = [{"source": record["sources"][0], "decision": "accepted", "target": record["pin"],
              "reason": "Candidate scaffold or reference only"}
             for values in records.values() for record in values]
    trace.extend({"source": cite, "decision": "rejected", "reason": why} for cite, why in rejected)
    pack = {"schema_version": "ev2.catalog@1", "pack": f"EOM-P-{number}@1", "library": library,
            "purpose": "catalog", "import": {"adapter": "EOM-A-510001@1", "revision": "1", "trace": trace},
            **records}
    return (json.dumps(pack, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def generate(edg, modern, manufacturer):
    concepts, dependencies, terms = [], [], []
    read_exact(modern / "LICENSE", DATA["modern"]["license_sha256"])
    core = DATA["modern"]["path"]
    modern_hash = DATA["modern"]["sha256"]
    tree = ast.parse(read_exact(modern / Path(core).name, modern_hash))
    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    for i, ref in enumerate(DATA["modern"]["references"], 1):
        name = ref["function"]
        node = functions[name]
        cite = code_cite("NxRLab/ModernRobotics", MODERN, core, modern_hash,
                         f"Python function {name}, lines {node.lineno}–{node.end_lineno}", name, "MIT")
        _reference(terms, i, ref["title"], ref["gap"], cite)

    for index, scaffold in enumerate(DATA["dependencies"], 1):
        path, source_hash = scaffold["path"], scaffold["sha256"]
        lines = read_exact(edg / path, source_hash).splitlines()
        line = scaffold["line"]
        if scaffold["anchor"] not in lines[line - 1]:
            raise ValueError(f"source projection anchor mismatch: {path}:{line}")
        cite = code_cite("BerkeleyHCI/PolymorphicBlocks", EDG, path, source_hash,
                         f"line {line}, {scaffold['title']}", scaffold["operator"], "BSD-3-Clause")
        binding_groups = {"bindings": {}, "outputs": {}}
        for serial, (name, role, unit, kind, direction) in enumerate(scaffold["roles"], 1):
            pin = f"EOM-Q-{510000 + index * 10 + serial}@1"
            context = {"kind": kind, "rating": "model_derived", "time_basis": "steady_state",
                       "conditions": {"scope_basis": scaffold["basis"]}}
            concepts.append({"pin": pin, "dimension": {"V": "voltage", "A": "current"}[unit],
                             "unit": unit, "semantic_role": role, "label": role.replace("_", " "),
                             "aliases": [], "context": context,
                             "sources": [cite | {"native_id": scaffold["operator"] + ":" + name}]})
            binding_groups[direction][name] = {"scope": "relation", "concept": pin, "subject_role": role,
                                              "origin": "reviewed_derived", "conditions": context["conditions"]}
        dependencies.append({
            "pin": f"EOM-D-{510000 + index}@1", "title": scaffold["title"], "sources": [cite],
            "rationale": scaffold["basis"], "definition": f"module.{scaffold['operator']}@1",
            "operator": scaffold["operator"], "selector": {"scope": "relation"},
            "review": {"state": "candidate", "reason": "Requires exact graph incidence and independent lineage review."},
            **binding_groups,
        })

    rejected = []
    for i, row in enumerate(DATA["documents"], len(terms) + 1):
        doc = INVENTORY["documents"][row["source"]]
        path = manufacturer / doc["file"]
        verify_bytes(path, doc, row["source"])
        if not re.search(row["anchor"], read_page(path, row["page"])):
            raise ValueError(f"reference locator unavailable: {row['title']}")
        cite = {"uri": doc["uri"], "sha256": doc["sha256"], "revision": doc["revision"],
                "locator": row["locator"], "license": "Manufacturer reference only. Original withheld.",
                "native_id": "reference-" + str(i), "method": "manual"}
        _reference(terms, i, row["title"], row["gap"], cite)
        rejected.append((cite | {"native_id": cite["native_id"] + ":executable"}, row["gap"]))

    return {"dependency.json": emit("dependency", 510001, {"dependencies": dependencies}),
            "knowledge.json": emit("vocabulary", 510002, {"concepts": concepts, "terms": terms}, rejected)}


def _reference(terms, index, title, gap, cite):
    terms.append({"pin": f"EOM-T-{510000 + index}@1", "token": title, "language": "en",
                  "source_unit": "reference-only", "state": "out_of_scope", "candidates": [],
                  "reason": gap, "sources": [cite], "reviewer": "Builder scope disposition; no execution admission"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("edg", "modern", "manufacturer", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for name, blob in generate(args.edg, args.modern, args.manufacturer).items():
        (args.out / name).write_bytes(blob)


if __name__ == "__main__":
    main()
