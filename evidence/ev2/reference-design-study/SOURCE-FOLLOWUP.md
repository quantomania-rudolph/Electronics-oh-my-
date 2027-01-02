# Independent exact-source replay follow-up — HOLD

Implementation stays at PR #15
`9c2f998edad84761eb5de36dd16dea7b5ca8630d`. Original evidence,
including the mismatch, error and skip records, remains intact.

The recovered same-account private archive matched SHA-256
`ab6ad5cd671985529a1cc103fc8bdcf2950d8fbe59b6fdc338b74c080025b25a`.
Its embedded manifest matches the exact checked-out manifest structurally.
Each of seven expected Pololu members matches the committed byte count
and SHA-256. This resolves the previous access issue using original
snapshots. No vendor originals or transfer details are committed. No
repin or substitution was made.

- Previously blocked expansion `test_rebuild_and_pin_poison` passed.
  The exact source and pinned Modern Robotics/EDG inputs rebuilt the
  committed packs byte for byte. The existing corrupted-PDF control
  rejected mismatched bytes.
- The previously skipped B6 `test_pinned_chip_board_and_stress_controls`
  passed when run alone with `EV1_B6_AUDIT_PDF_DIR`. All three required
  TI PDF hashes matched. This is a scoped follow-up to the original
  skipped run, which remains recorded.
- 16 exact-source guided trials across five previously withheld expansion
  pins returned six PASS, five FAIL and five UNKNOWN as expected. The
  exact 4039 bench input passed at 24 V and failed at 49 V. The 2312
  dynamic-force screen passed at 200 N and 485 N and failed at 520 N.
  The 485 N case still exceeds the independent 480 N study ceiling.
  Travel passed at 0.25 m and failed at 0.31 m. At 61/244 the duty
  fraction passes and continuous on-time fails. At 60/200 on-time
  passes and the fraction fails. Each omitted demand abstained.
  Zero false-safe outcomes across the ten FAIL/UNKNOWN controls.
  The native B6 payload was identical to guided upstream for every
  case and overall qualification remained blocked. These are temporary
  test-only receipts and conditions, with no production admission.
  [Raw outcomes](source-followup-results.json)

**Separate acceptance gap.** The critical reviewer found that editing
a numeric projection can still pass source-anchor verification with
unchanged original document bytes. Exact-byte replay and the corrupted
source test do not independently verify each extracted numeric bound
against its cited source context. This remains an open control gap.
The frozen 60/83 eligible result and original gate HOLD are unchanged.
No already-green accumulated suites were rerun.

## Scoped reproduction

Use the same detached implementation checkout and private cache
layout as the expanded report. Verify the archive SHA-256 and verify
each ZIP member's size/hash against the committed
`pilot/expansion/sources.json` before installing the seven files.
Stage Modern Robotics code and license at the previously documented
exact revision and digest. Copy this evidence directory and its
existing sibling into the checkout before invoking the fixture.

```sh
ev2=Engineering-Verification/EV2
export EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-audit-pdfs
export EV2_REFERENCE_HTML_DIR=/tmp/ev2-reference-sources
export EV2_EXPANSION_PDF_DIR=/tmp/ev2-expanded-private
export EV2_EDG_CHECKOUT=/tmp/ev2-audit-edg
(cd "$ev2/pilot/expansion" && python -B -m unittest -v test_expansion.ExpansionTest.test_rebuild_and_pin_poison)
python -B evidence/ev2/reference-design-study/source_followup.py
EV1_B6_AUDIT_PDF_DIR=/path/to/hash-verified-TI-PDF-directory PYTHONPATH="$ev2/tests" \
  python -B -c 'import source_replay, unittest; unittest.main(module="test_independent_boundary",argv=["test_independent_boundary","IndependentBoundary.test_pinned_chip_board_and_stress_controls","-v"])'
```
