# Phase 1 independent audit — HOLD

Candidate PR #11 at `8e6d9226d452af778bce68724e3ed0959a0117e5`.
Confirmed the main acceptance and the exact reviewed PR #12 and #13
heads are ancestors. No production changes. Issue #8 remains the umbrella.

The initial manufacturer and contract expectations were frozen at
`b808f1877ad4024a7825159bd1298b80396d1a3c` before reading the runtime
handoff or executing the candidate. Source-native comparator labels were
frozen separately at `ea1fc91`, after the applicability replay and before
numeric execution. SHA-256 for the manufacturer TSV is
`a5c1a7b9e80562cf1771dcb8c3683c6cd81498b5cb476f13986dddec93feacf4`.
The numeric oracle SHA-256 is
`1bedae7a3857d0feebca713222dc88be035b8c4187cb8210b2a31786838e0b68`.
Source rows use byte-verified manufacturer originals identified in the
EV1 manifest. Eight downloaded, two flagged originals excluded.

## Gate blockers and remediation

- The integrated catalog has 26 distinct candidates and zero admitted pilot
  rules demonstrated in the six models. No exact or soft duplicate groups
  were reported. The replay confirmed 36 applicable, 162 inapplicable, 650
  unresolved of 848 evaluated records across six models. All unresolved
  evaluations were required. Of these 650, 72 were missing reverse-driving
  state and 578 lacked selector context. All 72 preview bindings on
  applicable candidates were missing and all 36 outcomes were UNKNOWN.
  All six were blocked and cold/warm reports matched. The existing 52
  term ledger entries are all classified unknown.
- The slot inventory identifies 18 exact supply nets across the six models.
  For EOM-R-200001, attach the exact scenario-active source-port voltage
  with lineage from the corresponding EV1 `rN.bus` assertion. Build the
  simultaneous intersection of every sink's admitted supply operating
  envelope on that exact net, same common reference, steady-state DC.
  Existing facts such as DRV8256P VM, STSPIN820 VS, DDR-30G-5 VIN and
  TCAN1051HGV VCC cover only their respective loads and input ports. The
  graph fixtures carry component-scoped leaves rather than the scoped
  net operands required here. Publish explicit B3 declarations and reviewed
  derived lineages, including membership. Missing load/motor/logic bounds
  require an information request. Disjoint sink ranges require a conflict,
  even if one sink's envelope would pass.
- For EOM-R-200002, sum each scenario's simultaneous incident-load
  current enclosures from the exact `rN.lM.i` values. Existing two-load
  `rN.total` values need reviewed net-scoped lineage. Review declared
  one-load identities as well. Bind a guaranteed continuous source
  current envelope from the exact source output port, part and variant,
  under matching input voltage and local thermal/operating conditions.
  The input voltage PDF facts and the fixtures' load currents cannot
  establish source current capability. Identify actual source and load
  parts where the fixtures use abstract battery, motor and logic labels.
- For backfeed, review mode plus participant inventory, drive voltage
  and current capability, and absorption voltage/current under exact
  conditions for each of 18 classified rails. Separately disposition
  unclassified components and return nets. Candidate false exclusions
  and omitted applicable families still need an independent census.
- The strongest case for advancing is that the gate fails closed, the
  source adapters rebuild byte-for-byte, the comparator agrees with
  independent exact cases and a test-only overlay binds and evaluates
  through EV1. That evidence supports retaining the foundation and
  repairing the pilot. The integrated catalog still cannot demonstrate
  complete application on any of the six designs. The accumulated suite
  was deferred until these blockers are resolved. Run it once at the
  repaired checkpoint.

## Observed counts and study limits

