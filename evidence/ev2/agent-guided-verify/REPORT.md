# Guided verification — HOLD on PR #15

Audited exact builder head `ce0f8da2b1865a2f92ec38af022a0705e4258b99`
above accepted EV1 `1760429c3bdd69829633ecfed6a98b1c122c6202`.
PR #14's earlier automatic-binding HOLD and its evidence are preserved.
The revised gate explicitly permits guided binding. This audit adds no
production changes and makes no production admissions.

Frozen engineering families and application expectations at
`c7261119ee6a2bfdd9f29aea4dbe80d355780035`, before executing discovery
or application. The CLI public contract also includes historical builder
results. The verifier did not use those results as its oracle. SHA-256 of
`families.json` is
`2a4fb9a18c74191804bebd2fda8732b5d1210a6e7dd164b50c87af99bc5a4750`.
SHA-256 of `ORACLE.md` is
`63a8ca4e4eb2c00e678750c707c575d3b1b45b26d6220cea21b963d13c4d5221`.

| Discovery metric | Observed | Gate |
| --- | ---: | --- |
| Eligible category coverage | 83/83 (100%) | Met using targeted browse |
| Critical category coverage | 44/44 (100%) | Met using targeted browse |
| Eligible source-backed candidate-family coverage | 44/83 (53.0%) | Below 95% |
| Critical source-backed candidate-family coverage | 28/44 (63.6%) | 16 missing |
| Relevant candidate cards across per-design shortlists | 56/105 (53.3%) | 49 irrelevant cards |
| Initial compound text query yielding any card | 0/7 | Empty across all profiles |
| Shipped rule production admissions | 0 | Remains review-gated |

Raw stratum is a design-family pair for recall and a design-card pair for
precision. Candidate scoring grants relevance to a technically useful source
projection even where application is conditional on details missing from
the abstract graph. It excludes specific diode/FET priority templates for
the black-box redundant supply and fuse-rating cards for the TPS26600
eFuse. The thermal power-stress candidate is conditional and does not
cover battery pack thermal limits. Therefore the candidate figure is a
generous ceiling for actionable coverage. No search result was treated as
reviewed. Categories are exact alias hits or directly relevant family nodes
and may lead to multiple concepts. Local lexical queries used the frozen
design purpose, then targeted browse and category facets, an invariant view,
exact pin lookup and batch. The fallback uses taxonomy-informed terms and
models agent-assisted retrieval, so its recall does not estimate unassisted
query recall. The exact power category returned zero directly tagged cards
and nine descendants. Per-design card count was 13–19. The pilot has only
26 distinct rules, so 50 useful suggestions would require more content.

The missing critical pairs include BMS for all six battery designs, chemistry,
charge and wiring for the logger, CAN for the two communications designs,
actual eFuse protection for two designs, motor-driver checks for the stepper
and bridge, and the redundant module's actual OR behavior. Battery storage
was absent in all battery designs. Analog link candidates count for the
logger's intended analog front end, but the native logger fixture exercises
its supply and realized B3 voltage context only. Additional battery chemistry,
storage and charging questions deliberately remain open.

## Measured use

204 discovery calls, 208,333 cumulative compact UTF-8 response bytes
(including exact lookups that re-read cards), roughly 52,000 tokens at a
coarse 4 bytes/token. That is a sizing heuristic rather than measured model
tokens or billing. Individual designs used 24–35 calls and 25,116–36,951
response bytes. The API call median/p95 were 0.014/0.239 ms. Timing excludes
interactive interpretation and route startup. [discovery.json](discovery.json)
records per-design query calls, payload size, elapsed time, pins and gaps.

Targeted 1k/10k metadata benchmark replay gave 1.14/10.19 MB indexes,
warm p95 exact 0.022/0.528 ms, facet 0.198/0.674 ms, selective text
0.150/0.509 ms and broad text 0.579/9.263 ms. Fresh process p95 was
72.726/148.267 ms, higher than the builder's 45.994/37.790 ms. The same
benchmark harness was reused for cross-run comparability and measurements
are local, with limited process samples and no 100k replay.

## Actual guided and native outcomes

14 scoped builder/framework test methods passed. The independent runner
completed 38 actual guided evaluation cases, each with cold/warm report
parity. There were 15 PASS, 8 FAIL, 14 UNKNOWN and 1 N/A. One PASS and one
FAIL come from the exact EDG-backed battery containment candidate with
temporary test-only review metadata. The same unchanged shipped candidate
remained UNKNOWN. The common condition poison returned N/A. Missing explicit
operand, stale application pin, incorrect variant, crossed role, stale
lineage and changed manufacturer bytes never returned PASS. No known false
safe in this bounded sample. All seven system-level runs remained blocked.

The other 33 cases applied explicit test-local input-envelope invariants
with genuine hash-verified EV1 manufacturer source rows and synthetic
model demands and receipts. They included a nominal case, inclusive exact
upper boundary, one volt above boundary and an omitted explicit binding on
each design. The three logger controls for plan/run/export used real CLI
subprocesses and the exact B6 export reproduced the EV1 report. A changed
application failed reviewed export. The logger also adds a native B1
window, B3 declared identity derivations, and a held requirement. Battery
window and voltage are test inputs, not a vendor battery rating. The pinned
native EDG formula is the rule source, not a pack rating.
[application.json](application.json) records cases and elapsed wall time.
Full accumulated suite is deferred. The audit did not perform an
independent line-by-line review of the builder or activate every family.

The success path was relatively awkward to author even in a fixture.
A positive battery case needed a B1 quantity, component-state membership,
repinned registry and graph, separate B3 values and relations, classification,
explicit slot IDs, condition-bearing context, lineage pins, source bytes,
record approval, overlay approval and application approval. These anchors
are valuable. The next iteration should provide a compact scaffold with
unfilled evidence, role and condition fields and preserve distinct review
receipts. Keep source artifacts outside Git and never infer missing values.

The strongest case for acceptance is complete taxonomy discovery with fast
SQLite access and real opt-in execution through unchanged EV1 contracts.
The strongest case against acceptance is that even this taxonomy-informed
search found only 44/83 eligible source-backed families and omitted 16
critical pairs. Those results fail the revised checkpoint. Prioritize a
small real admission-capable batch for battery and motor safety, CAN and
eFuse use and the actual power-OR architecture. Improve ranked discovery
for compound design phrases and expose narrow category-to-card coverage
with explicit gaps. Retest with frozen queries and verified design evidence
before an accumulated run.

## Reproduce

Use Python 3.12, EV2 requirements and the private byte-verified PDF cache.
The EDG checkout is pinned at `ba2695cd835ef0c1797ebc546ebd2e99faa338d8`.
Run from the repository root.

```sh
python -B evidence/ev1/datasheets/fetch_datasheets.py --output-dir /tmp/ev2-audit-pdfs
python -B -m unittest discover -s Engineering-Verification/EV2/tests -q
python -B evidence/ev2/agent-guided-verify/discover.py
python -B Engineering-Verification/EV2/tests/benchmark_library.py 1000 10000
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-audit-pdfs EV2_EDG_CHECKOUT=/tmp/ev2-audit-edg \
  python -B evidence/ev2/agent-guided-verify/apply.py
```

Independent critical reviewer should focus on `taxonomy.json` and
`library.py` retrieval/card truth, `guided.py` approval and export,
`runtime.py` explicit slot resolution and filtered application,
`translation.py` scope/variant review, and B6 manifest and B4 cache
locks. Issue #8 is the tracking issue.
