# EV1 practical test drive and literal source gate

Experimental, additive studies on the exact B1–B6 import (PR #6). No runtime changes,
no new framework and no claim of hardware qualification. Do not merge independently
of the EV1 acceptance review. The 49-line source gate is a proof-of-concept for EV3,
not an admission authority.

## Run locally
From repository root, in an isolated environment with Python 3.11+, updated Poppler
(pdftotext) and the EV1 test dependencies:
```sh
python -m pip install -r Engineering-Verification/EV1/B1/requirements-test.txt
python3 evidence/ev1/datasheets/fetch_datasheets.py
python evidence/ev1/test-drive/test_source_check.py
python evidence/ev1/test-drive/drive_six.py
```
The cache defaults to ~/.cache/electronics-oh-my/ev1-datasheets. Optionally set
EV1_TEST_DRIVE_PDF_DIR and EV1_TEST_DRIVE_MANIFEST; EV1_FRAMEWORK_DIR can point to
another exact checkout. Reports and design JSON are emitted privately to
~/.cache/electronics-oh-my/ev1-test-drive (EV1_TEST_DRIVE_OUTPUT overrides it).
Do not commit original PDFs. Do not enable the two flagged documents merely to
increase the count.

## Executed preliminary results
Eight pinned manufacturer originals were downloaded, byte size and SHA-256 matched.
The two flagged originals were not downloaded. The author transcribed 16 source
rows before the tests; these are not independent semantic reviews.

| Literal evidence gate | Accepted | Rejected |
|---|---:|---:|
| Genuine citations | 16 | 0 |
| Broken citations | 0 | 93 |

Corruptions: altered number, invented row, wrong document hash, wrong page,
nonexistent numeric cell, swapped numeric indices. These are correlated mutations
of a small corpus, not a confidence claim about arbitrary documents or languages.
Four deliberately misleading but literally real citations (wrong variant column,
stress/normal confusion, typical/guaranteed confusion, transient/continuous confusion)
all passed literal matching. That is expected and is a hard limit of the technique.
No semantic-accuracy claim is made.

Six designs ran through B1–B6: battery actuator; stepper stage; motor plus auxiliary
converter; CAN bus-power node; redundant supply; protected CAN node. Models contain
abstract ports and assumptions, not complete schematics; motor waveforms, internal
conversion, actual efficiency, thermal conditions, mechanical and protection behaviors
are not validated. Each design checked input voltage envelopes and power/current
budget arithmetic; explicit rail allocation feeds power computations; two-load rails
exercise fan-in. Total 48 nominal derived outputs matched exact independent decimal
arithmetic, 14 narrow nominal checks passed, 24 intentional faults detected (6 each of
overvoltage, missing evidence, invalid dependency, missing physical connection).
12 warm/cold B4 comparisons across input changes matched exactly; the six per-design
caches registered nonzero hits. B6 correctly blocked all six overall because the
topological declarations are provisional. Never convert synthetic review attestations
in the models to real approvals. No hardware or ngspice test has been run.

## Lean source admission contract
1. Worker obtains the original pinned document and records part, variant, page,
   literal row, selected numeric cells, units, bound type and test conditions.
2. Literal gate checks independent manifest digest, complete unique row on the
   page, selected cell values and actual B1 quantity endpoints. Save returned
   proof digest. This is not broad extraction; unsupported formats stay unresolved.
3. A separate reviewer independently reads the same source before seeing the
   worker's interpretation, supplies their own relevant fields, then compares.
   Check row/column variant, min/typ/max, normal/stress, continuous/peak,
   units/conversions, conditions, missing fields and conflicting revisions.
   A mismatch requires correction or an explicit information request, not approval.
4. Use B1's existing author/reviewer separation and assertion-digest admission;
   stale assertion or revised source invalidates the lock. Do not admit facts on the
   literal digest alone. Missing, malformed or nonextractable sources are unknown.
5. Reviewer cites page/table and rationale; overseer independently verifies failures
   and a sample of passes. On a separate held-out corpus report semantic TP/TN/FP/FN,
   unresolved coverage, and false-safe rate. No success target can be claimed from
   literal tests alone. Extend only for recurrent systemic format failures.

EV2 should leverage existing unit/quantity and numerical libraries where they add
demonstrable value, not reinvent arithmetic or overbuild a universal electrical
rule engine. Preserve the existing relation and invariant extension contracts.
Electrical engineering predicates still require trustworthy engineering provenance;
no generic solver can infer missing ratings. ngspice remains EV2.5.

Scope: exploratory software testing only, not the end checkpoint or independent
critical module review. Follow existing gold/poison and regression policies.
