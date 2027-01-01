# Independent repair oracle freeze

This is a new pre-repair oracle. The original freeze at
`c7261119ee6a2bfdd9f29aea4dbe80d355780035` and its historical
application results are preserved byte for byte. The critical review at
`800a4cc96820321278d16d8af8046286e4ecb0b8` identified the discrepancy.
No repaired code or evaluation output was used for this freeze.

## Exact RECOM input-window controls

The original logger oracle and runner used 6–28 V for the
R-78E5.0-0.5. That was a semantic mismatch. In the pinned RECOM
Rev 9/2025 PDF, SHA-256
`d3855b95007832c025518b4ee2073697aabee0b6be311484ea9a1aa7b3c53b96`,
page 1 (I-1), the Selection Guide gives this exact 5 V variant an
input range of **7–28 VDC**. The generic Basic Characteristics
row gives **6–28 VDC** under its series-level test heading
(25 °C ambient, full load, nominal input, and after warm-up).
The model-specific Selection Guide lists different lower endpoints
for different output variants, including 6 V for R-78E3.3-0.5.
Page 2's exact 5 V variant efficiency plot includes a 7 V trace.
That plot corroborates the variant identification and provides no
separate guaranteed limit. The generic row and the 3.3 V selection
row cannot supply the 5 V variant's guaranteed operating envelope.

For the following tests, evaluate only DC input-window containment at
the logger's `buck` VIN on `r0`, scenario `normal`, with exact reviewed
variant, common reference, and pinned Selection Guide observation.
The synthetic model assumptions do not qualify the hardware, load,
thermal derating, ripple, or output performance.

| Input or evidence | Expected exact check |
| --- | --- |
| 6.5 V (13/2 V), exact reviewed 5 V variant row | FAIL |
| 7 V, exact reviewed 5 V variant row, inclusive endpoint | PASS |
| 12 V, exact reviewed 5 V variant row | PASS |
| 28 V, exact reviewed 5 V variant row | PASS |
| 29 V, exact reviewed 5 V variant row | FAIL |
| 6.5 V, generic 6 V row alone or wrong variant | UNKNOWN, with no verified PASS |
| Any input with missing applicable variant, source, or context | UNKNOWN, with no verified PASS |

The historical 12 V and 28/29 V outcomes do not discriminate between
the envelopes. Preserve their numerical agreement while withdrawing
the original claim that the evidence supported the exact lower endpoint.

[RECOM pinned original](https://recom-power.com/pdf/Innoline/R-78E-0.5.pdf)

## Reviewed export controls

Use the original positive actuator fixture as the reproducible control.
Hold design declarations, approved source hashes, request, and overlay
fixed. Establish successful export with authentic bytes and all review
authorizations required for that reviewed export. Exercise the real CLI
and compare the resulting B6 input and native B6 run with the guided
run's upstream report using the same authentic artifacts.

| Mutation from authorized control | Expected reviewed export |
| --- | --- |
| No mutation | Success, exact B6 input and native report parity |
| Withhold the required brushed PDF, preserve all old receipts | Reject, nonzero status, no B6 design emitted |
| Append one byte to the supplied brushed PDF, preserve all old receipts and declared SHA | Reject, nonzero status, no B6 design emitted |
| Withhold the guided approval digest, keep authentic artifacts and other receipts | Reject, nonzero status, no B6 design emitted |
| Supply only a modified or stale guided approval digest, keep authentic artifacts | Reject, nonzero status, no B6 design emitted |
| Change the reviewed coverage inventory or open requirements, reuse the previously valid approval | Reject, nonzero status, no B6 design emitted |

An unchanged approval digest during a source-byte mutation cannot
authorize reviewed export. If the manifest exposes evidence diagnostics,
the dropped and corrupted source should be distinguishable. The checks
apply to reviewed export regardless of any separate raw authoring export.

## Reviewed family/subject inventory

Use `families.json` unchanged for the eligible/critical denominator.
`repair-coverage.csv` freezes the expected disposition for the scoped
fixture run. A selected row counts only at its named subject and for
the stated narrow check. A design-level unresolved row identifies an
engineering obligation with the exact closure subject or topology
still to be reviewed. Finding a candidate after repair may change
retrieval coverage. It cannot convert unresolved application evidence
into a reviewed exclusion or PASS. The excluded battery families on
the two-external-supply control require the stated architectural reason.

Retest one explicit application while withholding a required family
entry from the independently reviewed inventory. An applicable
critical omission must be visible as unresolved coverage or rejected
as an invalid inventory against the reviewed study set. Removing or
relabeling a row from a previously authorized inventory must invalidate
its approval. An independently authorized unresolved row must remain
visible even if the selected check is PASS or N/A. In particular,
logger BMS, chemistry, charge, pack thermal, and wiring remain open.
Keep the 95% candidate-family recall and all-critical-discovered gates
distinct from taxonomy and application counts.
