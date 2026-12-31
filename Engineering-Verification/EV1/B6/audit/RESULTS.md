# Independent B6 audit

**Disposition: hold scoped B6 acceptance.** Worker PR #187 was open at `5b0df4d3f9b72679b69978b61e312cdd409800f2`, based on accepted B5 `b8ee6199b87c3023dbe477ac27efa8b91bed4f64`. Audit PR #188 targets the worker branch. Production files are outside the audit diff.

Read the launch instructions, engineering contract, stage map, B6 plan, graph and extension contracts, B1–B5 handoffs, B5 acceptance, study register, review protocol, issue #142 and evidence handling instructions. Used pinned upstream B1 registry, B2 component graph, B3 dependency graph, B4 propagation/adapters and B5 checks/operations APIs. The public B6 README at the worker SHA was the only B6 content inspected before freezing the independent outcomes. The original freeze is commit `8491ad0895e2442c13ccc40565ef8b05c5ff8d5d`. Results were compared to those outcomes and to independent canonical JSON and SHA-256 computations.

## P1 replay integrity blocker

Given a structurally valid design, write `null` into a JSON file. Run the normal report entry point twice, once with `--lock null.json` and once with `--workflow null.json`. Both options require records. Expected for each is CLI exit 2 and a structured error. Each actually returns exit 1 and the normal blocked report with an issued B5 result on the source-free identity fixture. The CLI reads both files as Python `None` and the API treats `None` as option omission, skipping the requested replay boundary. Valid lock and changed-design stale lock controls pass. A genuine workflow with synthetic reviewer and overseer records returned APPROVED for the current raw check digest and STALE for the changed digest, with raw report and blockers preserved.

The strongest argument for a lower severity is that the observed report stays blocked, an incorrect object lock is rejected, and ignoring the null review cannot turn a raw failure into a verified result. The explicit lock option promises identity validation, and this omission occurs before evaluation regardless of the design. A malformed file can silently remove the caller's replay constraint. Hold this gate until the worker validates top-level object shape for supplied options and both regressions pass. The audit leaves both failures live for rerun.

## Reproduction and observed outcomes

From repository root, using Python 3.12.14 and PyYAML 6.0.3:

```sh
export PYTHONDONTWRITEBYTECODE=1
export EV1_B6_PDF_DIR=/tmp/b6-auditor-pdfs
export EV1_B6_AUDIT_PDF_DIR="$EV1_B6_PDF_DIR"
python Engineering-Verification/EV1/run_contract_tests.py B6 --pattern test_independent_boundary.py
python Engineering-Verification/EV1/run_contract_tests.py B6
python Engineering-Verification/EV1/run_contract_tests.py B5 --pattern test_worker_operations.py
python Engineering-Verification/EV1/B6/audit/check_mutations.py
git diff --check
```

The exact worker stage passed 16/16 methods, including nine positive/adverse/derived source replays across motion, conversion and sensing. The B5 bridge regression passed 13/13. The independent focused suite passed seven of eight methods, with two failing options in the one null replay method. The combined B6 changed-stage suite passed 23/24 methods with those same two failing subtests. The source-backed independent method also covered four chip/EVM voltage cases plus two operational disposition cases. The suite exercised the actual cold CLI, keeping canonical output, report digest, raw check state and gate separate.

The worker adapter, fan-in/fan-out, unsupported feedback and forged-report methods ran as controls. The independent adapter method also verifies that a registered callable is accepted only at its matching digest. Results with correct file pins but independently wrong model, input or request identity or old evidence revision never became complete. Missing bytes suppressed both B5 and trace. Report hashes were recomputed independently, and replacing trace values changed the resulting digest.

The final isolated mutation run detected 17/17 mutations by assertion failures across nine passing controls. The initial run detected 15/17 by assertion. The custom digest removal survived the worker test because its negative control omitted the callable altogether. An independent present-callable/wrong-digest control detected it. The initial trace removal produced a test error. The refined trace corruption kept the output shape and produced an assertion failure against the exact fan-in/fan-out results. No production source was modified in the checkout.

## Pinned evidence and limits

For worker replays, place the exact DRV8876 SLVSDS7B, TPS54302 SLVSDG6C and INA226 SBOS547C files at `drv8876.pdf`, `tps54302.pdf` and `ina226.pdf`. For independent controls also place the exact DRV8876EVM SLVUBG7C and TPS54302EVM-716 SLVUAP9B guides in the same directory with `.pdf` extensions. TI direct links are in the B6 worker handoff and B4 fixture guide inventory. All five digests matched the accepted fixture pins. The currently served ADS1115 bytes differed from its historical digest. The independent chip cases used a one-source bundle with the original TPS54302 authority rather than repinning the ADS1115 or bypassing source verification. The B6 three-sector replay used INA226 for sensing. The EVM window is 8–28 V, the IC recommended window 4.5–28 V, and its separate stress window −0.3–30 V. Authored topology, demands and review records are synthetic. No manufacturer PDF is included.

Registry, topology, dependency and typed propagation, evidence and provenance, trace integrity, workflows, and positive/negative test coverage were exercised at the scoped B6 boundary. Applicability and accuracy of a reader's interpretation of an external locator, true model performance, scale limits at checkpoint size and hardware behavior remain unverified. The formal accumulated B1–B6 suite and checkpoint fixture studies were outside this audit.

## Independent repair retest

**Recommendation: accept scoped B6 at worker head `259e3ea9f973c22b7f5833473710c4e509c3e067` for lead review.** GitHub and the detached worktree both resolved PR #187 to this commit. The P1 above is historical and was reproduced on the preceding worker head. The repair's diff adds one worker test and removes or alters no existing worker tests. The original independent test and oracle were copied byte-for-byte from audit head `df3d1d9193a5c391be9ced8b6d2cce59da12e2c1` (blobs `1f6c25e3238bca067bc7556ccc1be1b7eff91671` and `6727f8c1e180f92e9e6da1a25d2cb7bb6935de75`, respectively).

In a detached checkout at the exact repair commit, overlay only this PR's B6 audit directory and independent test file. With the same five pinned PDFs and exports above, run:

```sh
python Engineering-Verification/EV1/run_contract_tests.py B6 --pattern test_independent_boundary.py
python Engineering-Verification/EV1/run_contract_tests.py B6
python Engineering-Verification/EV1/B6/audit/check_replay_mutations.py
```

Observed independent focused **8/8** and combined changed-stage **25/25**, both exit 0. Both preserved CLI null cases now exit 2. The combined run includes the worker's API regression, nine worker source replays, and four independent chip/EVM cases with two disposition controls. A separate direct API probe exercised both `run` and `report`: **16/16** non-record inputs (null, false, empty list and empty string for each replay option through both entry points) gave localized shape errors. Three positive controls passed: omission, a matching replay lock, and a valid workflow preserving the B5 report. The replay mutation runner detected **5/5** injected regressions through three passing controls. This exercise restored silent null omission independently at each CLI option and each API option, and disabled stale-lock rejection. Every mutation failed at the intended assertion.

The repair distinguishes omitted keywords from supplied values before B5 execution. A CLI file containing null now reaches the API as an explicit value. Correct lock objects and valid workflow records retain their replay behavior. Python callers previously passing `None` to mean omission must now omit the keyword, as documented in the worker handoff. There are no remaining scoped blockers from this retest. The earlier source interpretation, scale and hardware limitations still apply. Formal accumulated tests and checkpoint fixture studies remain outside this retest.
