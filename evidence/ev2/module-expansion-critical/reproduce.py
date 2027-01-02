"""Reviewer probes against the pinned expansion; private PDF required for guided replay."""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
EXPANSION = ROOT / "Engineering-Verification/EV2/pilot/expansion"
sys.path[:0] = [str(EXPANSION), str(EXPANSION.parents[1])]
from test_expansion import (INVENTORY, Catalog, Library, all_blobs, build, compare_bound_intervals,
                            lineage_pin, mechanical_design, overlay_receipt, plan, record_receipt,
                            run, run_ev1)
from import_sources import compile_packs, verify_bytes


def exact(n):
    return f"EOM-R-{n}@1"


def scalar(catalog):
    cases = (
        (500066, "1700", "PASS"), (500066, "1701", "FAIL"), (500066, "-1", "FAIL"),
        (500066, "5000", "FAIL"), (500067, "5000", "PASS"), (500068, "0.125", "PASS"),
        (500073, "485", "PASS"), (500073, "490", "FAIL"), (500074, "0.300", "FAIL"),
        (500075, "61/244", "PASS"), (500076, "61", "FAIL"), (500075, "60/200", "FAIL"),
        (500076, "60", "PASS"), (500075, "-0.01", "FAIL"), (500076, "-1", "FAIL"),
        (500040, "1.25", "PASS"), (500040, "1.3", "FAIL"), (500040, "-0.1", "FAIL"),
        (500045, "30.4", "PASS"), (500045, "30.5", "FAIL"), (500015, "0", "FAIL"),
    )
    for number, value, expected in cases:
        item = catalog.records["rules"][exact(number)]
        limit = item["expression"]["limit"]
        bound = (limit["lo"], limit["hi"])
        assert compare_bound_intervals(item, (value, value), bound)[0] == expected, (number, value)
        assert compare_bound_intervals(item, None, bound)[0] == "UNKNOWN"
    print(f"{len(cases)} independent finite vectors and {len(cases)} missing-input checks")


def reviewed(blobs, pin):
    result = []
    for blob in blobs:
        pack = json.loads(blob)
        for rule in pack.get("rules", []):
            if rule["pin"] == pin:
                rule["review"] = {"state": "reviewed", "reviewer": "review-fixture",
                                  "reason": "Synthetic test receipts only"}
                rule["review"]["receipt_sha256"] = record_receipt(rule)
        result.append(json.dumps(pack).encode())
    return Catalog(result)


def guided(blobs, hd):
    pins = (500066, 500067)
    for number in pins:
        pin = exact(number)
        catalog = reviewed(blobs, pin)
        record = catalog.records["rules"][pin]
        slot = record["bindings"]["demand"]
        concept = catalog.records["concepts"][slot["concept"]]
        cases = [
            ("1700", "valid", "PASS"), ("1701", "valid", "FAIL"), ("-1", "valid", "FAIL"),
            ("1700", "wrong-role", "UNKNOWN"), ("1700", "stale-lineage", "UNKNOWN"),
            ("1700", "altered-source", "UNKNOWN"), ("1700", "wrong-variant", "UNKNOWN"),
        ] if number == 500066 else [
            ("5000", "valid", "PASS"), ("5000", "absent-context", "UNKNOWN"),
            ("5000", "extended", "N/A"),
        ]
        for force, poison, expected in cases:
            original = {"hd.pdf": hd}
            design = mechanical_design(force, INVENTORY["documents"]["hd"])
            base = run_ev1(design, artifacts=original)
            overlay = {
                "classifications": [{"scope": "component", "subject": "load", "conditions": slot["conditions"]}],
                "bindings": [{"value": "load", "concept": concept["pin"], "role": slot["subject_role"],
                              "scope": "component", "subject": "load", "context": concept["context"],
                              "origin": "reviewed_derived", "lineage_sha256": lineage_pin(base["trace"], "load")}],
            }
            overlay = deepcopy(overlay)
            if poison == "wrong-role":
                overlay["bindings"][0]["role"] = "retracted_static_axial_force.demand"
            if poison == "stale-lineage":
                overlay["bindings"][0]["lineage_sha256"] = "0" * 64
            if poison == "wrong-variant":
                overlay["bindings"][0]["context"]["variant"] = "WRONG@1"
            if poison == "absent-context":
                overlay["classifications"][0].pop("conditions")
            if poison == "extended":
                overlay["classifications"][0]["conditions"]["applicability"] = "Extended position"
            actual = {"hd.pdf": hd + b"changed"} if poison == "altered-source" else original
            request = {
                "version": "ev2.guided@1", "open_requirements": [],
                "applications": [{"pin": pin, "scope": "component", "subject": "load",
                                  "scenario": "normal", "bindings": {"demand": "load"}}],
            }
            review = plan(catalog, design, request, artifacts=actual, overlay=overlay)
            receipts = {review["approval_subject"], record_receipt(record),
                        overlay_receipt(catalog, base["lock_sha256"], overlay)}
            result = run(catalog, design, artifacts=actual, overlay=overlay,
                         application=request, trusted_receipts=receipts)
            row = result["evaluations"][0]
            print(number, force, poison, row["outcome"], row["reason"])
            assert row["outcome"] == expected and result["status"] == "blocked"


