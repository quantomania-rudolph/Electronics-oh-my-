# Critical review of agent-guided EV2 — HOLD

Builder PR #15 `ce0f8da2b1865a2f92ec38af022a0705e4258b99`.
Verifier PR #16 `df335c6f6e137d9ea338466d5270c7a19fb4af3c`.
Both frozen artifacts are unchanged from `c7261119ee6a2bfdd9f29aea4dbe80d355780035`
and match the verifier's SHA-256 values. I authored some inherited component
source packs. This review covers guided orchestration, categorization and the
verification methodology. Independent source-worker reviews remain the evidence
for acceptance of those packs. No production files or frozen labels changed.

## Blocking findings and smallest fixes

1. **Reviewed export accepts invalid source evidence.** On the verifier's
   nominal actuator fixture, authorize the original exact application and
   overlay. Append bytes to the supplied brushed PDF, rerun plan, export and
   run with the original receipt set. At `guided.py:93–99` export checks
   membership of the application receipt but disregards the blocked manifest.
   B6 `verification.py:122–128` deliberately pins declared identity separately
   from present evidence state. The plan changes from valid to blocked while
   both EV1 and application pins remain equal. Export still returns the
   original design, while guided execution changes PASS to UNKNOWN.
   Require a valid B6 manifest for reviewed export. Preserve separate,
   explicit raw-authoring export semantics if needed. Add independent controls
   for original, missing and altered original bytes, stale receipts and B6
   report equivalence when verified bytes are supplied. Export is a B6 input
   transfer and should carry no suggestion that a selected EV2 result passed.
2. **The logger's positive source oracle inherits the wrong lower endpoint.**
   Frozen `ORACLE.md` and `apply.py:31` use 6–28 V for exact
   R-78E5.0-0.5. The pinned PDF page 1 lists 7–28 V on the exact selection
   row and 6–28 V on the generic specifications row. The verifier's nominal
   12 V and upper 28 V/29 V checks cannot expose this mismatch. Retain the
   frozen record and add a separately frozen 6.5 V wrong-lower-endpoint
   case. Independently reconcile the source and exact model conditions before
   correcting the fixture; make conflict/UNKNOWN the default until then.
3. **Explicit selection can hide engineering omissions at report time.**
   `runtime.py:519–533,579–607` filters to selected exact applications and
   tracks authored open requirements. It has no reviewed set of considered
   family/subject pairs. A repro using the EV1 identity bundle and one
   selected, deliberately class-mismatched candidate showed one N/A, no
   missing information and no indication of the other 25 unassessed rules.
   The fixture's upstream B6 remained blocked; this demonstrates disclosure
   loss, not a false-safe outcome. Do not restore automatic matching. Carry
   an agent-authored, independently reviewed family/subject inventory with
   explicit selected, exclusion-with-reason and unresolved states. Put it
   inside the application review subject. The report should distinguish the
   existing narrow declared-check status from engineering coverage and make
   open critical families apparent even if no rule exists.
4. **Discovery shows taxonomy membership where the task needs applicability.**
   `library.py:115–134,202–215` classifies by exact pin and calculates browse
   coverage across descendants. `power OR` reports candidate coverage because
   two EDG topology-specific cards are tagged there. The actual DR-RDN20
   family remains unserved. The card omits the source URI and condition
   values and truncates the rationale to 150 characters. It should identify
   direct versus inherited membership, candidate availability versus
   admissibility, exact condition values in scaffold, and direct source
   locator/URI. Versioned rule/category tags should be validated during
   build, with an explicit unclassified bucket. Do not treat an ancestor hit
   as evidence for the device architecture or an admitted rule.

## Discovery and application evidence

The verifier reports 83/83 taxonomy pairs, 44/83 source-backed candidate
pairs, and 28/44 critical candidate pairs. These are distinct measurements.
`discover.py:23–47` uses an explicit pin-to-family rubric and
taxonomy-informed family aliases, so candidate recall measures that exact
reviewed catalog and assisted retrieval. It is neither open-vocabulary
retrieval nor coverage of future pins. The rubric is also generous where the
graphs omit signal/analog structure. New review should freeze exact relevance
reasoning for new pins and compare query pre/post on the same snapshots.

I reproduced all seven frozen text queries returning no candidate cards.
The existing FTS AND requires words such as battery, motor and protection
to occur together in one card. A bounded quoted-OR probe returned 2–5
top results for each query but still offered generic rail cards and an
irrelevant PPTC candidate for CAN/eFuse. Ranked recall can improve without
closing any catalog gap.

The 38 reported outcomes and cold/warm parity are valuable execution
evidence. They are fixture outcomes using test-only receipts. Only the
selected EDG battery check exercised a shipped comparator with temporary
review metadata, and no shipped candidate is production-admitted. Wrong
role, variant, lineage and corrupted PDF paths leave checks unresolved in
the verifier's scope. The source matching in `runtime.py:211–247` requires
B1 admission, translated observation, exact scope/scenario, source identity
and bounds. `translation.py:56–100` requires the exact observation receipt
after source hash checks; literal matching or a label alone cannot grant
authority. Preserve the distinct record, term-observation, overlay and
application review anchors. Keep trust files external to the author.
The adverse tests do not prove completeness across graph topologies.

## One compact interface addition