See [matrices.csv](matrices.csv) and [binding-gaps.csv](binding-gaps.csv).
The integrated applicability counts are observed categories without an
independent full expected census. A pilot precision or recall estimate
from them would be unsupported. The limited vocabulary spot check resolved one normalized French alias
and four distinct same-unit role pairs. One unreviewed language lookup
abstained. Eligible coverage 5/5 (95% Wilson 56.6–100%), positive
precision and recall 1/1 (20.7–100%), specificity 4/4 (51.0–100%). The
vocabulary assertions use a synthetic example and distinct pilot concept
records, with no representative corpus or pre-output frozen pair IDs. The translator cases exercise a test ledger and
test-only receipts. They do not establish actual integrated term coverage
or authorization. Six negative claims abstained, so specificity by
explicit rejection is 0/6 and abstention is 7/13. The six exact matches
give precision and positive recall 6/6, each 95% Wilson 61.0–100%.
Correctly resolved eligible translation coverage is 6/12, 50.0%
(25.4–74.6%). The fixture suite supplies neither a representative
document sample nor evidence of population-level accuracy.

Test-only runtime applicability 9/9 (95% Wilson 70.1–100%). Two real runtime
PASS, one FAIL and six UNKNOWN were observed using synthetic review and
scenario assumptions with a real DRV8256P source row. PASS precision and
recall 2/2 (34.2–100%), specificity 1/1 (20.7–100%), abstention 6/9,
decidable coverage 3/3 (43.9–100%). Eleven expected test-only slots bound
and seven unavailable slots abstained. No negative verdict is assigned
to abstention. Integrated applicable binding coverage is 0/72 (0–5.1%)
and actual applicable pilot outcome coverage is 0/36 (0–9.6%). There
were zero false-safe results in these small runtime cases. The numeric
tier independently exercised all 26 source candidates, 104 exact synthetic
vectors, with 51 PASS, 27 FAIL and 26 UNKNOWN. Its units and operands
are hypothetical, so these figures are not deployed EV1 assurance.

Risk inventory with independent evidence in this pass covers reading all
26 native comparison sites and the bounded numeric direction/strictness
projections, all four prior manufacturer semantic regressions, and the
limited manufacturer holdout. Remaining review includes source extractor
line-by-line validation, differential execution of native APIs, all
high-consequence source-to-EV1 binding/activation paths, manual and
ambiguous claims beyond these source rows and all 650 critical candidate
unknowns. Existing suite passes provide coverage for reverse topology
and dedup, with no independent complete wrong-topology or conflict study.

## Reproduction and critical files

From the repository root with the pinned dependencies and private PDF
cache as described in CATALOG-RUNTIME:

```sh
export EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-audit-pdfs
ev2=Engineering-Verification/EV2
python -B -m unittest discover -s "$ev2/tests" -v
python -B "$ev2/tests/source_replay.py" -v
python -B "$ev2/tests/pilot_replay.py" "$ev2"/pilot/*/packs/*.json --report /tmp/ev2-audit-sweep.json
EV2_EDG_CHECKOUT=/tmp/ev2-audit-edg python -B -m unittest discover -s "$ev2/pilot/component" -v
EV2_POWER_EDG=/tmp/ev2-audit-edg EV2_POWER_FITCALC=/tmp/ev2-audit-fit python -B "$ev2/pilot/power/test_power.py" -v
for audit in evidence/ev2/p1-audit/check_*.py; do python -B "$audit" -v; done
```

Scoped methods passed 12 foundation, 3 upstream manufacturer replay,
4 component, 6 power and 4 independent, totaling 29. The source replay
included a declared B3 extension and exact cold/warm report comparisons.
In a temporary copy, replacing the definite-violation FAIL in B5
`checks._compare` with PASS caused the independent 49 V out-of-range
runtime case to fail. No mutation was applied to the branch.

Critical review files are EV2 `catalog.py`, `catalog.schema.json`,
`translation.py`, `index.py`, `review.py` and `runtime.py`, especially
`_admission`, `_applies`, `_related`, `_bind`, `_binding_origin`,
`_reverse_flow`, `lineage_pin` and `compare_bound_intervals`.
Also inspect `pilot/component/import_edg.py`, `pilot/power/import_power.py`,
`pilot/power/selection.py`, EV1 B4 `propagation.py`, B5 `checks.py`, and
B6 `verification.py` around cache, provenance and condition enforcement.
