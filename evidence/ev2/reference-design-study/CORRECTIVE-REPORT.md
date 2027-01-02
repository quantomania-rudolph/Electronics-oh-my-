# Bounded actuator corrective retest

Exact baseline `f787418d17a223aae43dccd0f8d3f3383419f5ab`.
Corrective oracle frozen at `f259a993c48c94100bb9505ced4e4c603d016722`
before execution. Historical reference and actuator oracles and results
remain intact. No changed production code or baseline acceptance.

## Orthogonal duty and force

Six native B6 duty cases ran distinct B5 checks for a dimensionless
25% ratio and a continuous 60-second ceiling. At 61/244 the ratio
passes and on-time fails. At 60/200 the ratio fails and on-time
passes. Both boundaries pass at 60/240. The missing window yields
ratio UNKNOWN, on-time PASS and a combined UNKNOWN. The runner derives
the conjunction from the two emitted B5 verdicts. The scalar checks
retain their separate meanings.

Eight guided force cases reuse the exact baseline reviewed-derived
binding. For 200, 485 and 520 N, the supplier-limit outcomes are
PASS, PASS and FAIL with explicit test-only approval and exact
transitive lineage. Independently comparing the resulting interval to
the fixture's 480 N design ceiling gives within, over and over.
The separate ceiling is an audit calculation and carries no guided
approval. At 485 N the narrower design ceiling therefore rejects
the demand even though the supplier screening is within its bound.
The supplier bound is the source's rounded 110 lbf projected to SI,
with no assumed increase in measurement precision.

The native force verdict stays UNKNOWN. Withholding the overlay
receipt, using the wrong role or force linkage, presenting stale lineage
after a gain change, or withholding the source all yielded guided
UNKNOWN. All overall reports stayed blocked. The native EV1 payload was
unchanged in every guided case. These fixture authorizations are
mechanism tests only. No independently authorized or admitted field
installation, full travel geometry, loaded speed or mounting proof
was established.

[Raw cases](corrective-results.json) record 14 public native CLI
runs and eight guided API runs. The guide path also runs planning before
requesting separately scoped test-only approvals. No full suite run.

## Private source replay

The original Pololu snapshots from the shared cloud workspace were
copied into a private mode-0700 cache with mode-0600 files at
`/tmp/ev2-pinned-review.e0jYx16R`. Both hash-match the existing
frozen sources. This path is available only in that selected execution
environment, unless the authorized reviewer already has the originals.
A cross-environment replay remains blocked until those bytes can be
made available privately. No originals are committed.

Fresh HTTPS downloads again differed. Item 4039 returned 56,001 bytes,
SHA-256 `baf3021f7758ef3c2120d619b546b19310ce80c36ab871dbc0e5a2cf1c89577f`.
Item 2312 returned 55,724 bytes, SHA-256
`09949b4c5d7e0f65b03a73e53a905113f2b8b488c0072080fb53da82396115ec`.
These are recorded as rejected exact-byte substitutions. No repin.

In a detached candidate checkout with this evidence folder copied into
its original path and the exact private sources staged:

```sh
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-audit-pdfs \
EV2_REFERENCE_HTML_DIR=/tmp/ev2-pinned-review.e0jYx16R \
  python -B evidence/ev2/reference-design-study/corrective.py
```

The reference study and the original seven-design HOLD stay in force.
Await the expanded candidate's exact pin before any further retest.