Add one bounded discovery-and-scaffold response over the existing library
index. Accept a compound intent plus optional declared family/category IDs.
Resolve exact aliases first, then retrieve deduplicated shortlist cards
using phrase/AND preference and a bounded token-OR fallback, deterministic
tie-break and caps. Return one compact summary per family with direct and
descendant invariant counts, candidate and review status, matching pins and
explicit no-candidate markers. Return shortened cards once and full detail
only for selected pins. For a selected exact pin and existing graph subject,
render a scaffold with null slot IDs, required role/unit/context, condition
values and evidence/receipt placeholders. Preserve exact review hashes and
perform no inference of source values, topology or approvals.
Repeat the seven frozen intents and report useful recall, irrelevant cards,
calls, response bytes and time. Keep candidate and admitted counts separate.
The prior 204 calls/208,333 bytes include repeat full cards and are a
workflow measurement rather than an engine requirement or token count.

## Minimum targeted source batch

Rows below describe proposed predicates and inputs for review. Missing actual
variant, scenario data or governing conditions stay UNKNOWN. Preserve source
bytes privately, pin the exact document revision/path/hash and cite its
locators. Public manufacturer PDFs are reference sources, with no
redistribution presumed. None of these proposals is hardware acceptance.

| Critical pairs | Small source acquisition and executable initial slice |
| --- | --- |
| BMS ×6 | Acquire TI BQ76952 TRM Rev B §§5.3.1–2 and exact installed monitor/config record. Check configured COV/CUV threshold plus tolerance against the independently authored, exact cell-specific allowed threshold interval. Compare delay only against documented selected-cell/pack requirements and declared timing basis. The monitor capability must never stand in for the installed configuration or cell limit. Six abstract designs have no known installed BMS. |
| Logger charge and chemistry ×2 | Acquire one selected cell revision and one exact charger datasheet/config. TI BQ25798 Rev C and Molicel INR-21700-P42A datasheets are primary source leads for a clearly labelled illustrative design; no part substitution into the frozen model. Compare worst-case per-cell CV to the selected chemistry/profile voltage window and charge temperature to its permitted operating window. Explicitly model cell count, balancing context and mode. P42A public revisions disagree on charge temperature. Pin the vendor-confirmed applicable revision; never make standard charge current a maximum. |
| Logger wiring ×1 | Acquire one terminal/connector and wire assembly's exact manufacturer current-vs-temperature rating at the stated gauge and number of loaded circuits; bind verified route and mounting. Compare simultaneous continuous conductor draw to the applicable lower current capability. Keep missing wire gauge, bundle and fault/interrupt coordination open. No generic ampacity. |
| Motor driver ×2 | Reuse STSPIN820 Rev 2 page 6 Table 2 and MC33926 Rev 16 page 6 §8.3 Table 5. Compare declared chip VS and VPWR steady-state operating envelopes under their matched reference/thermal conditions. Preserve distinct MC33926 transient duration. This covers motor-driver supply compatibility only; load, phase current and package/assembly thermal proof remain separate. |
| CAN ×2 | Reuse TCAN1051HGV pinned PDF page 8 recommended VCC/VIO table plus confirmed mode and endpoint. Add a VIO window check for the HGV port separate from VCC. Treat existing bus operating, data rate and termination evidence as separate; VIO evidence cannot establish any of those. |
| eFuse ×2 | Reuse TPS2660 original nameplate and configuration/current-limit sections for exact TPS26600. Use verified RILIM/program-mode applicability and a manufacturer guaranteed current-limit enclosure or the matching test-point bounds. Check that the applicable limit enclosure meets the authored protection interval. Budget current/time and pass-element thermal checks remain separate. No extrapolation from typical curve or TPS26602-only clamp. |
| Actual OR module ×1 | Reuse DR-RDN20 page 1 reverse-voltage and temperature/derating specifications. Under the exact dual-input module architecture, compare reviewed reverse stress across the non-driving declared input path to the published maximum, and keep sequencing and heat/current/load sharing open. No surrogate FET priority topology. |

These slices target the 16 missing critical design-family pairs. Candidate
classification must be reviewed against each pair after acquisition. Exact
model data for BMS, chemistry, charging and wiring are absent, so these
proposals cannot establish application coverage on the seven existing
designs. More eligible, noncritical families remain below the 95% threshold
even if all 16 critical pairs gain a candidate.

Primary source leads for the new acquisitions:
[TI BQ76952 TRM](https://www.ti.com/lit/ug/sluuby2b/sluuby2b.pdf),
[TI BQ25798](https://www.ti.com/product/BQ25798),
[Molicel P42A version 1.7](https://www.molicel.com/cn/wp-content/uploads/INR21700P42A_1.7_Product-Data-Sheet-of-INR-21700-P42A-80092.pdf)
and [P42A V3](https://www.molicel.com/wp-content/uploads/INR21700P42A-V3-80092.pdf).
Existing PDF pins are in `evidence/ev1/datasheets/manifest.json`.

## Recommendation

HOLD. The strongest counterargument is that targeted taxonomy discovery
reached every frozen pair and the reviewed fixtures demonstrate genuine EV1
execution with conservative failures and unknowns. That supports retaining
the implementation and overlay architecture. It does not close candidate
coverage, exact source semantics, or the reviewed-export evidence gap.

First fix reviewed export and independently freeze the logger source
boundary correction. Then add the compact shortlist/scaffold and reviewed
coverage inventory, acquire the narrowly scoped source slices, and rerun
the frozen verifier with the new holdout, expected omissions and unchanged
controls. Keep Phase 2 and the accumulated suite gated.

Run the bounded review probes from the repository root with the pinned
private PDF cache. These assert the observed defects at the reviewed heads
and should be revised to expect fixed behavior on a repair branch.

```sh
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-component-pdfs \
  python -B evidence/ev2/agent-guided-critical/reproduce.py
pdftotext -layout -f 1 -l 1 /tmp/ev2-component-pdfs/datasheets/R-78E-0.5.pdf - \
  | rg 'R-78E5.0-0.5|Input Voltage Range'
```
