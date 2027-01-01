"""Bounded reviewer probes pinned to the reviewed builder/verifier heads."""
from contextlib import closing
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
VERIFY = HERE.parent / "agent-guided-verify"
sys.path.insert(0, str(VERIFY))
from apply import CASES, EV2, native_fixture
from guided import export, plan
from index import Catalog
from library import Library, build
from runtime import run
from test_b6 import identity_bundle


def export_probe():
    catalog, design, artifacts, overlay, request, trust = native_fixture(
        "actuator", CASES["actuator"], "gold")
    original = plan(catalog, design, request, artifacts=artifacts, overlay=overlay)
    trust |= {original["approval_subject"], original["overlay_review_subject"]}
    changed = artifacts | {"brushed.pdf": artifacts["brushed.pdf"] + b"modified fixture bytes"}
    invalid = plan(catalog, design, request, artifacts=changed, overlay=overlay)
    baseline = run(catalog, design, artifacts=artifacts, overlay=overlay,
                   application=request, trusted_receipts=trust)
    report = run(catalog, design, artifacts=changed, overlay=overlay,
                 application=request, trusted_receipts=trust)
    result = export(catalog, design, request, artifacts=changed, overlay=overlay,
                    trusted_receipts=trust)
    assert [original["status"], invalid["status"]] == ["valid", "blocked"]
    assert all(original[key] == invalid[key] for key in ("approval_subject", "ev1_lock_sha256"))
    assert result["design"] == design
    assert (baseline["evaluations"][0]["outcome"], report["evaluations"][0]["outcome"]) == (
        "PASS", "UNKNOWN")
    print("Reproduced reviewed export succeeding with corrupted source; guided run abstained")


def coverage_probe(catalog):
    design = identity_bundle()
    subject = next(iter(design["registry"]["components"]))
    request = {"version": "ev2.guided@1", "open_requirements": [], "applications": [
        {"pin": "EOM-R-200009@1", "scope": "component", "subject": subject,
         "scenario": design["scenario"], "bindings": {"demand": None, "limit": None}}]}
    overlay = {"classifications": [
        {"scope": "component", "subject": subject, "classes": ["unrelated_fixture_class"]}]}
    prepared = plan(catalog, design, request, overlay=overlay)
    report = run(catalog, design, application=request, overlay=overlay, trusted_receipts={
        prepared["approval_subject"], prepared["overlay_review_subject"]})
    assert report["coverage"]["outcomes"] == {"N/A": 1}
    assert not report["missing_information"] and len(catalog.records["rules"]) == 26
    assert report["upstream"]["status"] == report["status"] == "blocked"
    print("Confirmed only the selected N/A appears; no unassessed inventory is emitted")


def discovery_probe(catalog):
    frozen = json.loads((VERIFY / "families.json").read_bytes())
    with TemporaryDirectory() as directory:
        path = Path(directory) / "catalog.sqlite"
        build(path, catalog)
        with closing(Library(path)) as library:
            for name, definition in frozen.items():
                term = definition["query"]
                assert not library.find(text=term, view="invariant")["items"]
                fallback = " OR ".join(f'"{word}"' for word in re.findall(r"\w+", term))
                rows = library.db.execute(
                    "SELECT c.pin FROM words JOIN cards c ON c.pin=words.pin "
                    "WHERE words MATCH ? AND c.view='invariant' ORDER BY bm25(words),c.pin LIMIT 5",
                    (fallback,),
                ).fetchall()
                assert 2 <= len(rows) <= 5
                print(name, len(rows), "exploratory OR hits")
            assert library.browse("power OR")["categories"][0]["executable_coverage"] == "candidate_only"


if __name__ == "__main__":
    export_probe()
    pilot = Catalog(path.read_bytes() for path in sorted((EV2 / "pilot").glob("*/packs/*.json")))
    coverage_probe(pilot)
    discovery_probe(pilot)
