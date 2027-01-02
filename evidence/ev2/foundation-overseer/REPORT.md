# EV2 foundation oversight for purchased mechanical modules

**Decision — HOLD for EV2 foundation acceptance and the Phase 1 checkpoint.**
Retain EV1's accepted baseline and the candidate-only EV2 discovery and
explicit-authoring paths. The core can express sparse mechanical knowledge
using declared component ports, typed dependencies, exact force calculations
and separately reviewed manufacturer constraints. The guided dependency and
census defects below affect whether the resulting evidence can be trusted.
Mechanical breadth and exact installed-design evidence are independent gates.

## Pin and review scope

| Artifact | Verified Git object |
| --- | --- |
| Accepted main EV1 | [1760429c3bdd69829633ecfed6a98b1c122c6202](https://github.com/quantomania-rudolph/Electronics-oh-my-/commit/1760429c3bdd69829633ecfed6a98b1c122c6202) |
| Draft builder PR #15 | [9c2f998edad84761eb5de36dd16dea7b5ca8630d](https://github.com/quantomania-rudolph/Electronics-oh-my-/pull/15) |
| Independent PR #16 | [e1195b18797866100d4636bebd915efdf0fe6cc7](https://github.com/quantomania-rudolph/Electronics-oh-my-/pull/16) |
| Expansion critical review | [1f160e5198763a3c8689e4c90cb3b5234d034f1b](https://github.com/quantomania-rudolph/Electronics-oh-my-/commit/1f160e5198763a3c8689e4c90cb3b5234d034f1b) |

GitHub PR metadata and fetched refs agreed. The builder pin differs from
accepted EV1 in B5/B6 only by forwarding the optional B4 cache and related
docstring. The critical report names an earlier #16 corrective snapshot
`147a664d5076a0e83d750d15a89e9ef67be03ae0`; the current independent reference
study and source follow-up were read at the requested current #16 head.

The standalone tree contains no tracked AGENTS.md. The standalone launch
packet links the inherited planning AGENTS and stage map, read as planning
context. Review used the EV1 graph/extension contracts, EV1 stage/launch and
observable B1–B6 entry points, EV2 catalog/runtime and revision/launch
material, guided CLI and census, mechanical expansion, critical oracle and
the independent baseline, actuator, corrective, OTS, expanded and source
follow-up evidence. The critical line trace concentrated on the paths
below. Ancillary code, all adapters and all shipped source rows did not
receive exhaustive line-by-line sign-off.

| Reviewed path | Contract evidence and disposition |
| --- | --- |
| B1 registry and evidence | `B1/registry.py:378–432,443–455,682–715`. Typed immutable fact/quantity links, scope and admission digests, pinned fact and scenario context, rejection of stale approval. The digest covers authored metadata and quantity, so the reviewed assertion still depends on an independent interpretation of the original. |
| B2 component hypergraph | `B2/component_graph.py:150–176,186–261,351–383`. Incidence requires active ports, correct domains and directed partitions. Mechanical edges are first class. Linked evidence alone leaves authored geometry/topology unqualified. |
| B3 dependency hypergraph | `B3/dependency_graph.py:157–188,191–214,217–284,285–303`. Authored roles carry exact dimension, kind and scenario, along with guard reads and scoped obligations. Unknown guards and unknown competing producers stay visible. |
| B4 propagation and lineage | `B4/propagation.py:409–426,429–479,481–538,617–654,736–916`. Bounded exact roles and arithmetic, explicit operator mapping, typed output commit, lineage and guard context. Native role remapping deliberately changes the computation. The mismatch is on the EV2 source-relationship admission path. |
| B5/B6 admission and replay | `B5/checks.py:163–179,191–281,461–524` and `B6/verification.py:40–55,58–85,101–129,154–207`. Exact source artifact gate, contrary fact inventory, missing inputs, distinct derived-demand exploratory result and structural vs raw execution. Reviewed-derived guided bindings can use valid B4 lineage. |
| EV2 catalog, search and source | `EV2/catalog.py` import validation and `EV2/index.py` canonical record/structural groups, `EV2/discovery.py:64–100,114–127`, and expansion-to-manufacturer compiler path. Source and applied suitability remain distinct. Two exact-SKU shortlist failures and a numeric projection control gap reproduced. |
| EV2 guide, bindings and census | `EV2/runtime.py:13–48,51–141,158–171,211–247,285–343,445–495,535–641`, `EV2/guided.py:17–148` and `EV2/census.py:15–65`. Exact approved selection, variant/scope and source gates worked in the sample. Dependency mapping and semantic census links need correction. |

## Findings and bounded remedies

1. **High, blocking — a reversed noncommutative source relationship receives
   guided PASS.** `EV2/runtime.py:326–343` checks the operator name, declared
   definition and role/value incidence, and output producer. It omits the
   standard adapter's effective operator-to-definition map, which
   `EV1/B4/propagation.py:481–501` actually uses for subtraction.
   In `probe.py`, EOM-D-510003 binds the declared 24 V input and 1 V
   forward drop. Native B4 returns +23 V for the declared map and -23 V
   when only its two same-typed operand positions are swapped. Both
   guided records report PASS/`declared_relation_verified` with exact
   source bytes, fresh test-only record/overlay/application receipts and
   the current lineage. Both fixture totals stay blocked, so the
   demonstrated false-safe status is at the selected dependency level.
   Compare the effective map to the source record's approved ordered
   operands before dependency PASS. For the four shipped scaffolds,
   require the expected mapping of their declared roles, allowing
   commutative permutations only where explicitly proven equivalent.
   Keep valid custom B4 maps available in native use. Recheck exact
   affected dependency records and add a fresh asymmetric operand holdout.
   [Runtime admission](https://github.com/quantomania-rudolph/Electronics-oh-my-/blob/9c2f998edad84761eb5de36dd16dea7b5ca8630d/Engineering-Verification/EV2/runtime.py#L326-L343)
   [Pinned upstream diagram calculation](https://github.com/BerkeleyHCI/PolymorphicBlocks/blob/ba2695cd835ef0c1797ebc546ebd2e99faa338d8/edg/circuits/PowerConditioning.py#L55-L60)

2. **High, blocking — an unrelated passing pin can close a critical family
   in a reconciled census.** `EV2/guided.py:76–87` checks existence and
   scope of selected pins. `EV2/census.py:48–65` checks the family row
   identity, criticality and exclusion reason. `EV2/runtime.py:601–606,
   627–641` uses the selected pin's outcome to clear the row. In
   `probe.py` the independently authorized expected census contains
   dynamic force and duty on the same component/scenario. Omitting duty
   outright is caught with fresh application approval. Linking the same
   passing EOM-R-500066 force predicate to both rows with fresh
   application approval reports reconciled scope and zero open critical
   families. No duty operand or predicate ran. Native EV1 still blocks
   this fixture. Separate two independently controlled claims: expected
   family membership and evidence accepted to discharge each family.
   Pin admissible exact evidence (or independently reviewed alternatives
   and conjunctive requirements) to the expected family row before
   treating the linked outcomes as complete. Keep structural reconciliation
   and semantic disposition explicit. For duty, require both applicable
   continuous on-time and fraction. Test wrong-family links, reuse of
   the same pin across families, partial conjunction and approved
   legitimate reuse. The independent application operator could manually
   catch the false link. The current machine report presents it as
   resolved even though the independently supplied census digest alone
   never authorized that link.
   [Census comparison](https://github.com/quantomania-rudolph/Electronics-oh-my-/blob/9c2f998edad84761eb5de36dd16dea7b5ca8630d/Engineering-Verification/EV2/census.py#L48-L65)
   [Completion accounting](https://github.com/quantomania-rudolph/Electronics-oh-my-/blob/9c2f998edad84761eb5de36dd16dea7b5ca8630d/Engineering-Verification/EV2/runtime.py#L595-L615)

3. **High consequence, blocks affected projections from admitted use —
   compiler authenticates the source and locator anchor but does not
   validate the numeric projection.** The critical runner on the exact
   Thomson original reproduces the 1,700 → 17,000 N manifest edit.
   Source hash, anchor and citation are preserved. EOM-R-500066's
   shipped predicate fails 1,800 N; the changed candidate passes the
   comparator. The original PDF page 19 independently reads 1.7 kN in
   the B017 dynamic-load row. The raw comparison is an intentional
   hypothetical candidate. No shipped bound or review receipt was
   changed, and no production admission bypass was demonstrated.
   Bind high-consequence row/column/unit/transform/condition to
   executable or separately reviewed evidence. Add a frozen negative
   control that changes only a numeric cell, a unit and a condition
   independently, while preserving source bytes and locator.
   [Hash and anchor](https://github.com/quantomania-rudolph/Electronics-oh-my-/blob/9c2f998edad84761eb5de36dd16dea7b5ca8630d/Engineering-Verification/EV2/pilot/manufacturer/import_sources.py#L54-L74)
   [Projection emission](https://github.com/quantomania-rudolph/Electronics-oh-my-/blob/9c2f998edad84761eb5de36dd16dea7b5ca8630d/Engineering-Verification/EV2/pilot/manufacturer/import_sources.py#L93-L118)

4. **Medium, bounded retrieval defect — exact SKU loses the named top slot.**
   `EV2/discovery.py:77–85` sorts directness and generic membership before
   lexical rank. Under `per_family=1`, Pololu-4039 motor supply in
   `motor` returns chip EOM-R-400001@1 ahead of exact EOM-R-500048@1.
   DDR-30G-5 configured output voltage in `conversion.regulator`
   returns generic EOM-R-200014@1 ahead of exact EOM-R-500003@1.
   Both exact cards are present by pin. Add a bounded exact SKU lane
   using normalized, unambiguous variant matches and preserve the
   separate generic shortlist for broad intents. Re-evaluate precision
   and recall on the same workload with frozen relevance. This is a
   discovery defect with no application authority.
   [Ranking](https://github.com/quantomania-rudolph/Electronics-oh-my-/blob/9c2f998edad84761eb5de36dd16dea7b5ca8630d/Engineering-Verification/EV2/discovery.py#L64-L98)

5. **Medium, export status ambiguity.** `EV2/guided.py:137–148` gates
   native export on B6 source bytes, application receipt and any verified
   census mismatch. `EV2/ev2.py:98–111` loads catalog proof bytes but
   export does not consume them. `probe.py` returned a correctly
   replayable B6 bundle with the selected dependency's source absent and
   guided outcome UNKNOWN. The CLI guide specifies export of an already
   authored native design. Keep that capability, but surface its status
   as a native structural export and preserve unresolved guided states
   for an audit handoff. If a future release mode claims an admitted EV2
   application, require evaluated EV2 sources, receipts and semantic
   coverage in that mode.
   [Export contract](https://github.com/quantomania-rudolph/Electronics-oh-my-/blob/9c2f998edad84761eb5de36dd16dea7b5ca8630d/Engineering-Verification/EV2/guided.py#L137-L148)

6. **Review blocker for promotion of the specific duty policy.**
   EOM-R-500076's 60-second control is a declared policy for adopting
   the supplier's cycle illustration. The generic manufacturer compiler
   emits automatic activation at `import_sources.py:112–118`.
   Preserve the existing condition disclosure and require independently
   reviewed named policy selection for application. Keep the nominal
   travel-span screen separate from the order grid and installed stroke,
   and distinguish the 489 N supplier projection from the frozen
   480 N design ceiling. These distinctions are supported by the prior
   frozen study and were not requalified as installed-design facts.
   [Expansion critical review](https://github.com/quantomania-rudolph/Electronics-oh-my-/blob/1f160e5198763a3c8689e4c90cb3b5234d034f1b/evidence/ev2/module-expansion-critical/REPORT.md)

## Reproduction and results

Runtime Python 3.12.14, jsonschema 4.26.0, PyYAML 6.0.3. Production
code tested at builder 9c2f998edad84761eb5de36dd16dea7b5ca8630d. The
review branch adds evidence files only. The first supplemental oracle
froze at `5031f780c4e7f5932bddf539e44cc7b2067d5ba6`, and the
ordered dependency control froze at `ece52aa8e3115cee2ad0db47b3dc551e806b7c72`.
Prior oracle labels and commits remain intact.

In this branch from repository root, with a private directory holding
`ElectrakHD.pdf` and `PowerConditioning.py` under their exact committed
digests:

```sh
export PYTHONDONTWRITEBYTECODE=1
ev1=Engineering-Verification/EV1
ev2=Engineering-Verification/EV2
python -B "$ev1/run_contract_tests.py" B1 --pattern test_registry.py
python -B "$ev1/run_contract_tests.py" B2 --pattern test_component_graph.py
python -B "$ev1/run_contract_tests.py" B2 --pattern test_review_mutations.py
python -B "$ev1/run_contract_tests.py" B3 --pattern test_dependency_graph.py
python -B "$ev1/run_contract_tests.py" B4 --pattern test_propagation.py
python -B "$ev1/run_contract_tests.py" B4 --pattern test_uncertainty_oracles.py
python -B "$ev1/run_contract_tests.py" B5 --pattern test_independent_b5.py
python -B "$ev1/run_contract_tests.py" B6 --pattern test_b6.py
python -B "$ev1/run_contract_tests.py" B6 --pattern test_source_replay.py
python -B -m unittest discover -s "$ev2/tests" -v
EV2_EXPANSION_PDF_DIR="$cache" EV1_TEST_DRIVE_PDF_DIR="$cache" PYTHONPATH="$ev2" \
  python -B "$ev2/pilot/expansion/test_expansion.py" \
  ExpansionTest.test_typed_predicates_and_search \
  ExpansionTest.test_guided_mechanical_boundary_with_private_manufacturer_bytes -v
python -B evidence/ev2/foundation-overseer/probe.py "$cache"
```

The exact prior critical runner can be replayed as follows. This stages
an existing review file in a private temporary checkout path of the
same shape. No edit to its oracle or code is required.

```sh
mkdir -p evidence/ev2/module-expansion-critical
git show 1f160e5198763a3c8689e4c90cb3b5234d034f1b:evidence/ev2/module-expansion-critical/reproduce.py \
  > evidence/ev2/module-expansion-critical/reproduce.py
python -B evidence/ev2/module-expansion-critical/reproduce.py "$cache"
```

| Scope | Actual |
| --- | --- |
| EV1 scoped suite above | **PASS** B1 71/71, B2 73/73 + 9/9, B3 90/90, B4 59/59 + 16/16, B5 14/14, B6 16/16 + 1/1. Includes literal clean incidence, inactive/wrong-domain incidence, bad relation roles/producer conflict, unknown guards, external lever interval and zero-ratio rejection, independent enclosure oracles, and B6 evidence and report replay. |
| EV2 core and focused expansion | **PASS** 17/17 core and 2/2 focused expansion. |
| Prior critical oracle replay | **PASS** 21 finite comparator and 21 missing-input controls. Ten guided Thomson controls matched, including dynamic boundary, stale lineage, corrupt source, wrong role/variant, absent static context UNKNOWN and extended-position N/A. All overall reports blocked. The known numeric poison and both SKU rank failure observations reproduced. |
| New force and review controls | **PASS** exact B4 output 1,700 N and guided force PASS with separate unresolved duty, stale application after request-only edit UNKNOWN, corrupt source UNKNOWN, missing operand UNKNOWN, critical duty omission remains open after fresh application receipt, omission export rejected, native export replay exactly equal. |
| New semantic census control | **FAIL** unrelated force PASS clears the critical duty row. All overall reports in this path remained blocked. |
| New directed dependency control | **PASS** exact declared gold map yields +23 V and guided PASS. **FAIL** swapped map yields -23 V and the same guided PASS. |
| Source-specific export disposition | **PASS** native B6 equality, including structural export when an EV2-only source is absent. Guided application for that missing source is UNKNOWN. Reviewed export label should retain that distinction. |
| Exact sources locally | **PASS** Thomson and EDG matched committed SHA-256 and checked locators. **BLOCKED** new local full expansion reimport and expanded Pololu guided source replay because exact private originals were absent. Fresh 4039 and 2312 downloads failed the committed hashes and were not used for source tests. **UNTESTED** remaining full cross-design checkpoint and installed/hardware behavior in this session. |

[Raw oversight outputs](results.jsonl) and [critical replay](critical-replay.txt)
retain actual outputs. The probe exits successfully when it reproduces the
recorded behavior, including the two failing contract controls above.

Exact-source notes for this run:
- Thomson page 19 PDF `7790d35439c8ddd64419048ab443f46b1bf1139dfe4b962068ba645d000c346a`.
  The 1.7 kN dynamic limit is distinct from the fully retracted static
  envelope and the installed stroke and duty obligations.
- EDG source `d43aa2150dd70099978ce25d86a0507e74244beb400edef9061ff40b10567684`.
  The reviewed source expresses input hull minus diode drop. The fixture
  uses idealized points for ordered arithmetic.
- Fresh 4039 HTML `22cfa5460e5dd60547e8c41aad74d3382e9342f19f8008ef891a102151aae73c`
  and 2312 HTML `ad3e4f0babe96cfbc0872eef84556c0d521074cb1f612375b5d87376cb0d8dfe`
  were rejected against their existing expansion pins. No substitution
  for the recovered originals used by the independent verifier. Vendor
  originals are omitted from this branch.

## Gate and handback

- **Required before integrating the expanded application foundation.**
  Send findings 1 and 2 to the framework owner. Repair and independently
  replay both controls, then use fresh asymmetric and conjunctive
  mechanical examples. Source/policy controls in findings 3 and 6 are
  required for admission of the affected projected limits. Assign
  named discovery ranking and export status to their corresponding
  owners. Retest the original SKU workload and preserve native export
  and exact receipt replay semantics.
- **Existing test history remains credited at its original scope.**
  The prior independent evidence reports 447 EV1 tests across the
  full run and follow-up skip replay, 17 EV2 core, three expansion
  tests across the full and follow-up runs, and 16 exact-source
  test-only guided trials with six PASS, five FAIL and five UNKNOWN.
  The candidate library contains 118 structural candidate groups,
  four electrical dependency scaffolds and 30 manufacturer snapshots.
  Those counts do not constitute applied rule verification. The prior
  eligible result stays 60/83, 19 short of 79. Its 44/44 critical
  retrieval is conditional, with at most 35/44 when the nine
  unspecified configurations are excluded. The separate OTS study
  has only six completed rows out of 15 and four completed critical
  rows out of 13. Neither the library count nor a selected comparison
  changes these denominators.
  [Expanded independent report](https://github.com/quantomania-rudolph/Electronics-oh-my-/blob/e1195b18797866100d4636bebd915efdf0fe6cc7/evidence/ev2/reference-design-study/EXPANDED-REPORT.md)
  [Exact-source follow-up](https://github.com/quantomania-rudolph/Electronics-oh-my-/blob/e1195b18797866100d4636bebd915efdf0fe6cc7/evidence/ev2/reference-design-study/SOURCE-FOLLOWUP.md)
- **Candidate scope after repairs.** The strongest case for retaining
  the work is that B1–B6 can already carry authored mechanical
  topology and exact arithmetic, and this sample independently
  recovered valid narrow guided comparisons without a core fork.
  After repairs and fresh independent evidence, consider a scoped
  acceptance for authored scalar dependency/constraint integration and
  advisory exact-source discovery. Retain the existing unresolved
  Phase 1 recall gate and the separate installed-design evidence gate.
  The present false verified relationship and false closed census row
  preclude that acceptance now.
- **Advice for the two Gold-sealed expansion tracks.** Establish
  matched but independently reviewable handoffs. One track should
  stage exact purchased part and interface ratings with revision,
  part/options, row/column, value units, condition, duty and rights.
  The other should record reusable relationships from independently
  reviewed academic or open-source derivations with signed operands,
  frame, direction, dimensions, applicability, enclosure and explicit
  guards. Start review coverage with a mounted actuator load path
  across travel and a distinct torque/speed/efficiency transmission
  feeding shaft and bearing support loads. Include singularity,
  reversed operand, mounting side-load, missing duty/thermal context
  and overload controls where applicable. Count normalized relationships
  across semantic roles and conditions toward the approximate 100
  target. Deduplicate equivalent SKU repetitions and retain an explicit
  source-only stratum. Preserve structured `not_contacted` requests
  for missing supplier data. These are second-checkpoint suggestions
  for evidence handoff. The in-progress branches were outside this
  review.
- Simulation coupling, Layer 2.5 ngspice and actual hardware/physical
  qualification stay deferred. No implementation changes, acceptance
  edits, field approval or merge were made.

Track against [the EV2 Phase 1 issue](https://github.com/quantomania-rudolph/Electronics-oh-my-/issues/8).
