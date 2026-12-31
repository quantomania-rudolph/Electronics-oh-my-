# B6 worker handoff

Implementation for #142 on `engineering/ev1-b6-worker`, based on accepted B5 merge `b8ee6199b87c3023dbe477ac27efa8b91bed4f64`. Worker verification is complete. Independent B6 audit and lead acceptance are pending.

The CLI uses B1 registry, B2 topology, B3 dependency validation and plan, B4 exact propagation, and B5 authored checks and workflow. B5 gained a companion that returns the same issued report with its exact B4 trace, allowing B6's custom callable to execute once. The original B5 entry point and report digest remain intact. The runner requires a nonempty suite for every stage B1–B6 at the formal checkpoint. See the executable interface and lock/result/workflow contracts in [README.md](README.md).

## Verification record

Commands from the repository root. Python 3.12.14, PyYAML 6.0.3. The private source directory contained the three verified original PDFs below.

```sh
PYTHONDONTWRITEBYTECODE=1 python Engineering-Verification/EV1/run_contract_tests.py B6 --pattern 'test_b6.py'
PYTHONDONTWRITEBYTECODE=1 python Engineering-Verification/EV1/run_contract_tests.py B6 --pattern 'test_source_replay.py'
PYTHONDONTWRITEBYTECODE=1 EV1_B6_PDF_DIR=/tmp/b6-pdfs python Engineering-Verification/EV1/run_contract_tests.py B6 --pattern 'test_source_replay.py'
PYTHONDONTWRITEBYTECODE=1 python Engineering-Verification/EV1/run_contract_tests.py B5 --pattern 'test_worker_operations.py'
PYTHONDONTWRITEBYTECODE=1 python Engineering-Verification/EV1/run_contract_tests.py B6 --pattern 'no_required_test_*.py'
PYTHONDONTWRITEBYTECODE=1 EV1_B6_PDF_DIR=/tmp/b6-pdfs python Engineering-Verification/EV1/run_contract_tests.py B6
git diff --check
```

- Final focused B6 contract run passed 15/15. It includes all five CLI verbs, separate cold processes and hash seeds, malformed and duplicate interchange, stale locks, versioned adapter selection, single custom execution, numerical fan-in/out, blocked propagation, unsupported feedback, source trace and file-pin failures, result/model/input pin failures, stale conditions and design identity, request replay and forged-report rejection.
- Focused source replay with the PDF directory passed 1/1 with nine CLI cases. Early development exposed a lazy B5 request-spec iterator in the B6 output. Materializing it before serialization corrected the failure. The first focused contract run also had one test error due to an extra assumed nesting level for the B5 disposition map. The expectation now matches the existing B5 API, and the subsequent replay test exercises a real request event and due time.
- Focused B5 workflow regression passed 13/13 after the companion API change. The deliberately empty B6 pattern returned exit 1, with “No tests discovered” and underlying suite status 2. No full accumulated run was performed.
- Final changed-stage B6 suite passed **16/16 methods**, 8.462 seconds, exit 0. The source replay contributed nine source-backed CLI cases across three representative slices. The three nominal cases produced raw PASS for the named rating, the three adverse cases produced raw FAIL, and the three derived-demand cases produced raw UNKNOWN. The modeled topology still blocks the overall gate. These are three authored designs, each replayed with two variants. No required worker test was removed or skipped.
- B6 authored runtime is 542 physical lines and 424 logical lines, with the latter counted by Python tokenizer NEWLINE tokens. Tests and executable fixture builders are 499 physical and 369 logical lines, including 128 physical and 76 logical fixture-builder lines. The one test-only custom callable is two lines. The B5 bridge changes eight lines added and one removed. Runner changes add eleven and remove five.

## Source and assumption boundary

