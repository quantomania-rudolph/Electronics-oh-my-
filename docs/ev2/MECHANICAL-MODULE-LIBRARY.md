# Mechanical-first purchased-module library

This expansion retains the 42 earlier candidates and their immutable review
history. The mechanical taxonomy is a first-class entry point. Linear
actuation, mounting and geometry, load paths, mechanical transmission,
bearing and fastener considerations remain separate from electrical
module compatibility. Electromechanical hints link the two. Scope is
integration of purchased civilian robot modules.

## Source inventory and availability

The reproducible inventory deduplicates raw files by SHA-256 and lists exact
repo revisions, rule-bearing inputs, support and reference inputs,
dispositions, record strata and category counts. Category memberships can
overlap. Counts describe catalog content, before design applicability review.

| Inventory | Before | After |
| --- | ---: | ---: |
| Executable-shape invariant candidates | 42 | 118 |
| Distinct structural signatures | 42 | 118 |
| Dependency/relationship scaffolds | 0 | 4 |
| Source-only records | 0 | 12 |
| Exact variant profiles | 12 | 29 |
| Repository revisions | 2 | 3 |
| Distinct repository input files | 26 | 28 |
| Manufacturer PDF or specification snapshots | 13 | 30 |
| Manufacturer snapshots cited by invariants | 12 | 29 |
| Taxonomy categories | 36 | 60 |
| Categories with direct invariant candidates | 24 | 44 |

The repository inputs are EDG/PolymorphicBlocks BSD-3-Clause
`ba2695cd835ef0c1797ebc546ebd2e99faa338d8`, fitcalc MIT
`1a4067de2536a12ed19ab4ef78a4c1991364ca28`, and Modern Robotics MIT
`cbd41fdf0bf75dbd5e986d832ae14226964ff0ac`. The 12 repository files
cited by invariants were already present, and the other 16 are support or
reference inputs. Four new EDG projections are dependency scaffolds using
existing B4 operators: shared current sum, sink-window intersection, diode
voltage drop and full-load carry-through on a declared selected path.
No upstream code was executed. The Modern Robotics Jacobian, gravity,
inertial coupling, velocity loads, wrench mapping and inverse dynamics
are source-only references. They need an approved vector model and
reviewed frames, masses, inertias, actuator efficiency and operating data.
None was forced into an interval comparison.

The 76 additions use exact manufacturer module sources. Their primary
families include 35 converter envelopes, 11 charger-module checks, 11
motor-carrier checks, four redundancy-module checks and separate pack,
mechanical, servo and communications cases. Multiple module profiles can
reuse the same condition kind. The count distinguishes exact role,
variant, bounds and applicability; it is no claim of 76 physical laws.
The six mechanical-first and four retrospective mechanical-primary
limits cover dynamic and retracted static force, ordered travel, full-load
duty, end-play, ambient scope, and the separately documented Glideforce
force, usable stroke and duty checks. Additional cross-domain limits cover
Thomson terminal supply and ROBOTIS supply, temperature and serial-rate
envelopes. The manufacturer manifest carries exact bytes, revision,
physical page or HTML locator, units, roles, conditions and citation
rights. Earlier pinned DDR-30, DR-RDN20, RECOM and Victron sources were
reused before adding Mean Well modules, Pololu carriers, ROBOTIS and
Thomson. Low-level IC checks from the existing library remain separately
available. New acquisitions were scoped to modules.

