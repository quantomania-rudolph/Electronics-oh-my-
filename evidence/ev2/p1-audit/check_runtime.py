"""Exercise runtime.run using an explicitly test-only reviewed overlay."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from unittest import TestCase, main

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Engineering-Verification/EV2/tests"))
from source_replay import (
    CASES, DEMAND, LIMIT, PropagationCache, build, lineage_pin,
    observation, observation_pin, overlay_receipt, run, run_ev1,
)


class RuntimeAudit(TestCase):
    def test_activation_boundary_and_false_safe_poisons(self):
        cache = PropagationCache()
        reports = []
        trials = (
            ("below", "47", None, "PASS", 2),
            ("boundary", "48", None, "PASS", 2),
            ("above", "49", None, "FAIL", 2),
            ("missing-demand", "47", "missing", "UNKNOWN", 1),
            ("wrong-role", "47", "role", "UNKNOWN", 1),
            ("wrong-unit", "47", "unit", "UNKNOWN", 1),
            ("wrong-subject", "47", "subject", "UNKNOWN", 1),
            ("stale-lineage", "47", "lineage", "UNKNOWN", 1),
            ("lost-source", "47", "source", "UNKNOWN", 0),
        )
        for label, voltage, mutation, expected, bindings in trials:
            with self.subTest(case=label):
                rails = deepcopy(CASES["actuator"])
                source, _, consumers = rails[1]
                rails[1] = (source, voltage, consumers)
                subject = consumers[0][0]
                design, artifacts, _, _ = build("actuator", rails)
                fact = design["registry"]["facts"][subject + ".rating"]
                self.assertEqual(fact["part"], "DRV8256")
                catalog, observed, rule = observation(
                    0, fact["part"], fact["variant"], fact["locator"], fact["property"],
                    "recommended", "continuous", "V", ("4.5", "48"), [0, 1], demand=True,
                )
                observed["subject"] = subject
                base = run_ev1(design, artifacts=artifacts)
                value = "r1.l0.allocated"
                demand = dict(scope="component", subject=subject, role="input_demand",
                              concept=DEMAND, context=observed["context"] | {"rating": "model_derived"},
                              value=value, origin="reviewed_derived",
                              lineage_sha256=lineage_pin(base["trace"], value))
                limit = dict(scope="component", subject=subject, role="input_limit", concept=LIMIT,
                             context=observed["context"], value=subject + ".rating",
                             origin="source_fact", property=fact["property"], observation=observed)
                if mutation == "role":
                    demand["role"] = "input_limit"
                elif mutation == "unit":
                    demand["value"] = "r1.l0.i"
                    demand["lineage_sha256"] = lineage_pin(base["trace"], demand["value"]) or "0" * 64
                elif mutation == "subject":
                    demand["subject"] = source
                elif mutation == "lineage":
                    demand["lineage_sha256"] = "0" * 64
                elif mutation == "source":
                    del artifacts[subject + ".pdf"]
                    base = run_ev1(design, artifacts=artifacts)
                overlay = {"bindings": [limit] if mutation == "missing" else [limit, demand]}
                trust = {
                    rule["review"]["receipt_sha256"],
                    observation_pin(catalog.records["terms"]["TEST-TERM@1"], observed),
                    overlay_receipt(catalog, base["lock_sha256"], overlay),
                }
                cold = run(catalog, design, artifacts=artifacts, overlay=overlay, trusted_receipts=trust)
                warm = run(catalog, design, artifacts=artifacts, overlay=overlay,
                           trusted_receipts=trust, cache=cache)
                self.assertEqual(cold, warm)
                target, = [row for row in cold["evaluations"] if row["subject"] == subject]
                actual = target["outcome"]
                bound = [name for name, record in target["bindings"].items() if record["state"] == "bound"]
                reports.append(dict(label=label, expected=expected, actual=actual, bound=bound,
                                    applicability=target["applicability"], reason=target["reason"]))
                self.assertEqual(actual, expected)
                self.assertEqual(len(bound), bindings)
                self.assertEqual(cold["status"], "blocked")
        print(json.dumps(reports, sort_keys=True))


if __name__ == "__main__":
    main()
