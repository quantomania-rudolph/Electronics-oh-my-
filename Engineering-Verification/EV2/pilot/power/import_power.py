"""Offline importer for the pinned EDG and fitcalc power pilot."""
import argparse
import ast
import hashlib
import json
from fractions import Fraction
from pathlib import Path
import re
import stat

from selection import CONCEPTS, DEFERRED, EDG_FILES, FIT_DEFERRED, MERGE_METHODS, METHODS, RULES

ROOT = Path(__file__).resolve().parent
MANIFEST = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
UNITS = {"A": "current", "V": "voltage", "W": "power"}
CASES = ("gold", "poison", "boundary", "missing")


def read_pinned(root, upstream):
    result = {}
    for path, pin in MANIFEST[upstream]["files"].items():
        file = root / path
        if not file.resolve().is_relative_to(root.resolve()) or not stat.S_ISREG(file.stat().st_mode):
            raise ValueError(f"{upstream}/{path}: source is not a local regular file")
        with file.open("rb") as handle:
            data = handle.read(pin["size"] + 1)
        if len(data) != pin["size"] or hashlib.sha256(data).hexdigest() != pin["sha256"]:
            raise ValueError(f"{upstream}/{path}: pinned byte size or SHA-256 mismatch")
        result[path] = data.decode("utf-8")
    return result


def citation(upstream, path, line, native, method="adapted"):
    meta = MANIFEST[upstream]
    return {
        "uri": f"{meta['repository']}/blob/{meta['revision']}/{path}#L{line}",
        "revision": meta["revision"],
        "sha256": meta["files"][path]["sha256"],
        "locator": f"line {line}",
        "native_id": native,
        "license": meta["license"],
        "method": method,
    }


def selected_checks(source, methods):
    tree = ast.parse(source)
    for cls, method in methods:
        owner = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == cls)
        fn = next(node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == method)
        checks = (
            node for node in ast.walk(fn) if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute) and node.func.attr == "require"
            and isinstance(node.func.value, ast.Name) and node.func.value.id == "self"
        )
        for node in sorted(checks, key=lambda item: item.lineno):
            yield cls, method, node.lineno, node.args[0]


def operands(expr):
    reverse = False
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute) and expr.func.attr == "implies":
        if ast.unparse(expr.func.value) != "has_reverse_voltage":
            raise ValueError("Unrecognized EDG implication guard")
        reverse = True
        expr = expr.args[0]
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute):
        first, second = expr.args[0], expr.func.value
        if expr.func.attr == "contains":
            return "within", "inclusive", reverse, first, second
        if expr.func.attr == "within":
            return "within", "inclusive", reverse, second, first
    if isinstance(expr, ast.Compare) and len(expr.ops) == 1:
        if isinstance(expr.ops[0], ast.LtE):
            return "at_most", "inclusive", reverse, expr.left, expr.comparators[0]
        if isinstance(expr.ops[0], ast.Gt):
            return "at_least", "strict", reverse, expr.left, expr.comparators[0]
    raise ValueError("Selected upstream predicate has no supported import")


def pin(kind, number):
    return f"EOM-{kind}-{200000 + number:06}@1"


def make_pack(library, number, **records):
    return {"schema_version": "ev2.catalog@1", "pack": pin("P", number),
            "library": library, "purpose": "catalog",
            "import": {"adapter": pin("ADAPTER", 1), "revision": "1", "trace": []}, **records}


def record(pack, table, item, reason):
    pack[table].append(item)
    pack["import"]["trace"].append({
        "source": item["sources"][0], "target": item["pin"],
        "decision": "accepted", "reason": reason,
    })


def defer(pack, source, reason):
    # Version 1 quarantined trace requires a local quarantined executable
    # record. These forms cannot be represented faithfully; emit no such stub.
    pack["import"]["trace"].append({
        "source": source, "decision": "rejected",
        "reason": f"Quarantine from executable pilot: {reason}",
    })


def add_rule(component, vocabulary, *, spec, source, tokens, cls, scope, op, equality, conditions):
    number, demand, limit, title, rationale = spec
    rule_pin = pin("R", number)
    bindings = {}
    for ordinal, (name, concept_number, token) in enumerate(zip(("demand", "limit"), (demand, limit), tokens)):
        role, unit, rating, origin = CONCEPTS[concept_number]
        concept_pin = pin("Q", concept_number)
        context = {"kind": "absolute", "rating": rating, "time_basis": "steady_state"}
        if not any(concept["pin"] == concept_pin for concept in vocabulary["concepts"]):
            concept_source = {**source, "native_id": f"{source['native_id']}.concept.{name}"}
            record(vocabulary, "concepts", {
                "pin": concept_pin, "sources": [concept_source], "label": role.replace("_", " "),
                "dimension": UNITS[unit], "unit": unit, "semantic_role": role,
                "context": context, "aliases": [],
            }, "Proposed typed operand for this selected source semantics.")
        term_source = {**source, "native_id": f"{source['native_id']}.operand.{name}"}
        record(vocabulary, "terms", {
            "pin": pin("T", 2 * number - 1 + ordinal), "sources": [term_source], "token": token,
            "source_unit": unit, "language": "en", "state": "unknown", "candidates": [],
            "reason": f"Contextual source expression for proposed {concept_pin}; no standalone exact alias has been reviewed.",
        }, "Retains the observed operand without enabling alias binding.")
        bindings[name] = {"concept": concept_pin, "scope": scope, "subject_role": role,
                          "origin": origin, "conditions": conditions}
    record(component, "rules", {
        "pin": rule_pin, "sources": [source], "title": title, "rationale": rationale,
        "selector": {"scope": scope, "classes": [cls]}, "bindings": bindings,
        "review": {"state": "candidate", "reason": "Awaiting independent adapter and applicability review and EV2 integration."},
        "activation": "automatic", "severity": "blocking", "quantifier": "each_matching_subject_scenario",
        "missing": "unknown", "expression": {"op": op, "demand": "demand", "limit": {"binding": "limit"},
                                              "equality": equality, "overlap": "conservative_fail"},
        "cases": {kind: [f"power:{number:06}:{kind}"] for kind in CASES},
    }, "Imported source comparison over compatible, explicitly qualified operands.")


