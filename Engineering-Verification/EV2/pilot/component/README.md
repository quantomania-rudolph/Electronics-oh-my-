# EV2 Phase 1 component and interface pilot

Based on the frozen `ev2.catalog@1` interface at
`6374fcbffdc5ec013d9054a22197c0fa1661010f`. The inventory covers all
`self.require` calls in 13 selected production EDG files. The manifest pins
each file's exact bytes, EDG revision and license, and the reference and evaluator
files used in the source audit. The loader reads those local files with a 256 KiB
limit per file and checks each SHA-256 before parsing. AST traversal accounts for
every call in the selected files and accepts only audited named operands of
`contains` and `within`. Python and Scala from EDG are inert inputs. The upstream
license notice accompanies the adapter.

| Scope | Native calls included as candidates | Notes |
| --- | ---: | --- |
| Analog link | 4 | Drive voltages, nested signal envelopes, receiver signal window, aggregate draw |
| Digital link | 3 | Drive voltage hull, current windows, exact threshold hull/intersection orientation |
| Crystal link | 1 | Crystal frequency inside the driver window |
| Ground link | 1 | Reference voltage inside the receiving ground window |
| Passives and indicators | 2 | Series resistor dissipation and voltage-indicator LED current target |

The component trace records 46 native calls, with 11 adapted inclusions,
35 rejections, zero duplicates and zero quarantined pack records. All 11 rules
are in `candidate` review state. The vocabulary pack carries 20 scoped model
concepts and 22 source-operand observations pending reviewed term mapping. Two
analog source operands recur under different checks and share their respective
concept. The applicant and comparator in every rule retain distinct engineering
roles. Two rules may compare the same dimension with different receiver classes,
aggregations or purposes. The resistor candidate needs evidence for dissipation
and the applicable rating conditions. The LED target is a configured functional
request.

All operands are scoped model quantities. A later binder must verify availability,
subject, scenario, sign, rating lineage and conditions before constructing them.
The digital voltage hull and digital current-limit intersection have different
input sets. An EDG abstract port's unbounded or zero default, unknown driver
participation, missing ground reference, or empty/incompatible aggregate supplies
no usable interval here. The source manifest retains rejected protocols,
connectivity logic, drive conflicts, impedance heuristic, compound LED
constraints and Jacdac source candidates. The Jacdac model's widened working
voltage and typical-only capacitance require particular care.

For upstream comparison, the pinned `ConstraintExpr.py` defines range
`contains` via reversed `within`. The pinned `ExprEvaluate.scala`, lines 214–220,
implements endpoint inclusion with equality for finite nonempty ranges.
`conservative_fail` reproduces that Boolean boundary for a finite known envelope
that overlaps and extends outside its allowed window. The EDG rule covers empty
range operands and does not establish how EV2 should interpret missing facts.
The tests compare the emitted expressions through the EV1 B5 comparator against
hand-labelled finite cases under these restrictions. EDG's compiler and complete
link graphs were outside the differential scope.

`manufacturer-handoff.json` records four source-pinned semantic mismatches read
from verified original PDFs in a private cache. These are source-backed
translator acceptance labels, separate from catalog rules and generated packs.
DDR-30 observations are examples for coordination with the power owner. The EV1
literal gate accepts all four misleading interpretations, which is the baseline
limitation the future EV2 translator must catch.

## Reproduce

From the Electronics repository root with the EV2 requirements installed:

```sh
git clone https://github.com/BerkeleyHCI/PolymorphicBlocks.git /tmp/ev2-edg
git -C /tmp/ev2-edg checkout --detach ba2695cd835ef0c1797ebc546ebd2e99faa338d8
pilot=Engineering-Verification/EV2/pilot/component
python "$pilot/import_edg.py" /tmp/ev2-edg /tmp/ev2-component-reimport
python Engineering-Verification/EV2/catalog.py validate "$pilot"/packs/*.json
python Engineering-Verification/EV2/catalog.py import "$pilot"/packs/*.json
EV2_EDG_CHECKOUT=/tmp/ev2-edg PYTHONDONTWRITEBYTECODE=1 \
  python -m unittest discover -s "$pilot" -v
python evidence/ev1/datasheets/fetch_datasheets.py --output-dir /tmp/ev2-component-pdfs
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-component-pdfs \
  python evidence/ev1/test-drive/test_source_check.py
```

Observed: four component tests passed. These cover two byte-identical imports,
a changed-source-byte rejection, the exact packs through the public CLI, and
33 finite predicate outcomes (11 gold, 11 poison, 11 boundary). Eleven missing
fixtures assert the declared UNKNOWN policy. Runtime missing-data behavior,
six-design applicability, binding, lineage and incremental parity require the
foundation implementation. The catalog import semantic SHA-256 is
`1ea107d4b64e2c70f833a57e104f09bcfdff18aeb608645ed4bb734c7e546bab`.
The eight safe-to-stage EV1 originals matched the pinned bytes. The two flagged
files were skipped. The literal source-gate run returned TP 16, TN 93, FP 0,
FN 0 on its literal tests, and accepted each of the four semantic poison rows.

## Review handoff

Worker 1 should compare the ground reference/window with power-ground vocabulary
and preserve the analog/digital aggregate-current distinction from generic rail
quantities. The two ground and voltage-input checks could only be consolidated
with matching subject, context and role bindings. No cross-worker duplicate has
been adjudicated. Request targeted source-worker review of the adapter, all
11 admitted-to-pack comparisons, ground default exclusion, resistor lineage,
configured LED target and the four manufacturer case labels. Report independent
review and receipt separately before activating any candidate. The remaining
motor-drive, temperature/duration and evidence-specific checks need qualified
sources or a suitable binder/contract expression. Broader batches should wait
for the Phase 1 gate.
