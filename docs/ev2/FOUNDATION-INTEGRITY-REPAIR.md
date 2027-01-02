# EV2 foundation integrity repair

This patch is stacked on PR #15 at `9c2f998edad84761eb5de36dd16dea7b5ca8630d`.
It addresses the three blocking findings in the [foundation oversight report](https://github.com/quantomania-rudolph/Electronics-oh-my-/blob/f11486936a29182db9c81e83910ddd3b24da000e/evidence/ev2/foundation-overseer/REPORT.md).
The prior HOLD and original review evidence remain authoritative at
their recorded scope.

## Ordered dependency verification

EV2 now checks the effective B4 operator-to-definition role map against
the exact named source operands before reporting a verified dependency.
Both implicit and explicit canonical maps work. Remapped operands are
withheld, including commutative permutations under the current source
schema. Native EV1 retains its reviewed role-map behavior and raw result.
A future catalog can expose reviewed noncanonical maps when it can pin
the permitted mapping to the source semantics.

## Independently authorized family evidence

`ev2.census@2` supports exact evidence identities. Within a family row,
`any_of` is an array of alternatives. Each alternative is an array of
evidence identities that must **all** pass for that same subject and
scenario. Each identity pins the exact catalog revision and complete B3
bindings. An additional link outside the approved alternatives leaves
the family open, and a passing outcome can discharge two families only
when independently authorized for both. A family can omit `any_of` when
requirements are still being determined.

For example, an independently reviewed Pololu duty family can require
both a repeating duty fraction and a separate continuous on-time cap:

```json
{
  "version": "ev2.census@2",
  "rows": [{
    "family": "mechanical.duty",
    "scope": "component",
    "subject": "load",
    "scenario": "normal",
    "critical": true,
    "any_of": [[
      {"pin": "EOM-R-500075@1", "bindings": {"demand": "fraction"}},
      {"pin": "EOM-R-500076@1", "bindings": {"demand": "powered"}}
    ]]
  }]
}
```

Use `guided-plan` to propose the expected subject, then supply its
independently authorized digest as `--census-receipt`, separate from the
fresh application review. The receipt covers the EV1 lock, scenario,
exact pack hashes and normalized evidence clauses. Report
`coverage_status` describes structural reconciliation.
`semantic_coverage_status` and each `family_evidence` row show whether
the reviewed requirements were discharged. A legacy `ev2.census@1`
can still reconcile scope, with semantic coverage unassessed.
A guided result with required or unassessed family evidence remains
blocked even when a narrow rule passes.

Reviewed overlays can include `rule_conditions`, with exact `pin`,
`scope`, `subject` and `conditions`. This lets two duties on one part
carry separate meanings for the same generic condition key
(e.g. `basis`). Conflicts with a subject-wide assertion and duplicate
rule-scoped assertions are rejected. Typed binding evidence and receipt
requirements still apply.

## Independent numeric projection review

Every catalog literal requires a separate exact source-projection receipt
after ordinary record and source verification. This includes new manufacturer
records regardless of pack or rule ID. Bound operands retain their separate
source observation and lineage requirements. A claim JSON maps each exact rule pin to
`source_sha256`, `row`, `column`, `original_value`, `original_unit`,
`transform` and `conditions`. Pass it as `--projection-claims`.
`guided-plan` returns the per-rule `projection_review_subjects`. The
independent operator compares the exact bytes and cited cell or row
against the claim and destination bound with its canonical units and
reviewed context before supplying these digests in the trusted receipt
array. The engine checks that authorization against the exact reviewed
record, source, limit, operand concepts, variant data and claim. The
engine does not independently transcribe or validate the underlying
number. A compiler anchor alone continues to support discovery only.

For `EOM-R-500076`, the separate `cycle_policy_review_subjects` entry
authorizes the named `lact_one_minute_on_in_four` selection on one
exact application and component. Approving the numeric projection does
not select the policy. The supplier's illustration supplies the authored
cycle policy's basis. It does not establish a universal on-time rating.
A required duty family also needs its independently authored evidence
clause, as above.

`guided-export` labels the result `native_structural` and
`guided_outcomes_evaluated: false`. The existing B6-source and review gates
remain. `--design-only` continues returning the native design shape.
The exact SKU ranking issue is outside this repair.

## Builder verification

```bash
ev2=Engineering-Verification/EV2
export EV2_EDG_CHECKOUT=/workspace/scratch/ev2-edg
export EV1_TEST_DRIVE_PDF_DIR=/workspace/scratch/ev2-pdfs
export EV2_EXPANSION_PDF_DIR=/workspace/scratch/ev2-expansion
python -B -m unittest discover -s "$ev2/tests" -q
python -B Engineering-Verification/EV1/run_contract_tests.py B6 --pattern test_b6.py
python -B "$ev2/tests/guided_replay.py"
python -B "$ev2/pilot/expansion/test_expansion.py" -q
python -B "$ev2/pilot/expansion/test_foundation_integrity.py" -q
```

The exact frozen probe was run from a private staged copy. Its nominal
+23 V dependency and missing-catalog-source native export controls passed.
The original reproducer stops at its historical expected-unsafe assertion
when the swapped native -23 V now returns EV2 UNKNOWN. The frozen force
probe's ordinary review receipt now yields UNKNOWN at the projection gate;
its legacy census remains semantically unassessed. With test-only receipts
and an upgraded census supplied externally to the unchanged force probe,
the force gold, stale receipt, corrupt source, missing operand, omission
and native export controls ran. The unrelated-force assertion then stopped
because the duty family stayed open. Fresh tests cover the
original subtraction values and independent 13 V/4 V asymmetry, exact
Thomson nominal and 17,000 N disputed projection with fresh application
and record approvals, Pololu duty conjunction and wrong-family force
reuse with fresh application approvals, exact B3 binding identity,
independently allowed alternatives, and omission and stale receipt controls.
Independent review is still required. No accumulated suite or hardware
evaluation was run.