The independently requested retrospective source stratum is the exact
Pololu LACT12-12V-20 item 2312. The builder snapshot's SHA-256 is
`1b60322cb32716814391d481e76eae141e5f20dec27380004506785f1eb5e6c3`.
It differs from the private frozen study snapshot. The importer requires
the exact new bytes and fails on revision drift. The dynamic force cap is
conservatively floored to 489 N from the published 110 lbf; 480 N remains a
separate design requirement. Usable stroke is the 11.81-inch row. The
25% duty ratio and the one-minute-in-four example are checked separately.
The latter is a conservative on-time policy conditional on adopting that
published cycle illustration. It does not claim a new universal vendor
rating. Starting inrush, holding force, speed at each load point, and
structural mounting qualification remain distinct. See the
[unmodified critical review](https://github.com/quantomania-rudolph/Electronics-oh-my-/blob/04ea2f59a48b5f8f676f2db824d845f11d58ce29/evidence/ev2/reference-critical-review/REPORT.md).

Reference-only records and rejected executable projections retain a
separate ledger. The loader does not import typical inrush, typical
charger output capability, stall torque as usable running torque, or
loaded/unloaded endpoints as an interpolated speed curve. No generic
connector limit was used to rate a harness. No SKF bearing allowable-load
check, Actuonix rating, NASA fastener value or inferred mounting-load
limit was admitted. Primary bytes for those acquisition leads were
unavailable or insufficient to prove the exact intended use. Source-only
Thomson geometry and Modern Robotics load references remain discoverable.
No quarantined document was opened. Manufacturer originals remain
private and are not redistributed. For comparison, manufacturer product
pages are byte snapshots; a re-download from the same URL may fail the
pin even when the main table looks the same.

## Discovery and scoped validation

Compared the same frozen seven intents, same seven calls per stratum,
same serializer, and the same API implementation before and after. The
baseline holds the earlier catalog and taxonomy. New pins are unscored
until independent relevance review. Times are aggregate warm API wall
times in one run, excluding setup and interpretation.

| Stratum | Bytes before / after | API ms before / after | Known eligible before / after | Known critical before / after |
| --- | ---: | ---: | ---: | ---: |
| Text only | 85,531 / 88,550 | 8.427 / 8.729 | 34 / 31 | 30 / 28 |
| Named families | 135,660 / 148,765 | 5.375 / 8.777 | 60 / 60 | 44 / 44 conditional |

SQLite storage rose from 585,728 to 1,495,040 bytes; direct category
availability rose from 24 to 44. Text top-K lost three known eligible
families. Named mode preserved the older conditional coverage by keeping
module-specific profiles in searchable child categories and preferring
reusable candidates in broad named results. Fifty named-family new card
hits and 23 text new card hits await scoring. This measures retrieval of
existing labeled families and source availability, not actual application
or progress on the frozen 95% gate. The 19-credit gap remains open.

Builder checks exercise byte-identical reimport, a corrupt original,
typed exact boundaries and missing demand, hardware/variant views,
mechanical/category FTS, and the orthogonal retrospective duty tests.
The Thomson dynamic force rule also ran through reviewed-derived B4
lineage and the guided API using a distinct software-only fixture with
the exact source PDF. With test-only receipts, 1700 N passed, 1701 N
failed and the absent input stayed UNKNOWN. No fixture changed the
frozen designs or claimed qualification; no production candidate was
promoted. The full suite was deferred.

## Reproduction

Use the private EV1 and manufacturer caches. The compiler refuses changed
bytes and does not replace approved originals with live page captures.
The existing source tests use their original manifests unchanged.

```sh
ev2=Engineering-Verification/EV2
p="$ev2/pilot/expansion"
python -B "$p/import_modules.py" --ev1 /tmp/ev2-pdfs \
  --manufacturer /tmp/ev2-expanded-src --out /tmp/ev2-expanded-packs --fetch
# Stage the pinned Modern Robotics LICENSE and Python core.py into the
# private cache's modern/ directory using the path/revision in knowledge.json.
python -B "$p/import_knowledge.py" --edg /tmp/ev2-edg \
  --modern /tmp/ev2-expanded-src/modern --manufacturer /tmp/ev2-expanded-src \
  --out /tmp/ev2-expanded-packs
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-pdfs EV2_EXPANSION_PDF_DIR=/tmp/ev2-expanded-src \
  EV2_EDG_CHECKOUT=/tmp/ev2-edg python -B "$p/test_expansion.py" -v
python -B "$p/inventory.py"
git show f787418:Engineering-Verification/EV2/taxonomy.json > /tmp/ev2-prior-taxonomy.json
python -B "$p/measure_inventory.py" --baseline-taxonomy /tmp/ev2-prior-taxonomy.json \
  --freeze /tmp/ev2-second-freeze/evidence/ev2/agent-guided-verify
```

For the next independent pass, use the exact reference baseline and freeze
new relevance labels before scoring. Separate installed evidence from
conditional catalog options. The test-only force proof leaves reviewed
whole-linkage geometry, mount reactions, pin and fastener capacity,
fatigue, bearing conditions and actual loaded cycle evidence open. Do not
assign hardware to the underspecified frozen designs to close those gaps.
