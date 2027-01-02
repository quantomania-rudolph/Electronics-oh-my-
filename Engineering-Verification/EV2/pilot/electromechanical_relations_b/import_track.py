"""Compile a bounded electromechanical source inventory without executing upstream code."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
EV2 = HERE.parents[1]
REPO = EV2.parents[1]
sys.path.insert(0, str(EV2))
from catalog import import_packs

DATA = json.loads((HERE / "sources.json").read_bytes())
UNITS = {"1": "dimensionless", "A": "current", "V": "voltage", "W": "power", "K": "temperature"}


def pin(kind, number):
    return f"EOM-{kind}-{620000 + number:06d}@1"


def read_sources(private):
    paths = {}
    for key, original in DATA["sources"].items():
        base = REPO if original["base"] == "repo" else private
        path = base / original["path"]
        if not path.resolve().is_relative_to(base.resolve()) or not path.is_file():
            raise ValueError(f"Expected private or repository original: {key}")
        with path.open("rb") as source:
            blob = source.read(original["bytes"] + 1)
        if len(blob) != original["bytes"] or sha256(blob).hexdigest() != original["sha256"]:
            raise ValueError(f"Source bytes do not match: {key}")
        paths[key] = path
    return paths


def page(path, number):
    return subprocess.check_output(
        ["pdftotext", "-layout", "-f", str(number), "-l", str(number), str(path), "-"],
        text=True, timeout=15)


def cite(key, locator, native, *, method="adapted"):
    meta = DATA["sources"][key]
    return {name: meta[name] for name in ("uri", "revision", "sha256", "license")} | {
        "locator": locator, "native_id": native, "method": method,
    }


def record(pack, table, item, citation, reason):
    pack[table].append(item | {"sources": [citation]})
    pack["import"]["trace"].append(
        dict(source=citation, target=item["pin"], decision="accepted", reason=reason))


def pack(kind, number, **tables):
    return dict(schema_version="ev2.catalog@1", library=kind, pack=pin("P", number),
                purpose="catalog", **{"import": {"adapter": pin("A", 1), "revision": "1", "trace": []}},
                **tables)


def projection(path, spec):
    """Extract the type, value and qualifier jointly from the exact page row."""
    body = page(path, spec["projection_page"])
    row = re.findall(r"Interrupting Rating:\s+(\d+)\s+A\s+@\s+(\d+)\s+V\s+DC", body)
    variant = page(path, spec["variant_page"])
    if (row != [(spec["expected_current"], spec["voltage"])]
            or not re.search(r"0297010\._\s+10\b", variant)
            or "Revised: 09/27/2024" not in body):
        raise ValueError("Fuse numeric projection, exact row or revision mismatch")
    return row[0]


def compile_packs(private):
    paths = read_sources(private)
    dependencies = pack("dependency", 1, dependencies=[])
    vocabulary = pack("vocabulary", 2, concepts=[], terms=[])
    component = pack("component", 3, rules=[], policies=[])
    variants = pack("variant", 4, variants=[])
    taxonomy = {}
    ev1 = paths["ev1"].read_text()
    for number, title, operation, category, basis, inputs, outputs in DATA["dependencies"]:
        anchor = f'    "{operation}":'
        if anchor not in ev1:
            raise ValueError(f"Missing EV1 operation anchor: {operation}")
        conditions = {"operating_basis": basis}
        groups = {"bindings": {}, "outputs": {}}
        for offset, (name, role, unit, kind) in enumerate(inputs + outputs, 1):
            concept = pin("Q", number * 10 + offset)
            context = dict(kind=kind, rating="model_derived", time_basis="steady_state",
                           conditions=conditions)
            entry = dict(pin=concept, label=role.replace("_", " "), semantic_role=role,
                         dimension=UNITS[unit], unit=unit, context=context, aliases=[])
            record(vocabulary, "concepts", entry,
                   cite("ev1", f"_PRESET_DOMAINS / {operation}", f"{operation}.{name}"),
                   "Typed role on an explicitly declared engineering boundary")
            group = "bindings" if offset <= len(inputs) else "outputs"
            groups[group][name] = dict(scope="relation", concept=concept, subject_role=role,
                                       origin="reviewed_derived", conditions=conditions)
        identifier = pin("D", number)
        record(dependencies, "dependencies",
               dict(pin=identifier, title=title, rationale=basis, operator=operation,
                    definition=f"track-b.{operation}@1", selector={"scope": "relation"},
                    review={"state": "candidate", "reason": "Independent review pending"},
                    **groups),
               cite("ev1", f"_PRESET_DOMAINS and standard_adapter / {operation}", operation),
               "Source-pinned existing EV1 operator; authored applicability")
        taxonomy[identifier] = [category]

    for i, (key, locator, title, gap) in enumerate(DATA["references"], 1):
        physical_page = DATA["reference_pages"].get(key, {}).get(locator)
        text = page(paths[key], physical_page) if physical_page else paths[key].read_text()
        if locator not in text:
            raise ValueError(f"Reference anchor missing: {key} / {locator}")
        reference_locator = f"PDF p{physical_page}, {locator}" if physical_page else locator
        identifier = pin("T", i)
        record(vocabulary, "terms",
               dict(pin=identifier, token=title, language="en", source_unit="reference-only",
                    state="out_of_scope", candidates=[], reason=gap,
                    reviewer="Builder scope disposition; independent approval pending"),
               cite(key, reference_locator, str(i), method="manual"),
               "Reference inventory entry with no executable projection")
        taxonomy[identifier] = ["protection.fuse" if key in ("mini", "fuseology") else "electromechanical"]

    spec = DATA["fuse"]
    bound, _ = projection(paths["mini"], spec)
    sku_page = paths["mini-sku"].read_text()
    if spec["source_sku"] not in sku_page or "Fuse - Mini 32VDC 10A" not in sku_page:
        raise ValueError("Exact ordering SKU anchor mismatch")
    sku_source = cite("mini-sku", "Product title and exact SKU description", spec["source_sku"])
    variant = pin("V", 1)
    sources = ("PDF p1 Specifications, Interrupting Rating; p2 Part Number 0297010._",
               "297-0297010-interrupting")
    record(variants, "variants",
           dict(pin=variant, manufacturer="Littelfuse", part=spec["part"], variant=spec["variant"]),
           cite("mini", sources[0], sources[1] + ".variant"), "Exact selected series row")
    for number, label, role, rating in (
        (1, "Prospective DC fault-current magnitude", "prospective_dc_fault_current", "model_derived"),
        (2, "Applicable DC fuse interrupting capability", "dc_interrupting_capability", "guaranteed"),
    ):
        record(vocabulary, "concepts",
               dict(pin=pin("Q", number), label=label, semantic_role=role, dimension="current", unit="A",
                    aliases=[], context=dict(kind="absolute", rating=rating, time_basis="transient",
                                             conditions=spec["conditions"], variant=variant)),
               cite("mini", sources[0], sources[1] + "." + role),
               "Keep engineering fault demand distinct from the product interrupting rating")
    rule = pin("R", 1)
    record(component, "rules",
           dict(pin=rule, title="MINI 297 DC interrupting capability", selector={"scope": "component", "variants": [variant]},
                rationale="Compare prospective fault magnitude with the authorized interrupting ceiling under the supplier test basis.",
                review={"state": "candidate", "reason": "Independent source and installed fault-case review pending"},
                activation="automatic", severity="blocking", quantifier="each_matching_subject_scenario",
                missing="unknown", bindings={"demand": dict(scope="component", subject_role="prospective_dc_fault_current",
                    concept=pin("Q", 1), variant=variant, conditions=spec["conditions"], origin="reviewed_derived")},
                expression={"op": "within", "demand": "demand", "equality": "inclusive", "overlap": "unknown",
                            "limit": {"concept": pin("Q", 2), "lo": "0", "hi": bound}},
                cases={label: [f"track-b:interrupt:{label}"] for label in ("gold", "poison", "boundary", "missing")}),
           cite("mini", sources[0], sources[1]), "Current and voltage extracted together from the pinned rating row")
    variants["variants"][0]["sources"].append(sku_source)
    component["rules"][0]["sources"].append(sku_source)
    taxonomy[rule] = ["protection.fuse"]
    taxonomy[variant] = ["protection.fuse"]
    result = {item["library"] + ".json": (json.dumps(item, indent=2, sort_keys=True) + "\n").encode()
              for item in (dependencies, vocabulary, component, variants)}
    import_packs(result.values())
    return result, {
        "classification": {key: value for key, value in taxonomy.items() if key.startswith("EOM-R-")},
        "artifact_classification": {key: value for key, value in taxonomy.items() if not key.startswith("EOM-R-")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    packs, taxonomy = compile_packs(args.private)
    args.output.mkdir(parents=True, exist_ok=True)
    for name, blob in packs.items():
        (args.output / name).write_bytes(blob)
    (args.output / "taxonomy-proposal.json").write_text(
        json.dumps(taxonomy, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
