# EV1 Phase B Assignment A handoff

Preparation only. Freeze 1 contains six original bench-model families, 12 labeled base cases and 16 scenario observations planned. All 12 cases refer to a verified manufacturer voltage row. The two structurally rejected poisons stop before applying their row, so 10 cases plan a live B5 evaluation. The A1 carrier diagnostic is supplementary. The motion, control, distribution, logic and protection interfaces are authored approximations. No assembly or hardware qualification is claimed.

Electronics launch `f5b20f364c1ec4ba862b74d23ff90ca6bfa62709` and acquisition pin `7e114d92b943cd68f8829a664489fb7479ee9066`. Roofing-robot integration HEAD and accepted B5 merge are `b8ee6199b87c3023dbe477ac27efa8b91bed4f64` (PR #173). There is no B6 directory, handoff or gate report at that SHA. The separately launched B6 has no confirmed accepted SHA. Issue #142 is a tracker, not gate evidence.

## Evidence and execution record

- The pinned fetch script listed 10 rows and verified 8 of 8 default downloads in the private cache. It skipped ACS724 and MF-R110 as flagged. There were 0 default failures and no flagged opt-in. Separately downloaded the historical TPS25947 original and matched its pinned 5,316,794 bytes and SHA-256. The other historical pins were not acquired for these fixtures.
- `sources.json` preserves measured bytes and digests and the revision pins and locators. Used Poppler 25.03.0 for passive offline text extraction through the workspace sandbox and an additional seccomp filter blocking network socket calls. Bubblewrap was unavailable because the environment could not write the user namespace mapping. PDF contents, temporary extraction code and engine code are excluded from this PR. No antivirus scan.
- Carrier ratings for Pololu 4039, 2879 and 1212 remain unbound. A1 carries an explicit missing carrier check in poison. A6 records the unbound MF-R110 request and uses the separately verified TPS259470LRPWR alternative. Other excluded ratings and conditions are recorded in the case manifests.
- `prepare.py` emits independent B1 registry records, B2 typed component incidence, B3 scoped relation and guard records, versioned B4 preset declarations and B5 check/coverage packs. It uses the upstream registry digest API to bind synthetic fixture admissions. No custom numerical relation code was added.
- `A1.json` through `A6.json` contain the case inputs and manual expected outcomes. `freeze.json` binds all six manifests, the acquisition record and both Python sources. Expected outputs use exact rational strings. The topology declarations are provisional, so even the narrow input PASS cases expect a BLOCKED design gate. The B5 check uses the authored voltage requirement. Separately propagated values are trace observations and are not used as B5-approved demand.
- Ran one static fixture integrity check, two Python AST syntax checks and the Git whitespace check. Executed 0 engine cases, 0 B6 round trips and 0 cumulative tests. Actual engine observations and mutation results are pending. Reviewed override is absent.

| Family | Gold raw expectation | Poison raw expectation |
|---|---|---|
| A1 | PASS for 24 V bare IC | Bare IC PASS with carrier UNKNOWN / MISSING_BINDING |
| A2 | PASS and distinct 0.75 A and 0.5 A phase observations | B2 rejects missing return |
| A3 | PASS for 12 V; driver relation inactive in auxiliary-only mode | Raw voltage PASS, drive relation unknown and required drive observation absent |
| A4 | PASS for 24 V with the recommended window | UNKNOWN / LIMIT_SEMANTICS_MISMATCH when the stress row substitutes for the recommended row |
| A5 | PASS for 24 V in each mode; full 4 A feeder budget | B2 rejects the disconnected backup source |
| A6 | PASS for 12 V TPS259470L; combined branch demand 0.30 A | FAIL for 24 V above the 23 V recommended input maximum |

## Auditor entry points

Static reproduction from Electronics-oh-my- root:

```sh
python3 validation/ev1/phase-b/motion-protection/run_checkpoint.py --static-only
```

After independent acceptance supplies the exact B6 SHA and gate artifacts, the scoped B1–B5 observation command is:

```sh
python3 validation/ev1/phase-b/motion-protection/run_checkpoint.py \
  --b1-b5-only --engine /path/to/Roofing-robot --accepted-b6-sha "$ACCEPTED_B6_SHA" \
  > /tmp/ev1-assignment-a-b1-b5.jsonl
```

B6 locks, version handling, interchange and its CLI remain blocked. The manifest interchange descriptors identify the prepared payloads for that binding. Review the actual B6 handoff and bind those inputs to its real entry point before recording interchange results. The scoped runner requires a clean exact engine checkout and the B6 handoff and gate files. The auditor must independently verify B6 acceptance. The cumulative run belongs to the overseer after both fixture handoffs and independent audit.
