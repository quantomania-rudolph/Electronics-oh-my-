#!/usr/bin/env python3
"""Frozen motion/protection cases. Execute B1–B5 only after B6 acceptance."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def load(path):
    return json.loads(path.read_text())


def verify_fixture_files():
    frozen = load(HERE / "freeze.json")
    for filename, digest in frozen["sha256"].items():
        if sha256((HERE / filename).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Frozen file changed: {filename}")
    families = [load(HERE / f"A{index}.json") for index in range(1, 7)]
    sources = load(HERE / "sources.json")
    topologies = set()
    for index, family in enumerate(families, 1):
        if (family["family"] != f"A{index}" or set(family["cases"]) != {"gold", "poison"}
                or family["cases"]["gold"] == family["cases"]["poison"]):
            raise ValueError("Family identity or gold/poison labels changed")
        topology = tuple(sorted(tuple(sorted(net["ports"])) for net in family["nets"]))
        if topology in topologies:
            raise ValueError("Duplicate topology")
        topologies.add(topology)
        for fact in family["facts"]:
            source = sources[fact["source"]]
            if source["actual"] != family["source_pin"] or source["actual"] != source["pinned"]:
                raise ValueError(f"Source pin mismatch: {family['family']}")
            lower, upper = map(Fraction, fact["bounds"])
            if lower > upper or not fact["locator"]:
                raise ValueError(f"Invalid source row: {fact['id']}")
        outputs = {item["writes"] for item in family["relations"]}
        for case in family["cases"].values():
            for expected in case["scenarios"].values():
                if not set(expected["outputs"]) <= outputs or expected["gate"] != "BLOCKED":
                    raise ValueError("Output or gate oracle is invalid")
                for endpoints in expected["outputs"].values():
                    lower, upper = map(Fraction, endpoints)
                    if lower > upper:
                        raise ValueError("Inverted expected bounds")
    return families, sources


def pin_engine(engine, accepted_sha):
    sha = subprocess.check_output(["git", "-C", str(engine), "rev-parse", "HEAD"], text=True).strip()
    if sha != accepted_sha or len(accepted_sha) != 40:
        raise ValueError("Check out the exact independently accepted B6 engine commit")
    dirty = subprocess.check_output(
        ["git", "-C", str(engine), "status", "--porcelain", "--", "Engineering-Verification/EV1"],
        text=True,
    )
    stages = engine / "Engineering-Verification" / "EV1"
    if dirty or any(not (stages / "B6" / name).is_file() for name in ("HANDOFF.md", "GATE-REPORT.md")):
        raise ValueError("Clean pinned engine and both B6 acceptance artifacts are required")
    for stage in reversed(range(1, 6)):
        sys.path.insert(0, str(stages / f"B{stage}"))
    return sha


def observe(registry, physical, dependency, declarations, pack, mode):
    from checks import run_checks
    from component_graph import ComponentGraph, GraphError
    from dependency_graph import DependencyGraph
    from propagation import propagate, standard_adapter
    from registry import RegistrySnapshot

    snapshot = RegistrySnapshot.from_data(registry)
    physical["registry_digest"] = snapshot.digest
    try:
        graph = ComponentGraph.from_data(snapshot, physical)
    except GraphError as error:
        return dict(status="REJECTED", diagnostic=error.code, stage="B2",
                    path=error.at, gate="BLOCKED", outputs={})
    dependency.update(registry_digest=snapshot.digest, component_graph_digest=graph.digest)
    compiled = DependencyGraph.from_data(snapshot, graph, dependency)
    adapters = {rid: standard_adapter(snapshot, rid, entry["operation"], entry["roles"])
                for rid, entry in declarations.items()}
    report = json.loads(run_checks(compiled, mode, adapters, pack).json())
    propagation = propagate(compiled, mode, adapters)
    raw = report["checks"][mode + ".window"]
    outputs = {vid: [str(bounds.lo), str(bounds.hi)]
               for vid, bounds in propagation["values"].items()
               if dependency["values"][vid]["source"]["kind"] == "derived"}
    observed = dict(status=raw["status"], diagnostic=raw["diagnostic"], gate=report["gate"],
                    outputs=outputs, relation_status=propagation["relations"],
                    missing_outputs=list(propagation["missing_outputs"]), blockers=report["blockers"],
                    report=report, reviewed_override=None)
    secondary = report["checks"].get(mode + ".carrier")
    if secondary is not None:
        observed["secondary"] = [secondary["status"], secondary["diagnostic"]]
    return observed


def differences(expected, observed):
    different = []
    for key, wanted in expected.items():
        if key == "blocker":
            matches = wanted in observed.get("blockers", [])
        elif key == "relation_status":
            matches = all(observed.get(key, {}).get(rid) == state for rid, state in wanted.items())
        else:
            matches = observed.get(key) == wanted
        if not matches:
            different.append(key)
    return different


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--static-only", action="store_true")
    parser.add_argument("--b1-b5-only", action="store_true", help="Emit component reports, excluding B6 interchange")
    parser.add_argument("--engine", type=Path)
    parser.add_argument("--accepted-b6-sha")
    args = parser.parse_args()
    families, sources = verify_fixture_files()
    if args.static_only:
        print("Static integrity OK: 6 distinct families, 12 labeled base cases")
        return 0
    if not (args.b1_b5_only and args.engine and args.accepted_b6_sha):
        parser.error("B6 interchange CLI is pending. A scoped run needs --b1-b5-only, --engine and --accepted-b6-sha.")
    commit = pin_engine(args.engine.resolve(), args.accepted_b6_sha)
    from registry import assertion_digest
    from prepare import materialize

    failures = 0
    for family in families:
        for label, case in family["cases"].items():
            for mode, expected in case["scenarios"].items():
                try:
                    inputs = materialize(family, case, sources, assertion_digest)
                    observed = observe(*inputs, mode)
                    mismatches = differences(expected, observed)
                except Exception as error:
                    observed = dict(status="ERROR", error_type=type(error).__name__, message=str(error))
                    mismatches = ["unexpected_engine_error"]
                failures += bool(mismatches)
                print(json.dumps(dict(engine=commit, family=family["family"], case=label, scenario=mode,
                                      expected=expected, observed=observed, mismatches=mismatches), sort_keys=True))
    return int(failures > 0)


if __name__ == "__main__":
    sys.exit(main())
