"""Read-only pre-admission sweep of supplied source-worker packs on the six models."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path

from source_replay import CASES, Catalog, PropagationCache, build, overlay_receipt, run, run_ev1


def classify_test_rails(design):
    """One explicit fixture classification of already-declared forward power rails."""
    graph = design["component_graph"]
    scenario = design["scenario"]
    classifications = []
    for key, net in sorted(graph["nets"].items()):
        if net["domain"] != "power" or scenario not in net["scenarios"]:
            continue
        roles = [graph["ports"][port]["role"] for port in net["endpoints"]]
        if roles.count("source") == 1 and roles.count("load") == len(roles) - 1:
            classifications.append({
                "scope": "net", "subject": key, "classes": ["VoltageLink"],
                "conditions": {"power_basis": "qualified_steady_state_dc"},
            })
    return {"classifications": classifications}


def sweep(catalog):
    reports = {}
    cache = PropagationCache()
    for name, rails in CASES.items():
        design, artifacts, _, _ = build(name, rails)
        overlay = classify_test_rails(design)
        base = run_ev1(design, artifacts=artifacts)
        receipts = {overlay_receipt(catalog, base["lock_sha256"], overlay)}
        cold = run(catalog, design, artifacts=artifacts, overlay=overlay, trusted_receipts=receipts)
        warm = run(catalog, design, artifacts=artifacts, overlay=overlay, trusted_receipts=receipts, cache=cache)
        assert warm == cold
        assert cold["status"] == "blocked"
        assert all(row["outcome"] in ("N/A", "UNKNOWN") for row in cold["evaluations"])
        reports[name] = {
            "outcomes": dict(Counter(row["outcome"] for row in cold["evaluations"])),
            "applicability": dict(Counter(str(row["applicability"]) for row in cold["evaluations"])),
            "binding_states": dict(Counter(binding["state"] for row in cold["evaluations"]
                                           for binding in row["bindings"].values())),
            "classifications": overlay["classifications"],
            "evaluations": cold["evaluations"], "report_sha256": cold["report_sha256"],
        }
    return reports


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("packs", type=Path, nargs="+")
    parser.add_argument("--report", type=Path, help="Output path for per-candidate JSON diagnostics")
    args = parser.parse_args()
    catalog = Catalog(path.read_bytes() for path in args.packs)
    if any(entry["review"]["state"] == "reviewed"
           for table in ("rules", "dependencies") for entry in catalog.records[table].values()):
        parser.error("this sweep requires pre-admission candidate packs")
    reports = sweep(catalog)
    summary = {
        "catalog_sha256": catalog.summary["semantic_sha256"],
        "rules": len(catalog.records["rules"]),
        "distinct_rule_signatures": len(catalog.duplicate_groups),
        "soft_duplicate_groups": len(catalog.soft_candidates),
        "term_states": dict(Counter(entry["state"] for entry in catalog.records["terms"].values())),
        "by_design": {name: {key: result[key] for key in ("outcomes", "applicability", "binding_states")}
                      for name, result in reports.items()},
    }
    if args.report:
        args.report.write_text(json.dumps({"summary": summary, "designs": reports}, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
