# EV2 Phase 1 catalog runtime

The [catalog contract](CATALOG-CONTRACT.md) pins adapter input at
`ev2.catalog@1`. The runtime reuses the accepted Electronics EV1 software
baseline at `1760429c3bdd69829633ecfed6a98b1c122c6202`. B5 and B6 accept an
optional existing B4 propagation cache. The EV2 report includes the issued B6
report and a lock over the EV1 audit lock, EV2 runtime files and exact pack
digests. A rule PASS never changes the upstream qualification or blocker state.

## Commands

Run from the repository root with the EV2 requirements installed. Pass actual
pilot manifests with repeated `--pack` options. This synthetic discovery smoke
test can run before the pilot packs are integrated:

```sh
ev2=Engineering-Verification/EV2
args=()
for pack in "$ev2"/examples/*.json; do args+=(--pack "$pack"); done
python -B "$ev2/ev2.py" index /tmp/ev2.sqlite "${args[@]}" --allow-synthetic
python -B "$ev2/ev2.py" search /tmp/ev2.sqlite --alias 'Tension d’alimentation' --language fr
python -B "$ev2/ev2.py" search /tmp/ev2.sqlite --text 'input voltage' --kind concepts
```

The SQLite index is replaced atomically. It supports exact pins, alias and
language, kind, scope, facet name/value and tokenized FTS5 suggestions. It is
a discovery artifact. Rule execution loads and validates the supplied pack
bytes and selects candidates from declared graph data. No engineering number
is stored in a SQLite REAL column.

```sh
python -B "$ev2/ev2.py" translate observation.json --pack vocabulary.json \
  --pack variants.json --catalog-source SHA256=manufacturer.pdf --trust trusted-receipts.json
python -B "$ev2/ev2.py" run design.json --pack vocabulary.json --pack variants.json \
  --pack rules.json --source B6_DOC_ID=manufacturer.pdf --overlay reviewed-overlay.json \
  --catalog-source SHA256=rule-source --trust trusted-receipts.json
```

The run command supports `--lock SHA256` to require a specific application
lock. Use `--workflow` and `--result` for the existing B6 operational inputs.
Exit status 1 indicates a blocked design or unresolved translation. Invalid
input returns 2. For Python, put EV2 and EV1 B1–B6 on the import path and use
`index.Catalog`, `translation.translate`, and `runtime.run`.

## Review and binding

- A `translate` observation identifies a source citation, exact source term,
  language, selected numeric cell indices, original unit and exact endpoints.
  It also includes `scope`, `subject`, `scenario`, `context`, and
  `uncertainty` (`enclosed` or `unknown`). Translation requires an exact
  ledger record, verified original bytes, and an independent receipt for
  `translation.observation_pin(term, observation)`. Case-folded aliases only
  produce suggestions. Exact mapping yields canonical rational endpoints and
  preserves the original literals and citation.
- `runtime.record_receipt` returns the digest of the versioned rule or
  dependency and its review metadata, excluding the digest field. Reviewers
  should use the exact normalized imported record. Execution requires
  `review.state = reviewed`, the matching digest in `review.receipt_sha256`,
  independently provisioned trust for that digest, and verified source bytes.
  Candidate or synthetic rules cannot issue PASS. Soft groups require an
  independent review of the exact candidate group and catalog semantic pin.
  Same-scope distinct thresholds remain separate records.
- The overlay reviewed on an exact EV1 lock and EV2 engine/catalog revision
  carries optional `classifications`, `policies` and `bindings` arrays.
  Classifications identify `scope` and existing scenario-active `subject`,
  with reviewed complete `classes` or `roles`, and exact condition labels.
  One condition declared on every input is treated as an applicability guard.
  Other conditions are enforced for their input. Each binding declares
  `scope`, `subject`, `role`, `concept`, `value` (B3 value ID),
  `context` and `origin`. A `source_fact` includes `property` and its
  `observation`. The translation must match the admitted B1 fact's source
  hash, URI, revision, locator and propagated interval. A `reviewed_derived`
  binding specifies `lineage_sha256` from `runtime.lineage_pin`, covering
  transitive producer inputs, guards, exact bounds and evidence. Variant
  matching requires exact part and variant identity plus a shared pinned
  source document. Multiple candidates and mismatched lineage stay unresolved.
- `runtime.overlay_receipt` binds the reviewed overlay to the exact upstream
  audit lock, catalog semantic digest and engine digest. The trust file is
  an independently controlled array of authorized digests. A manifest,
  observation, or overlay cannot authorize its own contents. Receipt digests
  identify review subjects. The independent approver supplies authorization
  outside the runtime. A trusted Python caller has the same responsibility.
- To extend a design, declare the new relation and its input/output IDs through
  B3/B6, with its exact standard adapter and unchanged B2 physical incidence.
  An EV2 dependency template validates the selected relation's exact revision,
  operator, declared directions, bound graph IDs and output producer. A
  template cannot create physical wiring. Features beyond the available
  B3 definitions, B4 operators or scoped bindings stay unresolved. EV1
  operational dispositions remain in the upstream report. EV2 raw results
  are retained and have no direct waiver path in this implementation.

## Scoped verification