def import_edg(blobs, component, vocabulary):
    observed = set()
    for group, path in EDG_FILES.items():
        methods = MERGE_METHODS if group == "merge" else (METHODS[group],)
        for cls, method, line, expr in selected_checks(blobs[path], methods):
            key = cls, line
            native = f"{cls}.{method}.require.L{line}"
            source = citation("edg", path, line, native)
            observed.add(key)
            if key in DEFERRED:
                defer(component, source, DEFERRED[key])
                continue
            op, equality, reverse, demand, limit = operands(expr)
            conditions = {"power_basis": "qualified_steady_state_dc"}
            if reverse:
                conditions["reverse_link"] = "one_declared_reverse_source_and_qualified_absorber"
            if group == "merge":
                conditions["projection_basis"] = "reviewed_point_endpoints_of_matching_scenario"
            if group == "battery":
                conditions["battery_basis"] = "matching_pack_state_temperature_and_reference"
            if group == "fuse":
                conditions["fuse_basis"] = "matching_variant_temperature_and_duration"
            add_rule(component, vocabulary, spec=RULES[key], source=source,
                     tokens=(ast.unparse(demand), ast.unparse(limit)), cls=cls,
                     scope="net" if group == "ports" else "component",
                     op=op, equality=equality, conditions=conditions)
    if observed != RULES.keys() | DEFERRED.keys():
        raise ValueError("Selected EDG candidate inventory changed")


def import_fitcalc(blobs, component, vocabulary):
    path = "derating/derating.go"
    text = blobs[path]
    table_start = text.index("var checks =")
    table_end = text.index("\n}", table_start)
    table = text[table_start:table_end]
    rows = list(re.finditer(r'^[ \t]*\{"([^"]+)", "([a-z]+)", "([a-z]+)"\},$', table, re.MULTILINE))
    if len(rows) != 7 or {row[1] for row in rows} != FIT_DEFERRED.keys() | {"P/Pmax"}:
        raise ValueError("Selected fitcalc ratio inventory changed")
    if (Fraction(re.search(r"\bMaxRatio\s*=\s*([\d.]+)", text)[1]) != 1
            or "case x.Value > MaxRatio:" not in text
            or "Value: q.Value / rating" not in text or "q.Value = math.Abs(q.Value)" not in text):
        raise ValueError("Unsupported fitcalc hard overstress predicate")
    for row in rows:
        name, stress, rating = row.groups()
        line = text.count("\n", 0, table_start + row.start()) + 1
        source = citation("fit", path, line, f"Rules.CheckAt.{name}")
        if name in FIT_DEFERRED:
            defer(component, source, FIT_DEFERRED[name])
            continue
        spec = (15, 25, 26, "DC dissipated power magnitude fits rating at local conditions",
                "For positive applicable ratings, |P|/Pmax > 1 is exactly |P| > Pmax. Require the manufacturer-qualified rating at the actual local thermal and mounting conditions. Applies only when both quantities are available for the same operating point.")
        add_rule(component, vocabulary, spec=spec, source=source, tokens=(stress, rating),
                 cls="fitcalc_dc_power_stress_subject", scope="component", op="at_most",
                 equality="inclusive", conditions={"power_basis": "qualified_steady_state_dc",
                 "stress_basis": "nonnegative_dc_dissipation_magnitude",
                 "rating_basis": "positive_and_applicable_at_local_thermal_and_mounting_conditions"})
        predicate_line = text.count("\n", 0, text.index("q.Value = math.Abs(q.Value)")) + 1
        predicate = citation("fit", path, predicate_line, "Rules.CheckAt.hard-overstress-predicate")
        predicate["locator"] = f"lines {predicate_line}–{predicate_line + 5}"
        component["rules"][-1]["sources"].append(predicate)
    for name, fragment, reason in (
        ("default-warning", "WarnRatio =", "80% is a configurable tool warning default; no selected engineering policy establishes it."),
        ("linear-power-derating", "rating *= f", "The generic linear curve and fallback rated temperatures do not establish vendor-specific derating."),
        ("thermal-cutoff", "case hot && amb >= tmax:", "A class-level ambient/junction treatment cannot replace an exact part temperature rating and kind."),
        ("thermal-rise-cutoff", "case hot && hasT && amb+t.Value >= tmax:", "The local rise needs qualified meaning and lineage; no such profile is imported."),
        ("capacitor-polarity", 'if c.Class == "C" &&', "Polarity-specific candidate is referred to the component worker; tag membership and reverse tolerance need review."),
    ):
        line = next(n for n, row in enumerate(text.splitlines(), 1) if fragment in row)
        defer(component, citation("fit", path, line, f"Rules.CheckAt.{name}"), reason)


def build(edg_dir, fit_dir):
    component = make_pack("component", 1, rules=[], policies=[])
    vocabulary = make_pack("vocabulary", 2, concepts=[], terms=[])
    import_edg(read_pinned(edg_dir, "edg"), component, vocabulary)
    import_fitcalc(read_pinned(fit_dir, "fit"), component, vocabulary)
    return {"component.json": component, "vocabulary.json": vocabulary}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edg", required=True, type=Path)
    parser.add_argument("--fitcalc", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    packs = build(args.edg, args.fitcalc)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, pack in packs.items():
        data = json.dumps(pack, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        (args.out / name).write_text(data, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
