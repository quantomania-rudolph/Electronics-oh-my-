# Independent focused repair retest — HOLD

Audited and verified the GitHub head of PR #15 at
`4f653f0aa6287458eeb8e265bf004b17303a1254`.
Repair oracle `010f160479879857a264758367a17b1ea45d3113` and original
oracle `c7261119ee6a2bfdd9f29aea4dbe80d355780035` remain intact.
The 12-pin relevance and comparator labels were committed at
`35177328fe15c854023019687850b84ab900b3d5` before new discovery or
execution. Relevance TSV SHA-256
`35ff4b770937eeb9013bc193110b179c8ed2bd6de325ce5e4ae329b2c3c95980`.

| Workload | Eligible candidate families | Critical candidate families | Relevant cards | Calls | UTF-8 JSON bytes | API time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original assisted | 44/83 | 28/44 | 56/105 | 204 | 208,333 | Historical |
| Repaired assisted | 60/83 (72.3%) | 44/44 conditional | 83/162 | 259 | 340,331 | 11.178 ms |
| Repaired one-call per design | 38/83 (45.8%) | 34/44 | 47/77 | 7 | 82,058 | 10.654 ms |

The repaired assisted run repeats the frozen per-design text/browse/facet/
batch/exact path. The historical total also includes two extra power-facet
sanity calls. The repaired compact path uses the same seven frozen text
inputs, one call each. All seven compact calls returned cards, versus zero
for original invariant text search. The repaired assisted taxonomy remains
83/83 and 44/44 critical. Timings sum API wall times and omit startup/model
interpretation. Payloads use standard JSON serialization. Per-design
results, omissions, pin-level relevance and counters are in
[repair-discovery.json](repair-discovery.json).

Assisted conditional discovery reaches all critical opportunities only by
crediting explicitly qualified acquisition options. The six battery
designs have no verified installed BQ76952 configuration or exact cell
protection window. The logger has no verified applicable charger, cell
revision or installed connector. For example, withholding these six BMS
credits plus logger chemistry, charge and wiring until part/configuration
evidence exists leaves at most 35/44 critical pairs. No new shipped card
was production-admitted.

To reach 79/83 under the existing 95% threshold, recover at least 19 more
distinct eligible pairs. The 23 remaining are storage ×6, wiring ×6,
chemistry ×5, charge ×5 and motor ×1. Start by acquiring variant-specific
storage and charge/chemistry evidence for actual pack candidates and
matched harness/conductor/connector limits. A connector projection alone
cannot establish harness ampacity. The actuator motor gap is distinct
from its existing eFuse candidate and needs exact DRV8256P or actual
assembly/motor coverage.

## Exact sources and scoped execution

All 11 original PDFs matched the manifest byte counts and SHA-256 pins.
The deterministic manufacturer reimport matched the committed three
packs. The source citations identify manufacturer-owned reference
materials and no redistribution grant was established. Original PDFs
remain in the private caches.

I verified the two motor steady-state windows, separate CAN VCC/VIO
windows, TPS26600 12 kΩ characterization conditions, and the exact
DR-RDN20 reverse limit. The eFuse characterization is no substitute
for proving the installed protection margin. The DR-RDN20 ceiling
requires knowing the stressed path and applicable thermal conditions.
The BQ76952 TRM supplies enable/register semantics and range, not the
actual configured thresholds or allowed cell windows. BQ25798 REG01
supplies charger configuration semantics, not the permitted cell limit.
P42A V3 permits 0–60 °C on its charge row while revision 1.7 lists 0–45 °C.
The applicable supplier revision must be established independently.
Molex's 9 A connector figure is specific to the reviewed Table 5
configuration and rise basis. It is a guideline requiring applicability
evidence and does not establish a cable current rating.

15 focused EV2 methods and 2 manufacturer methods passed. The independent
exact comparator runner checked 48 pre-frozen numeric vectors through
all 12 shipped rule projections. These are hypothetical operands.
Four shipped comparators also ran through actual EV1-backed guided
application with private pinned source bytes and test-only review:
STSPIN820, MC33926, TCAN1051HGV VCC and RECOM. Across 17 trials the results
were 6 PASS, 5 FAIL and 6 UNKNOWN, with cold/warm parity. The logger
showed **6.5 V FAIL**, **7 V PASS**, and **wrong-variant binding UNKNOWN**.
The untouched candidate remained UNKNOWN. The new logger's B1 fact
cites the exact selection row. Earlier generic-row results remain
historical. The six-design builder replay separately reproduced
6 PASS, 6 FAIL, 6 UNKNOWN and a declared dependency PASS/crossed UNKNOWN.
No false-safe outcome was observed in this bounded execution.

The CLI export succeeded with intact artifacts and independent test-only
receipts. Native B6 output from that export exactly matched guided
upstream output. Missing PDF, tampered PDF, missing receipt, stale
receipt and removed inventory with the old approval all exited 2 and
emitted no design. A reviewed inventory displayed selected, excluded
and unresolved rows and exposed the BMS gap alongside the narrow PASS.

**Remaining disclosure blocker:** Delete the critical BMS row and supply
a freshly computed approval for the reduced inventory. The smoke fixture
returns `disclosed_scope_only` with no open critical family in the guided
report. Overall status stays blocked by the original fixture. This
demonstrates missing disclosure, not a proven false-safe status. Stale
approval protection works, but the interface cannot detect omissions
relative to a separately reviewed expected family/subject inventory.
Bind a distinct, explicit reviewed expected census or equivalent coverage
assertion to review and report completeness against it. Retest missing or
relabeled entries as distinct cases, then re-run with the same denominator.

## Reproduce

Copy this evidence folder into a clean detached checkout of the exact
PR #15 candidate for execution. Keep the PR #16 branch independent.
From that checkout:

```sh
ev2=Engineering-Verification/EV2
p=evidence/ev2/agent-guided-verify
export EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-audit-pdfs
export EV2_MANUFACTURER_PDF_DIR=/tmp/ev2-verify-manufacturer
python -B evidence/ev1/datasheets/fetch_datasheets.py --output-dir "$EV1_TEST_DRIVE_PDF_DIR"
python -B "$ev2/pilot/manufacturer/import_sources.py" --ev1 "$EV1_TEST_DRIVE_PDF_DIR" --manufacturer "$EV2_MANUFACTURER_PDF_DIR" --out /tmp/ev2-verify-reimport --fetch
python -B "$ev2/pilot/manufacturer/test_manufacturer.py" -v
python -B -m unittest discover -s "$ev2/tests" -q
python -B "$ev2/tests/guided_replay.py"
python -B "$p/repair_discover.py"
python -B "$p/repair_apply.py"
```

Full accumulated suite deferred at HOLD. No production changes or
new admissions. Separate critical review should examine exact-source
conditions and selected census completeness before relaxing any blocker.