def discovery(catalog):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "catalog.db"
        build(path, catalog)
        with closing(Library(path)) as library:
            refs = library.find(category="mechanical.dynamics", view="reference")["items"]
            assert any("Endpoint wrench" in card["title"] for card in refs)
            assert not library.find(category="mechanical.dynamics", view="invariant")["items"]
            force = library.find(category="mechanical.linear", view="invariant", text="dynamic axial force")["items"]
            assert {exact(500066), exact(500073)} <= {card["pin"] for card in force}
            for query, family, returned, displaced in (
                ("Pololu-4039 motor supply", "motor", exact(400001), exact(500048)),
                ("DDR-30G-5 configured output voltage", "conversion.regulator", exact(200014), exact(500003)),
            ):
                ranked, = library.discover(query, families=[family], named=True, per_family=1)["cards"]
                assert ranked["pin"] == returned
                assert library.detail(displaced)["record"]["pin"] == displaced
                print("Named shortlist hid exact model:", query, "returned", returned)
    assert len(catalog.records["rules"]) == len(catalog.duplicate_groups) == 118
    assert len(catalog.records["dependencies"]) == 4
    print("118 structural rule groups, 4 dependency scaffolds, reference view isolated")


def projection_probe(cache, catalog):
    # Read the exact source file in a narrowly scoped reproduction of one row.
    original = next(rule for rule in INVENTORY["rules"] if rule["number"] == 500066)
    document = INVENTORY["documents"]["hd"]
    subset = {"documents": {"hd": document}, "rules": [original]}
    baked = compile_packs(cache, cache, subset)
    local_rule = json.loads(baked["component.json"])["rules"][0]
    shipped = catalog.records["rules"][exact(500066)]
    # New concept and variant pins can differ when compiling a subset.
    for field in ("lo", "hi"):
        assert local_rule["expression"]["limit"][field] == shipped["expression"]["limit"][field]
    assert local_rule["sources"] == shipped["sources"]
    mutated = deepcopy(subset)
    mutated["rules"][0]["bounds"][1] = "17000"
    result = compile_packs(cache, cache, mutated)
    wrong = json.loads(result["component.json"])["rules"][0]
    assert wrong["sources"] == shipped["sources"]
    assert compare_bound_intervals(wrong, ("1800", "1800"), ("0", "17000"))[0] == "PASS"
    assert compare_bound_intervals(shipped, ("1800", "1800"), ("0", "1700"))[0] == "FAIL"
    print("Manual-bound mutation compiled with original pin and anchor; admission remains candidate")


if __name__ == "__main__":
    cache = Path(sys.argv[1])
    blobs = all_blobs()
    catalog = Catalog(blobs)
    assert catalog.summary["semantic_sha256"] == Catalog(reversed(blobs)).summary["semantic_sha256"]
    for key, doc in INVENTORY["documents"].items():
        if doc["cache"] == "ev1":
            continue
        path = cache / doc["file"]
        if path.is_file():
            matched = sha256(path.read_bytes()).hexdigest() == doc["sha256"]
            print(key, "pin match" if matched else "pin rejected")
            if matched:
                verify_bytes(path, doc, key)
            else:
                try:
                    verify_bytes(path, doc, key)
                except ValueError:
                    pass
                else:
                    raise AssertionError(f"accepted changed source {key}")
    scalar(catalog)
    discovery(catalog)
    pdf = cache / "ElectrakHD.pdf"
    verify_bytes(pdf, INVENTORY["documents"]["hd"], "hd")
    projection_probe(cache, catalog)
    guided(blobs, pdf.read_bytes())
