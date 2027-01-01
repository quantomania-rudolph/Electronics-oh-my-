# Frozen independent expectations

Scope is the six EV1 abstract normal-mode designs plus a distinct synthetic
rechargeable instrumentation logger. The redundant DC supply is the non-battery
control. Battery chemistry, charging, BMS, temperature, wiring and storage are
design-level evidence questions even when the EV1 normal-mode graph omits them.
The logger adds charging and storage review and a sensor rail. No assumed pack
voltage is a manufacturer battery rating.

The eligible and critical design-family pairs live in families.json. Category
recall requires a directly relevant discoverable family category, including an
explicit gap. Candidate recall requires a relevant source-backed executable
candidate with the right role and applicability, independently of review or
activation. An undifferentiated ancestor does not count. Group all variants of
one candidate-backed family once per design. Classify unrelated candidates as
irrelevant to that design's query task. Record reviewed fixture executions
separately. No implied coverage for battery chemistry from voltage or current.

Use the pinned EV1 manufacturer PDFs corroborated by PR #7 and the earlier
audit. For each model the exact tested input envelope and independent nominal
point are below. An inclusive upper endpoint passes, one volt over fails,
and missing eligible evidence or binding is UNKNOWN. A reviewed variant,
condition, role or lineage mismatch cannot produce PASS. Stale application
authorization must not authorize export or execution.

| design | rail | recipient | pinned PDF/page | enclosure, V | nominal V |
| --- | --- | --- | --- | --- | --- |
| actuator | r1 | brushed VM | drv8256.pdf/7 | 4.5..48 | 24 |
| stepper_stage | r0 | stepper VS | STSPIN820.pdf/6 | 7..45 | 24 |
| motor_aux | r0 | bridge steady supply | MC33926.pdf/6 | 5..28 | 12 |
| can_node | r0 | din DDR-30G-5 | DDR-30-SPEC.PDF/2 | 9..36 | 24 |
| redundant_supply | r0 | redundancy VIN | DR-RDN20-SPEC.PDF/1 | 21..28 | 24 |
| protected_can | r0 | efuse operating VIN | tps2660.pdf/7 | 4.2..60 | 12 |
| battery_logger | r0 | buck R-78E5.0-0.5 | R-78E-0.5.pdf/1 | 6..28 | 12 |

Native B6 output must survive a guided export unchanged. For a source-backed
battery voltage containment candidate, explicitly attach a modeled source voltage
and a same-reference design requirement window. Their test-only values are
12 V and 9..15 V. A 16 V source definitely fails and a missing window abstains.
A legitimate battery current recommendation requires the exact chemistry,
part, state of charge and temperatures. This fixture supplies none of those
rating facts and can never establish an admitted discharge outcome.
