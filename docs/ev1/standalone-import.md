# EV1 standalone import for lead review

Engine, worker tests and selected contracts come from worker revision `259e3ea9f973c22b7f5833473710c4e509c3e067` (source PR #187). The worker combines accepted B5 merge `b8ee6199b87c3023dbe477ac27efa8b91bed4f64` with B6 and a small report-and-trace bridge. The independent test and entire B6 audit directory come from audit revision `618f4913eb5530294cf7e84cc0dc308fc22b4734` (source PR #188). The audit branch retains the earlier worker base. The export applies the independent additions only, preserving the exact repaired worker files. The final audit notes recommend scoped acceptance for lead review.

[File inventory](standalone-inventory.json) records source paths, source revisions and the two SHA-256 values for each transferred file. Engine, tests, audit oracles and audit scripts are byte-identical. The generic graph contract drops a reference to an excluded internal planning file. The runner is byte-identical to the source and requires B1–B6 plus both historical offline suites at the formal checkpoint. Synthetic fixture identifiers remain stable for exact test replay. All transfers are selected blobs copied into a destination-native commit. Source Git objects and history, real project requirements, project assets, CAD, BOMs, external simulator execution code, launch and checkpoint planning, held-out fixture drafts, and vendor PDFs are outside the allowlist.

## Dependencies and publication

The destination MIT license covers the authorized original framework and authored tests/docs. Source authorship metadata across EV1 was checked against the founder's account names. Python is a separately installed PSF-licensed runtime. PyYAML 6.0.3 is the only pinned dependency, used for YAML and its tests. Installed metadata and the included dependency license identify MIT and no declared transitive dependencies. Third-party distributions are installed separately. No executable third-party asset, vendor document, or protected model binary is included. Fixture facts and public document links have no hardware qualification claim. The import review checked the staged paths and text for credentials, private locations, and project-specific content. Publication of files outside the allowlist requires separate review.

## Source replay

[Historical source pins](../../evidence/ev1/historical-source-pins.json) preserve independently identified public URLs, revisions, sizes and hashes. The existing ten-document manifest and downloader remain in place. For B6, retrieve the public URL for each of `drv8876`, `tps54302`, `ina226`, `drv8876evm`, and `tps54302evm` from the historical inventory. Keep each as `<id>.pdf` in a private directory outside this checkout. Verify its exact SHA-256 and byte count against the manifest before replay. Do not replace a mismatching revision. The current ADS1115 download differs from its historical hash. B6 uses the previously authenticated INA226 instead for the numerical sensing replay.

```sh
export EV1_B6_PDF_DIR=/private/pinned-ev1-pdfs
export EV1_B6_AUDIT_PDF_DIR="$EV1_B6_PDF_DIR"
export PYTHONDONTWRITEBYTECODE=1
env -u PYTHONPATH python -I Engineering-Verification/EV1/run_contract_tests.py B6
env -u PYTHONPATH python Engineering-Verification/EV1/B6/audit/check_replay_mutations.py
```

The full accumulated suite and checkpoint studies are reserved for formal review. Source locator interpretation, model fidelity at scale, and real hardware behavior remain unverified.

## Import verification

A fresh local clone of the destination branch passed the commands above with Python 3.12.14, PyYAML 6.0.3, and both PDF environment variables pointing to `/tmp/b6-pdfs`. B6 passed **25/25** methods without skips, including nine worker source replays and four independent chip/EVM cases. The replay mutation check detected **5/5** mutations on three passing controls. All five PDFs matched the historical pins. Local imports of the seven engine modules resolved within the new checkout. Running `env -u PYTHONPATH python Engineering-Verification/EV1/B6/cli.py --help` succeeded. Direct script invocation with Python `-I` failed because isolated mode removes the script directory from the module search path. The runner itself passed with `-I`, and its CLI tests invoked all five public verbs in fresh subprocesses.

Contract documentation also has trailing whitespace removed. The existing ten-pin manifest and downloader were verified byte-identical to destination main. No accumulated suite was run.

## Historical offline regressions

The standalone checkout retains both historical suites with unchanged tests and expected outcomes. The six imported files are two unittest modules, their two helpers, and the containment corpus of synthetic operating demands and independently transcribed public rating facts. The launch helper retains its parser, netlist text builder and ideal passive fixtures. The unused external simulator wrapper and command-line driver were removed. No external binary, actual device model, captured simulator output, vendor PDF or Atopile source is needed. Historical code and fixture authorship was checked under the same founder-authorized MIT publication scope.

From `Engineering-Verification/EV1`, run just these suites through the normal runner's discovery and subprocess path:

```sh
env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 python - <<'PY'
from run_contract_tests import ROOT, run_suite
for name in ('reuse_probe', 'phase_b_launch'):
    directory = ROOT / 'phase-b-reuse' / name
    if run_suite(directory, [directory], 'test*.py'):
        raise SystemExit(1)
PY
```

Observed **3/3** containment methods (including all 62 checks across 28 synthetic models) and **3/3** parser/netlist methods. Both suites exited 0. All required historical methods transferred. The full checkpoint and actual EDA execution were outside this run.
