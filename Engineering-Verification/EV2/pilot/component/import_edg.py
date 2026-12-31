"""Compile pinned EDG requirements as inert catalog candidates."""
import argparse
import ast
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "source-manifest.json").read_bytes())
BYTE_LIMIT = 256 * 1024
AST_NODE_LIMIT = 24000


def pin(kind, number):
    return f"EOM-{kind}-{300000 + number:06d}@1"


def verified_bytes(root, entry):
    path = root / entry["path"]
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Source escapes input directory: {entry['path']}")
    with path.open("rb") as handle:
        data = handle.read(BYTE_LIMIT + 1)
    if len(data) > BYTE_LIMIT or sha256(data).hexdigest() != entry["sha256"]:
        raise ValueError(f"Source byte limit or pin mismatch: {entry['path']}")
    return data


class Requirements(ast.NodeVisitor):
    def __init__(self):
        self.owner = []
        self.calls = {}

    def _scoped(self, node):
        self.owner.append(node.name)
        self.generic_visit(node)
        self.owner.pop()

    visit_ClassDef = _scoped
    visit_FunctionDef = _scoped
    visit_AsyncFunctionDef = _scoped

    def visit_Call(self, node):
        if isinstance(node.func, ast.Attribute) and node.func.attr == "require":
            if isinstance(node.func.value, ast.Name) and node.func.value.id == "self":
                key = (".".join(self.owner), node.lineno)
                if key in self.calls:
                    raise ValueError(f"Unresolved source locator: {key}")
                self.calls[key] = node
        self.generic_visit(node)


def range_operands(requirement):
    expression = requirement.args[0]
    if (not isinstance(expression, ast.Call) or len(expression.args) != 1
            or expression.keywords or not isinstance(expression.func, ast.Attribute)):
        raise ValueError("Expected exactly one operand in a range containment call")
    operands = expression.func.value, expression.args[0]
    operation = expression.func.attr
    if operation == "contains":
        operands = operands[::-1]
    elif operation != "within":
        raise ValueError(f"Unsupported source comparator {operation}")
    # Admit attribute paths or named parameters only. Never accept a default,
    # literal, arithmetic expression, or embedded source call as a binding.
    for operand in operands:
        cursor = operand
        while isinstance(cursor, ast.Attribute):
            cursor = cursor.value
        if not isinstance(cursor, ast.Name):
            raise ValueError("Unexpected executable or literal operand")
    return [ast.unparse(operand) for operand in operands]


def source(entry, row, suffix=""):
    path = entry["path"]
    line = row["line"]
    revision = MANIFEST["revision"]
    return {
        "uri": f"{MANIFEST['upstream']}/blob/{revision}/{path}",
        "revision": revision, "sha256": entry["sha256"],
        "locator": f"{path}:L{line}",
        "native_id": f"{row['owner']}:{line}{suffix}",
        "license": MANIFEST["license"], "method": "adapted",
    }


def pack(library, number, **tables):
    return {
        "schema_version": "ev2.catalog@1", "pack": pin("P", number),
        "library": library, "purpose": "catalog",
        "import": {"adapter": pin("ADAPTER", 1), "revision": "1", "trace": []},
        **tables,
    }


def record(document, table, payload, reason):
    document[table].append(payload)
    document["import"]["trace"].append({
        "source": payload["sources"][0], "target": payload["pin"],
        "decision": "accepted", "reason": reason,
    })


def compile_packs(root):
    component = pack("component", 1, rules=[], policies=[])
    vocabulary = pack("vocabulary", 2, concepts=[], terms=[])
    candidates = []
    for entry in MANIFEST["files"]:
        data = verified_bytes(root, entry)
        if "requirements" not in entry:
            continue
        tree = ast.parse(data, filename=entry["path"])
        if sum(1 for _ in ast.walk(tree)) > AST_NODE_LIMIT:
            raise ValueError(f"Source AST exceeds limit: {entry['path']}")
        inventory = Requirements()
        inventory.visit(tree)
        disposition = {(row["owner"], row["line"]): row for row in entry["requirements"]}
        if inventory.calls.keys() != disposition.keys():
            raise ValueError(f"Candidate inventory drift: {entry['path']}")
        for key, row in disposition.items():
            if "reject" in row:
                component["import"]["trace"].append({
                    "source": source(entry, row), "decision": "rejected",
                    "reason": row["reject"],
                })
                continue
            candidates.append((row["id"], entry, row, range_operands(inventory.calls[key])))

    concepts = {}
    for number, entry, row, operands in sorted(candidates):
        bindings = {}
        for offset, (side, token) in enumerate(zip(("demand", "limit"), operands)):
            operand_id = 2 * number - 1 + offset
            role = row[f"{side}_role"]
            citation = source(entry, row, f":{side}")
            if role not in concepts:
                concepts[role] = pin("Q", operand_id)
                record(vocabulary, "concepts", {
                    "pin": concepts[role], "sources": [citation],
                    "label": role.replace("_", " "),
                    "dimension": row["dimension"], "unit": row["unit"],
                    "semantic_role": role, "aliases": [],
                    "context": {
                        "kind": row["kind"], "rating": "model_derived",
                        "time_basis": "not_applicable",
                    },
                }, "Scoped operand in audited EDG model predicate")
            else:
                next(concept for concept in vocabulary["concepts"]
                     if concept["pin"] == concepts[role])["sources"].append(citation)
            record(vocabulary, "terms", {
                "pin": pin("T", operand_id), "sources": [
                    source(entry, row, f":term:{side}")
                ],
                "token": token, "language": "en", "source_unit": row["unit"],
                "state": "unknown", "candidates": [],
                "reason": "Scoped upstream identifier retained pending independent vocabulary review.",
            }, "Preserved exact source operand identifier")
            bindings[side] = {
                "concept": concepts[role], "scope": row["scope"],
                "subject_role": row["class"], "origin": "reviewed_derived",
            }
        record(component, "rules", {
            "pin": pin("R", number), "sources": [source(entry, row)],
            "title": row["demand_role"].replace("_", " ") + " containment",
            "rationale": row["rationale"],
            "selector": {"scope": row["scope"], "classes": [row["class"]]},
            "bindings": bindings,
            "review": {"state": "candidate", "reason": "Awaiting independent source and binding review."},
            "activation": "automatic", "severity": "blocking",
            "quantifier": "each_matching_subject_scenario", "missing": "unknown",
            "expression": {
                "op": "within", "demand": "demand", "limit": {"binding": "limit"},
                "equality": "inclusive", "overlap": "conservative_fail",
            },
            "cases": {label: [f"component:{number}:{label}"]
                      for label in ("gold", "poison", "boundary", "missing")},
        }, "Source-native range containment adapted to declared, reviewed EV1 operands")
    return {"component.json": component, "vocabulary.json": vocabulary}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_checkout", type=Path)
    parser.add_argument("output_directory", type=Path)
    args = parser.parse_args()
    documents = compile_packs(args.source_checkout)
    args.output_directory.mkdir(parents=True, exist_ok=True)
    for filename, document in documents.items():
        output = json.dumps(document, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
        (args.output_directory / filename).write_bytes(output.encode("utf-8"))


if __name__ == "__main__":
    main()
