# Pre-execution corrective freeze

Baseline `f787418d17a223aae43dccd0f8d3f3383419f5ab`; critical review
`04ea2f59a48b5f8f676f2db824d845f11d58ce29`. The original actuator
oracle and observed outcomes are historical and unchanged. Match the
existing private SHA-256 pin for original supplier evidence.

| Case | Duty ratio ≤25% | Continuous on-time ≤60 s | Combined |
| --- | --- | --- | --- |
| 45 s / 240 s | PASS | PASS | PASS |
| 61 s / 244 s | PASS | FAIL | FAIL |
| 60 s / 200 s | FAIL | PASS | FAIL |
| 60 s / 240 s | PASS | PASS | PASS |
| 70 s / 240 s | FAIL | FAIL | FAIL |
| 60 s / missing window | UNKNOWN | PASS | UNKNOWN |

A failed component defeats the conjunction. An unknown component never
turns a non-failing conjunction into PASS. Use actual separate checks
for seconds and the dimensionless ratio. Keep unrounded exact polarity.

| External fixture load × ratio | Derived force | Independent design ceiling 480 N | Supplier 110 lbf projected to 489.304377678655 N |
| --- | --- | --- | --- |
| 100 N × 2 | 200 N | PASS | PASS |
| 242.5 N × 2 | 485 N | FAIL | PASS |
| 260 N × 2 | 520 N | FAIL | FAIL |

Positive guided verdicts require exact separately supplied test-only
record, overlay, application, and census receipts plus applicable exact
operands. The module claim requires verified published bytes. The design
ceiling is a distinct fixture-authored requirement. Native B5 remains
UNKNOWN on the derived force. Absent overlay approval, wrong linkage
or role, stale lineage after gain change and withheld supplier evidence
must yield no guided PASS. The synthetic approvals exercise the existing
path and confer no independent real-world authorization or qualification.