```sh
ev2=Engineering-Verification/EV2
python -B -m unittest discover -s "$ev2/tests" -v
python -B evidence/ev1/datasheets/fetch_datasheets.py --output-dir /tmp/ev2-pdfs
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-pdfs python -B "$ev2/tests/source_replay.py" -v
PYTHONDONTWRITEBYTECODE=1 python Engineering-Verification/EV1/run_contract_tests.py B5
PYTHONDONTWRITEBYTECODE=1 python Engineering-Verification/EV1/run_contract_tests.py B6 --pattern test_b6.py
```

Observed 12 EV2 unit methods, 3 pinned-source replay methods, 49 B5 methods,
and 16 scoped B6 methods passing. The source replay directly exercised all
four PR #7 literal-pass semantic defects against the original pinned PDFs.
All six test-drive designs matched the reviewed test-only input envelope
expectation, rejected the 100 V poison input, rejected stale lineage or missing
source bytes, and matched cold and B4-cached reports. An explicit B3 extension
was exercised through the EV2 CLI and a crossed-role poison was rejected.
The originals are privately staged. The two flagged PDFs were excluded.

## Pre-admission pilot sweep

The integrated component and power heads are
`f6e0136ac0ad6afdc86ebed6439c40e2ea1ff9f5` and
`567d2aacce4d245454814a4065284dedd561ceb6`. Their final revisions
preserve the acquisition and cross-review artifacts and correct the DDR-30
efficiency and fitcalc table locators. Replay the supplied projections and
the existing six-model applicability reports:

```sh
python -B "$ev2/tests/pilot_predicates.py" > /tmp/ev2-pilot-predicates.json
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-pdfs python -B "$ev2/tests/pilot_replay.py" \
  "$ev2"/pilot/*/packs/*.json --report /tmp/ev2-pilot-sweep.json
```

Integrated semantic digest
`b50bb9aef76e1a7c544a4a67dfe0c47da5e96eb1bce1a1a3bb5ea49680543`.
The sweep found 26 distinct rule candidates, zero exact duplicates, and 52
unresolved observed terms. Of the source expressions inventoried for rule
packs, 49 were rejected or deferred with trace records. The candidate count
is below the 30–60 pilot target because the selected exact-source corpus
provided 26 defensible executable projections. Acquisition scope and open
evidence obligations limit how many can be admitted. Across the six models, the test-only forward-rail
classification yielded 36 applicable, 162 inapplicable and 650 unresolved
candidate instances. All 72 preview bindings for applicable candidates were
missing. The candidates issued zero PASS outcomes. Cold and B4-cached runs
matched. These results show where independently reviewed classifications,
evidence and operand lineage are needed. A supplied class or condition in
this synthetic sweep carries no hardware or checkpoint approval.

The source-worker suites passed 4 component and 6 power methods at their
pinned EDG and fitcalc revisions. Reimport reproduced the committed bytes.
The separate runtime predicate replay uses the two workers' frozen labels
for 26 gold, 26 poison, 26 boundary and 26 missing cases. It observed 51
PASS, 27 FAIL and 26 UNKNOWN numeric predicate outcomes, including strict
priority equality rejection. These outcomes exercise the exact comparator
and numeric-domain checks after hypothetical binding. They carry no
runtime admission or design applicability. The six-model replay above is
the actual pre-admission applicability and binding run.

The reverse links also require a trusted per-net `reverse_flow` in the
classification overlay. An active declaration inventories each incident
port as driving, absorbing or inactive and names exactly one reverse
driver, the declared forward source as absorber, and the driver's
scenario-active voltage value and reviewed lineage digest. The reverse-role
bindings must attach to those ports. Missing or mismatched incidence,
driving state or lineage leaves applicability unresolved. The DC power
overstress check verifies nonnegative demand and strictly positive lower
rating bound in addition to reviewed matching thermal and mounting context.

The component ground-reference comparator is distinct from forward rail
supply-window containment. Analog and digital aggregate current each have
different signed role and link semantics from steady-state power rail demand.
EDG's series-resistor check compares modeled dissipated power and a modeled
rating envelope on a series resistor. fitcalc's hard stress check compares a
nonnegative DC stress magnitude with an applicable positive rated power at
local mounting and thermal conditions. Their shared dimension is insufficient
for deduplication. The exact-scope decision preserves all these distinctions.

For the independent gate, start at the exact integrated PR head. Reproduce
the two source-worker suites using the commands in their pilot READMEs, then
the runtime predicates, six-model applicability sweep and source replay.
Freeze independent applicability and binding expectations before examining the
per-candidate report. Critical paths are `translation.translate`,
`index.semantic_rule`, `runtime._reverse_flow`, `runtime._bind`,
`runtime._admission`, `runtime.compare_bound_intervals`, and the additive
B5/B6 cache path. Check wrong or missing source and conditions, stale lineage,
wrong port and dual drivers, negative demand, zero rating, and equality.
Eligibility, classifications, term mappings and lineage still require
independent review before promotion. The Phase 1 checkpoint owns the full
accumulated suite. EV2 recomputes selectors and reports on each run.
Incremental execution uses B4's existing memoization boundary.