| Sector | Pinned source and exact named rating | Authored nominal / adverse |
|---|---|---|
| Motion | DRV8876PWPR SLVSDS7B §6.3 p4 VM, 4.5–37 V. SHA-256 `0e7682bd43a3366f7de81c7bec3e1ce719d88e2fd9b6396997873fd25ecb591a` | 24 V / 40 V |
| Conversion/power | TPS54302DDCR SLVSDG6C §5.3 p4 VIN, 4.5–28 V. SHA-256 `d81679ba6ba0a366e372ff8184c4e4b6c20383bdad41c90d636b75d097ae51b8` | 12 V / 30 V |
| Sensing/control | INA226AIDGSR SBOS547C §5.5 p6 operating supply range, 2.7–5.5 V at stated table conditions. SHA-256 `d47ac326aebaaa45c5502c2a1000c8441e37808e8d3a0c961f8349827e705dcb` | 3.3 V / 6 V |

The original PDFs were obtained from the manufacturer URLs in the pre-existing checkpoint inventory and compared to the exact recorded hashes. Store the files locally as `drv8876.pdf`, `tps54302.pdf` and `ina226.pdf` for the command above. These documents are not redistributed. The accepted ADS1115 fixture remains unchanged. Its current download differs from the historic SHA-256, so the ADS1115 is exercised only in the source-backed structural fan-in/out plan and the sensing numerical replay uses the already-pinned INA226 seed. All rail/connectivity/load math, scope assertions and fixture review attestations are synthetic. These checks do not establish continuous current, analog-input ratings, conversion efficiency, PCB behavior or hardware qualification.

## Next gate

Advance to independent B6 audit at this PR head. Keep the full accumulated suite and checkpoint fixture workers for the formal checkpoint. Review especially the byte/source trust boundary in `_source_states`, exact input identity and stale-result rejection, B5's in-process report admission, and adapter/workflow binding semantics. The strongest counterexample to expanding this interface immediately is a syntactically correct result and byte-verified source with an incorrect interpretation of the locator or test conditions. B6 cannot establish the accuracy of that interpretation. Keep external data advisory and derived demands exploratory pending a reviewed proof and admission contract. Runtime sandboxing and performance at formal checkpoint scale were not verified.

## P1 replay option repair

Audit PR #188 at `df3d1d9193a5c391be9ced8b6d2cce59da12e2c1` found that explicit JSON null lock and workflow files silently disabled replay validation. The CLI now forwards only options the caller supplies. The API distinguishes omitted replay parameters from explicit values and requires an object when the caller supplies either replay parameter. Callers that previously used explicit `None` to omit an option now omit the keyword. A malformed replay option exits 2 before B5 issuance. A stale object lock still returns `AUDIT_LOCK_MISMATCH`.

From the worker checkout:

```sh
export PYTHONDONTWRITEBYTECODE=1 EV1_B6_PDF_DIR=/tmp/b6-pdfs
python Engineering-Verification/EV1/run_contract_tests.py B6 --pattern test_b6.py
python Engineering-Verification/EV1/run_contract_tests.py B6
git worktree add --detach /tmp/b6-replay-audit df3d1d9193a5c391be9ced8b6d2cce59da12e2c1
git diff --binary | git -C /tmp/b6-replay-audit apply
```

In the temporary audit worktree with the repair applied:

```sh
export PYTHONDONTWRITEBYTECODE=1 EV1_B6_PDF_DIR=/tmp/b6-pdfs EV1_B6_AUDIT_PDF_DIR=/tmp/b6-pdfs
git diff --exit-code -- Engineering-Verification/EV1/B6/audit Engineering-Verification/EV1/B6/tests/test_independent_boundary.py
python Engineering-Verification/EV1/run_contract_tests.py B6 --pattern test_independent_boundary.py
python Engineering-Verification/EV1/run_contract_tests.py B6
```

Worker focused **16/16**, worker B6 **17/17**, audit focused **8/8** including both preserved null subtests, and combined B6 **25/25**, with all five pinned PDFs present and verified. All four commands exited 0. The auditor's tests and labels were byte-identical to the audit checkout. The cumulative suite remains pending. PR #187 is open for independent rerun and lead acceptance.
