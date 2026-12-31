# EV2 Phase 1 catalog import contract

Version `ev2.catalog@1` is the pilot adapter interface. Electronics EV1 integration
baseline is `1760429c3bdd69829633ecfed6a98b1c122c6202` (merged PR #10).
PR #7 head `b09e07fee43b1ff701873e130d93c3c89def2958` is in its ancestry.
Its six test-drive models contain explicitly synthetic design and review assumptions.
Their source-row evidence is exploratory. See [Issue #8](https://github.com/quantomania-rudolph/Electronics-oh-my-/issues/8)
and the [test-drive README](../../evidence/ev1/test-drive/README.md).

## Run

From repository root with Python 3.11 or newer:

```sh
python -m pip install -r Engineering-Verification/EV2/requirements.txt
python Engineering-Verification/EV2/catalog.py validate --allow-synthetic Engineering-Verification/EV2/examples/*.json
python Engineering-Verification/EV2/catalog.py import --allow-synthetic Engineering-Verification/EV2/examples/*.json
python -m unittest discover -s Engineering-Verification/EV2/tests -v
```

The [JSON Schema](../../Engineering-Verification/EV2/catalog.schema.json) specifies
the complete payload. The four [example packs](../../Engineering-Verification/EV2/examples)
are a working bundle with references between libraries, a multilingual term, exact
literal bounds and a rejected import candidate. Their source digests are for synthetic
strings of the form `synthetic EV2 contract example: <native_id>\n`. Submit actual
adapter output without `--allow-synthetic`. The command exits 2 on invalid input.

`load_pack(blob: bytes) -> dict` validates one UTF-8 pack locally.
`import_packs(blobs: Iterable[bytes], *, allow_synthetic=False) -> dict` validates
the bundle, including exact type/reference compatibility and candidate dispositions.
It returns pack pins, source-file SHA-256 digests, per-pack counts, and a semantic
bundle digest. All version 1 arrays are unordered. The semantic digest ignores
JSON formatting and array order, and includes manifest provenance and decision
records. Preserve exact file digests separately for locks. Limit each pack to 4 MiB.
Use `Engineering-Verification/EV2` on the Python import path when importing the API.

## Frozen constraints for pilot adapters

- Each pack declares one library. Use vocabulary packs for canonical concepts and
  observed term dispositions, component packs for invariants and optional named
  policies, dependency packs for declared B3 relationship templates, and variant
  packs for exact manufacturer part/condition profiles. Include all referenced
  packs in a validation invocation. Pins are opaque stable identifiers plus a positive
  revision, such as `EOM-R-200001@1`. Use new revisions for changes to published
  record semantics. References use the full pin.
- Every source citation carries upstream URI, exact revision, SHA-256, locator,
  native candidate ID, license and acquisition method. Trace every observed import
  candidate with `accepted`, `rejected`, `duplicate` or `quarantined` and an
  explanation. A rejection has no target. Accepted and quarantined traces point to
  a local record with that same source citation. A duplicate points to its exact
  pinned target and retains its own trace. Trace acceptance means inclusion in
  the pack. Runtime admission additionally requires evidence and review verification.
  Use `candidate` for proposed rules and dependencies. A claimed `reviewed` record
  must carry a reviewer and receipt digest, which this importer treats as declared metadata.
- Keep original tokens, language, source unit, source locator and candidate concept
  pins in the term ledger. `mapped` requires one concept, explicit context and a
  reviewer. `ambiguous` lists multiple candidate concepts. `unknown` retains the
  observed token and reason with no mapping. `out_of_scope` additionally requires a
  reviewer. Aliases seed discovery. The binder must still establish compatibility
  with the exact scope, subject, scenario, dimension, rating, time basis, variant,
  and conditions. Supply `conditions` as exact named requirements over reviewed,
  canonical context labels. Missing required context must produce UNKNOWN.
- Bindings name exact concept pins, scope, subject role and source or reviewed derived
  origin, with optional variant and condition requirements. Selectors use explicit
  scope and exact membership in each declared facet. Items inside each facet are
  alternatives. Omitted facets are unconstrained. Universal activation is
  design-scoped. Policy activation requires an explicitly selected exact policy pin.
  Evaluate each matching subject and scenario. Keep applicability and outcome
  separate. Use the declarative `within`, `at_most` and `at_least` expression
  forms, with inclusive/strict equality and explicit overlap policy. Literal limit
  endpoints are signed decimal or rational strings in the canonical EV1 concept
  unit. Keep uncertainty in enclosing endpoints. Cite the exact source for a limit
  and record assumptions and conditions. Use `missing: "unknown"`. Case references
  identify independently reasoned gold, poison, boundary (when applicable) and
  missing-data fixtures supplied by the acquisition worker.
- Dependency `definition` is an external EV1 B3 definition ID plus revision pin.
  Resolve it against the design when binding. Map `bindings` and `outputs` to the
  definition's actual role names. Only the enumerated B4 operators are supported.
  A dependency candidate cannot declare physical wiring. Reject conflicting
  producers, missing producers and unsupported cycles through the EV1 graph and
  scheduling contracts. Source-backed and derived quantities retain separate lineage.
  The existing B5 trust boundary must hold before verified PASS.
- Reuse B1 canonical unit/dimension pairs, B2 design incidence, B3 declared role
  reads/writes, B4 `standard_adapter` and `propagate`, B5 comparison semantics and
  B6 design/report integrity. A new operator, predicate, or semantic axis requires
  coordination with Worker 1 before authoring against a changed contract. Preserve
  unsupported candidate provenance and disposition in the trace.

## Ownership and next integration

| Owner | Paths and scope |
| --- | --- |
| Worker 1 | `Engineering-Verification/EV2/catalog*`, generic runtime and cross-library tests, synthetic contract examples, `docs/ev2/CATALOG-CONTRACT.md`, shared ID/semantic coordination and EV1 integration |
| Worker 2 | `Engineering-Verification/EV2/pilot/power/` for source adapters, all four pack kinds as needed, trace evidence and source-specific tests for rails, batteries, charging, energy conversion, protection and distribution |
| Worker 3 | `Engineering-Verification/EV2/pilot/component/` for source adapters, packs, trace evidence and source-specific tests for core/evidence, devices and interfaces, logic, passives and environmental conditions |

Workers 2 and 3 should respectively use ID ranges beginning `200001` and
`300001` within each record kind and coordinate shared concepts through Worker 1.
Keep pilot source artifacts inside those respective directories, and keep pinned
original vendor PDFs outside Git. Report import provenance, exact source pins and
licensing, independently reasoned case references, and duplicate proposals to Worker 1.
The accepted Phase 1 gate follows integration and independent audit.

This commit delivers the syntax and cross-reference import boundary. SQLite indexing,
real term translation (including the four semantic false-acceptance cases with
actual source fixtures), activation, typed binding, runtime provenance, deduplication,
review verification, EV1 execution and incremental parity follow in Worker 1's
foundation work. The current semantic tests exercise declared ledger mappings with
synthetic data. The importer does no external source retrieval or digest/review
verification and returns no electrical verdict.
