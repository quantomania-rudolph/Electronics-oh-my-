# EV1 Phase B — datasheet-backed checkpoint launch packet

> **Founder correction — launch [B6 implementation worker](B6-IMPLEMENTATION-WORKER.md) FIRST.** The larger fixture workers A/B do not launch until B6 is built, independently audited and accepted. This supersedes all earlier prepare-now language in this packet; after B6 acceptance follow the fixture/audit roles below.

**Founder-authorized preparation, 2026-12-30 (America/Chicago).** This is a plan and role contract, not executed validation. B5 accepted in Roofing-robot PR #173 (merge `b8ee6199b87c3023dbe477ac27efa8b91bed4f64`). B6 was launched; verify its actual acceptance and commit before running the checkpoint. Do not infer success from this packet. The evidence/validation home is this Electronics-oh-my- repository; the accepted EV1 engine currently lives in the Roofing-robot integration branch. Pin the accepted B6 commit; don't fork or silently migrate the engine. No EV2 electrical invariant catalog, EV2.5 ngspice run, EV3 extraction system, STEP/CAD, or physical qualification in this checkpoint.

## Coordinator launcher (paste to Dot)

> Read this file completely, then the two source lists below. Use GPT-6.2 Sol low only; **never launch Astra**. Allocate two disjoint fixture workers maximum, then one independent test auditor only after worker handoffs are ready. Do not launch an additional overseer; Rudolph's lead assistant is the overseer. Prepare the study fixtures and evidence now, but execute the actual B1–B6 validation and accumulated full-suite gate only after verifying B6 is independently accepted in Roofing-robot. No duplicate agent work. File all outputs in Electronics-oh-my- on isolated branches/PRs with exact evidence, expected and actual outcomes, run commands and pinned engine SHA. Return PR numbers, not chat-only reports. No self-merge or self-approval.

## Required shared reading / immutable sources

