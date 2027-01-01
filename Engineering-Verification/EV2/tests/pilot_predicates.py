"""Replay frozen source-worker numeric oracles through the EV2 runtime comparator."""
from collections import Counter
import json
from pathlib import Path
import sys

EV2 = Path(__file__).resolve().parents[1]
EV1 = EV2.parent / "EV1"
PILOT = EV2 / "pilot"
sys.path[:0] = [str(EV2), str(PILOT / "power"), *(str(EV1 / f"B{stage}") for stage in range(1, 6))]

from index import Catalog
from runtime import compare_bound_intervals
from test_power import ORACLES, source_predicate


def main():
    paths = sorted(path for family in ("power", "component") for path in (PILOT / family / "packs").glob("*.json"))
    catalog = Catalog(path.read_bytes() for path in paths)
    component = json.loads((PILOT / "component/predicate-cases.json").read_bytes())["cases"]
    report = {}
    for pin, rule in sorted(catalog.records["rules"].items()):
        native = int(pin.rsplit("-", 1)[-1].split("@", 1)[0])
        if native >= 300000:
            case = component[str(native - 300000)]
            values = {name: (case[name], case["limit"], expected)
                      for name, expected in (("gold", "PASS"), ("poison", "FAIL"),
                                             ("boundary", "PASS"), ("missing", "UNKNOWN"))}
        else:
            index = native - 200000
            gold, limit, poison, boundary = ORACLES[index]
            values = {"gold": (gold, limit, "PASS"), "poison": (poison, limit, "FAIL"),
                      "boundary": (boundary, limit, "FAIL" if index == 8 else "PASS"),
                      "missing": (None, limit, "UNKNOWN")}
        outcomes = {}
        for label, (demand, limit, expected) in values.items():
            result, reason = compare_bound_intervals(rule, demand, limit)
            if result != expected:
                raise AssertionError((pin, label, expected, result, reason))
            if native < 300000 and demand is not None and source_predicate(index, demand, limit) != (result == "PASS"):
                raise AssertionError((pin, label, "upstream comparator disagreement"))
            outcomes[label] = {"expected": expected, "actual": result, "reason": reason}
        report[pin] = outcomes
    counts = Counter(case["actual"] for outcomes in report.values() for case in outcomes.values())
    print(json.dumps({"count": len(report), "counts": dict(counts), "rules": report}, sort_keys=True))


if __name__ == "__main__":
    main()