1. [Datasheet README](../../evidence/ev1/datasheets/README.md), [pinned manifest](../../evidence/ev1/datasheets/manifest.json), [fetch script](../../evidence/ev1/datasheets/fetch_datasheets.py). Acquisition [PR #1](https://github.com/quantomania-rudolph/Electronics-oh-my-/pull/1), merged at `7e114d92b943cd68f8829a664489fb7479ee9066`.
2. [Engineering agent contract](https://github.com/quantomania-rudolph/Roofing-robot/blob/engineering/verification-plan/Engineering-Verification/AGENTS.md), [stage map](https://github.com/quantomania-rudolph/Roofing-robot/blob/engineering/verification-plan/Engineering-Verification/AGENT-STAGE-MAP.md), [tracker #142](https://github.com/quantomania-rudolph/Roofing-robot/issues/142).
3. [Phase B plan](https://github.com/quantomania-rudolph/Roofing-robot/blob/engineering/verification-plan/Engineering-Verification/EV1/PHASE-B-PLAN.md), [graph contract](https://github.com/quantomania-rudolph/Roofing-robot/blob/engineering/verification-plan/Engineering-Verification/EV1/GRAPH-CONTRACT.md), [extension contract](https://github.com/quantomania-rudolph/Roofing-robot/blob/engineering/verification-plan/Engineering-Verification/EV1/EXTENSION-CONTRACT.md), [study register](https://github.com/quantomania-rudolph/Roofing-robot/blob/engineering/verification-plan/Engineering-Verification/EV1/STUDY-REGISTER.md), [review protocol](https://github.com/quantomania-rudolph/Roofing-robot/blob/engineering/verification-plan/Engineering-Verification/EV1/AGENT-REVIEW-PROTOCOL.md).
4. [Prior source seeds and critical review plan](https://github.com/quantomania-rudolph/Roofing-robot/blob/engineering/verification-plan/Engineering-Verification/EV1/CHECKPOINT-SOURCE-SEEDS.md), [B4 review](https://github.com/quantomania-rudolph/Roofing-robot/blob/engineering/verification-plan/Engineering-Verification/EV1/B4/B42B-OVERSEER.md), [B5 review](https://github.com/quantomania-rudolph/Roofing-robot/blob/engineering/verification-plan/Engineering-Verification/EV1/B5/B5-OVERSEER.md). Read B1–B6 HANDOFF.md and exact APIs/tests at the pinned engine commit, including B6 handoff when available. Earlier source inventory has 14 PDF hashes; these are separate from ten new pinned originals; reverify before use. Don't count a manifest listing as a newly verified local PDF.

## Retrieve evidence, not executable content

From Electronics-oh-my- repo root, run:
```sh
python3 evidence/ev1/datasheets/fetch_datasheets.py --list
python3 evidence/ev1/datasheets/fetch_datasheets.py
```
Use the private cache, local passive offline text extraction with an updated sandboxed parser, no viewer actions/external links/scripts, no vendor PDF commits or indiscriminate links. Record per-file success, bytes/SHA-256, revision and exact source locator (page/table/section); report changed hash, network denial or missing information loudly, never replace with unpinned material. Default retrieval skips the two flagged files (ACS724 and Bourns MF-R). Only with explicit permission and the README's passive offline precautions may the opt-in flag be used. A flagged or inaccessible source stays unavailable, not fabricated and not a passing evidence check. Static inspection is not malware proof. Never claim download/security validation beyond actual results.

| New source | Relevant distinction to test |
|---|---|
| TI DRV8256P | IN/IN variant versus E; bare IC versus Pololu 4039 carrier |
| ST STSPIN820 | stepper phase current, external control, thermal vs peak ratings; exact 2879 carrier |
| NXP MC33926 | chip vs 1212 module, feedback, peak vs continuous |
| TI TPS2660/TPS26600 | external settings and fault/context-dependent eFuse behavior |
| MEAN WELL DR-RDN20 | redundant inputs, no assumed equal current sharing |
| MEAN WELL DDR-30G-5 | G/L input and 5/12/15/24 output variants, derating |
| RECOM R-78E5.0-0.5 | exact 5 V nonisolated converter variant and common return |
| TI TCAN1051HGV | separate VCC/VIO and bus domains, suffix/mode |
| Allegro ACS724LLCTR-05AB (flagged) | correct bidirectional sensitivity/zero offset and isolation scope |
| Bourns MF-R110 (flagged) | specific row, hold vs trip, derating; not one-shot fuse |

No electrical numeric claims are frozen from this table. Read exact source lines and conditions first.

## Assignment A — fixture worker, motion and protection (Sol low)

Own `validation/ev1/phase-b/motion-protection/` on branch `ev1/cp-motion-protection`. Build six independently specified real-document-backed or explicitly realistic-mock graph families; for each create a gold and poison configuration with expected raw status, bounds, required diagnostic and gate. Author separate B1 registry, B2 typed component hypergraph and B3 dependency hypergraph relationships, versioned B4 adapters, B5 declared checks, B6 interchange inputs. Supply component/port/scenario assignments, applied and unbound source fact IDs, exact units and applicable ratings. All designs are authored test models, not vendor-qualified assemblies. No implementation-core edits or new invariant catalog. Freeze your expected outcomes before executing anything.

- A1 single DRV8256P motor path: independent bare chip and actual carrier scopes, correct control interface; poison wrong E part or unavailable carrier rating.
- A2 STSPIN820 stepper phases: distinct typed phase loads and driver supply, correctly authored relationship; poison conflated phase/continuous/peak current or missing return.
- A3 MC33926 controlled load + auxiliary branch: separate operating modes, conditional guards and path coverage; poison unknown guard or wrong module limit.
- A4 TPS2660 eFuse upstream of a driver: explicit external settings and downstream load path; poison unknown configuration or treating absolute maximum as guaranteed operation.
- A5 DR-RDN20 redundant power path + load: separate source/return edges, independently modeled active/failover modes; poison unsupported equal sharing or missing source.
- A6 MF-R branch protection if safely available; otherwise named unavailable-evidence case and source-backed TPS25947 alternative. Do not assume PPTC is a fuse, use exact part row and applicable temperature. Poison missing derating/hold-trip conflation.

## Assignment B — fixture worker, conversion, sensing and communications (Sol low)

Own `validation/ev1/phase-b/conversion-control/` on branch `ev1/cp-conversion-control`. Same evidence, freeze, graph and result deliverables as A. Six distinct families:

- B1 DDR-30G-5 supply/conversion path with clearly stated load and thermal conditions, poison G/L or output-variant substitution.
- B2 R-78E5.0-0.5 driving logic load(s), explicit common return, idealized aggregation only under simultaneous loads; poison wrong output variant or load bound.
- B3 TCAN1051HGV distinct VCC, VIO/control and CAN bus ports, scenario/mode/termination conditions; poison swapped rails, missing reference or inappropriate common-mode rating.
- B4 ACS724LLCTR-05AB + instrumented load + ADS1115 source if safely available; otherwise explicit missing-evidence condition and independently verified INA226 alternative. Separate current path, sensing, supply and isolation semantics.
- B5 regulator/driver and logic branches with total load and backward/forward relationship declarations; poison missing producer, impossible constraint, or absent required input. Custom relation should be an extension, not a changed core engine.
- B6 shared supply vs separate realizations: exact common bus difference vs independent equal bounds, reconvergent dependency, scenario scope edit and stale review invalidation; poison wrong correlation, missing evidence or wrong scope.

## Worker deliverable (both)

One immutable case manifest per family: unique family/design ID, distinct topology, source hash and locators, exact variants, evidence admissions and assumptions/conditions, authored ports/nets, dependency reads/writes and scopes, rule/adapter IDs and versions, expected values/status/diagnostics independently calculated, which changes are poisons, expected trace and missing-info paths. Provide JSON/YAML fixtures and a reproducible runner importing the pinned accepted engine, no core fork. For new relation, record code LOC (<100 target per relation) and why it fits the established relationship/template framework. Document dormant/unknown guards and all missing inputs; no silent defaults, false PASS, clamping or fabricated ratings. Preserve raw result and reviewed override separately. Apply conservative uncertainty and rule applicability; current B5 derived demand limitation is a blocked/exploratory outcome, not a physical pass. Keep gold/poison expectations independent of engine output. At least 12 distinct authored families overall and 24 labeled base/poison cases planned; derivatives/mutations do not count as independent real designs. Use ≥3 domains and prioritize real document facts; at least 60% applied cases authentic or realistic mocked, at least half of those authentic-backed; disclose/seek approval for any shortfall. No physical qualification, EV1 Phase E 10/25 held-out counts, or EV4 100 real-system benchmark claim.

**Execution order:** prepare and commit frozen fixtures/oracles now. When B6 accepted, pin SHA; run targeted tests on each completed family; commit actual expected vs observed, errors and run logs. All required red tests block acceptance; independent audit may begin only after worker handoff ready. If B6 unavailable, stop at preparation; don't install a fake integration substitute.

## Assignment C — independent test auditor (Sol low, launch AFTER A and B ready)

Own `validation/ev1/phase-b/audit/` branch `ev1/cp-independent-audit`. Read sources and freeze independent manual/math expectations BEFORE examining worker execution outputs. Verify source bytes/hashes/locators and applicability, topological incidence and dependency read→write oracles, distinct scope and guard behavior, expected bounds and statuses, required coverage and request paths. Re-run all frozen cases against the same pinned accepted B6 SHA. Report actual false-positive/false-negative/unknown/blocked counts; distinguish missing supplier evidence, authored invalid design and implementation error. Investigate discrepancies, report minimal reproducible counterexamples with severity and expected result; don't edit worker production code or change labels post hoc. Test at least one targeted mutation per critical family (B1 evidence/revision, B2 connection/return, B3 guard/producer/extension, B4 numerical/domain/atomic/identity, B5 trace/coverage/digest/override, B6 version/lock/interchange). Keep red tests and regressions. No repeated full cumulative runs; the overseer coordinates that once after combined fixes. Commit actual independent evidence and recommend accept/hold with strongest counterargument.

## Lead assistant as overseer (do not spawn another)

I will check the exact B6 accepted SHA and artifact PRs, inspect actual critical code module-by-module and line-by-line, especially B2 component graph, B3 relation/dependency construction and B4 propagation engine; review B1/B5/B6 integrity boundaries also. Cross-check sources and independently selected gold/poison oracle cases; perturb critical code and/or input graphs and require intended assertions (not incidental import errors). Coverage: registry pins and conditions; hypergraph incidence and directed/conditional dependencies, fan-in/out and scope; extension without core fork; SCC/Kahn/acyclic schedule and unsupported-cycle behavior, exact interval/affine enclosure, stale/missing inputs, atomic output; B5 checks/override/report/queue; B6 round-trip/version/adapter/lock. Record file/line/findings, proposed fixes, regression IDs, expand/hold rationale and counterargument. Refer systemic defects to owner; rerun focused tests after repair. Only after independent cases are green and every mandatory blocker resolved, run from Roofing-robot root:
```sh
python Engineering-Verification/EV1/run_contract_tests.py --full
```
Verify B1–B6 present, nonzero tests in each required suite, actual exit code and counts; preserve historical tests if required by runner. Zero known critical false-safe, no unexplained required red tests, pinned source facts and repeatable outputs. Nonblockers only with measured <1% relevant impact, issue ID, reproduction, severity/owner/limitation; no invented percentages. Merge accepted validation artifacts into Electronics-oh-my- main through PRs only after review; engine repairs through scoped Roofing-robot integration PRs, never main without authorization. Full Phase B checkpoint report to founder, then founder decides contract freeze and production C. Preserve future S1–S10, Phase E 10/25 and EV2–5 studies; this checkpoint is not a substitute.

**Return to Rudolph:** PR links, pinned engine commit, actual retrieval counts, family/case counts, expected/observed matrix, mutation results, critical review findings, limitations and next action. Keep reporting concise. If usage stops, push WIP with exact status and next command. Never claim accepted/merged/running without confirming.
