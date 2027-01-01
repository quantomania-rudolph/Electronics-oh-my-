# Purchased-module and mechanical baseline critical review

**HOLD for expanded mechanical-first coverage.** Reviewed verifier PR #16
`ab5b9e86ad83abc4425dcff5aa0a508d01daf812` against the separate builder
PR #15 baseline `f787418d17a223aae43dccd0f8d3f3383419f5ab`. The
reference study's 15 eligible / 13 critical denominator and separate
six-critical-row actuator supplement stand. The historical 83/44 HOLD
stands. The OTS and actuator oracle files match their respective freeze
commits. No implementation, verifier files, or frozen criteria changed.

## Bounded replication and one missing assertion

- **Exact source replay.** The private Seeed V1.2 page reproduced its
  expected SHA-256 `9f33f2c4359f58b1845edca08f92757be788c1de09a2ec9949792d0f6e7dd4b2`.
  With the pinned Mean Well document, public B6 CLI returned native
  DDR input PASS at 24 V and FAIL at 37 V. In both cases it derived
  0.07 A and 0.35 W on the downstream 5 V fixture rail, and the total
  design remained blocked. No transceiver supply or bus check ran.
- **Pololu source replication limit.** Live 4039 returned 55,999 bytes
  and SHA-256 `1da00b9eb2ca9a83cc48e464100d144b8fd93e986aa36927ff16e57b5e2f9eab`.
  Live 2312 returned 55,725 bytes and SHA-256
  `e3dddffd6f7cb0c86d31c9bbe258f975037156d6645f36fa37746031f50b4c75`.
  Both differ from their frozen snapshots. Private originals were
  unavailable here. Live pages corroborate the relevant narrow table
  interpretation, including the 2312 note classifying 7 A as start inrush,
  and cannot stand in for pinned originals. No frozen-source Pololu replay
  is claimed. Keep exact bytes privately available to independent reviewers
  and distinguish harmless page-render drift from a newly approved source
  revision. No redistribution grant was established.
- **Engine-only force replay.** Preserving the original source pin with
  synthetic bytes blocked propagation. An explicitly synthetic in-memory
  evidence pin then exercised B6 with the verifier's unchanged arithmetic
  inputs and synthetic approvals. 200 N and 520 N propagated; B5 returned
  UNKNOWN / UNREVIEWED_DEMAND, with inclusion and violation diagnostics,
  respectively. Mutating the declared gain from 2 to 3 produced 300 N
  from 100 N. This confirms the engine consumes the declared gain. It
  neither derives instantaneous geometry nor independently reviews the gain.
- **Additional duty negative.** The existing 70/240 poison exceeds both
  constraints at once. Use 61 s on in a 244 s window. It satisfies 25%
  exactly and exceeds the separately frozen 60-second on-time limit.
  The scalar duty check returns PASS, and the report has no check for on
  time. This is a missing authored constraint, not an incorrect ratio
  comparison. Keep the narrow scalar PASS and make the combined duty
  verdict unresolved until both checks run. Add a converse negative that
  satisfies continuous on-time and exceeds the duty fraction, plus
  exact double-boundary and missing-window controls.

## Applicability and the force lineage gap

| Evidence or result | What it establishes and what stays open |
| --- | --- |
| Pololu 4039 carrier | The published VIN window is useful at its actual carrier input under regulated bench conditions and the battery restriction. The carrier's current/headline and logic-voltage rows require cooling, operating point, IN/IN logic thresholds and measured host levels/timing. DRV8256P VM/VREF silicon candidates cannot stand in for the black-box interface. A wrong-scope hit is a retrieval/catalog miss for the purchased module. |
| Seeed V1.2 | The exact snapshot documents the Arduino host family, SPI/DB9 interfaces and a 120-ohm termination change. Determine actual board population/modification and end location before binding it. The V_OBD path is distinct from host feed. Obtain exact board schematic/revision, approved nominal feed path and verified tolerance, host loading/logic levels, endpoint count, other terminators and cable/timing. No HGV pin claim transfers to this shield. |
| Victron and RECOM logger | The exact RECOM input window is a native authored check and separately appears as an exact guided candidate; production admission is still distinct. Keep the Victron model/revision fixed and storage/charge scenarios separate from normal discharge. Mode declarations should record disconnected loads, storage preconditions, exact charger/BMS configuration and measured applicable temperature, with unknowns kept explicit. |
| LACT12-12V-20 item 2312 | Verify installed identity and extension/retraction operating quadrant. The supplier publishes usable travel, nominal 12 V, dynamic axial capacity, static holding, duty and endpoint speeds as distinct roles. The 110 lbf conversion is a nominal equivalent of a published rounded quantity, not extra measurement precision. Preserve the separately authored conservative 480 N limit as a design requirement. The existing native supplier-only comparison tests a looser threshold. A separate demand between 480 N and the supplier bound should distinguish the two. |

EV1 B5 `checks.py:163–178,274–281` specifically requires a scoped
B1 assumption-backed requirement for a verified demand. The derived
`actuator-force` is a B3 output and the native check intentionally
has no qualifying requirement. More B4 precision or source approval
cannot supply the missing B5 admissible demand. Copying the propagated
force into a new assumption would lose reviewed lineage. Keep the B5
UNKNOWN intact. First demonstrate the narrow comparison through the
existing guided reviewed-derived path and its exact transitive lineage
receipt, scope, pinned supplier limit and reviewed geometry/load conditions.
Use independent proof for the separate 480 N design ceiling and supplier
capability bound. Retest wrong linkage/role, stale lineage after gain or
scenario mutation, and lost source pin. This would be a seeded test
admission until an independent reviewer approves the actual use.
There is no need to change B5 simply to turn the original fixture green.

The assumed ratio uses one instantaneous perpendicular geometry with
negligible friction. The physical graph connects rod to load, while the
base mount is optional and has no declared reaction path. The study
does not establish full-travel mechanical advantage, axial alignment or
absence of a singular geometry. Require reviewed geometry and load cases
over travel, directions and hard stops, support reactions, clevis/pin/
fastener ratings, off-axis loading, compression/buckling where applicable,
holding/fail-state behavior and load reversal. Establish powered motion
time under load, limit-switch/interlock behavior, duty fraction plus
continuous on-time, ambient and heat rejection. Electrical screening
against 7 A is a bench source capability question, not actual available
start voltage, wiring/contact/protection rating or permission to stall.
Endpoint speed points alone cannot rate an intervening profile.

## Smallest useful repair and source batch

1. Add the orthogonal duty controls and distinct design-force ceiling to
   the supplement with the existing oracle intact. Keep duty, travel,
   load path, speed, and startup checks explicitly separate.
2. Add exact module candidate sources in mechanical-first order. Start
   with the 2312 axial dynamic force, stroke and two duty limits under
   exact conditions. Acquire its actual mount/clevis data and OEM
   load-speed/thermal evidence before admitting a structural or cycle
   performance check. Add 4039 bench VIN and matched external logic as
   module constraints, plus Seeed exact board revision/termination and
   Mean Well G-5 input-window retrieval. Leave any supply tolerance
   absent from authentic module documentation open.
3. Rerun the same frozen denominators against the expanded pin. Label
   native authored comparisons, discovered candidates, test-only guided
   admission and actual application separately. The initial study's
   6/15 completion includes distinct deterministic arithmetic and
   authored checks, while 6/15 discovery describes relevant exact cards.
   Equal totals do not make those sets interchangeable.

The strongest argument for advancing is the successful public EV1
execution and honest UNKNOWN boundaries, plus exact source-backed paths
that can be added narrowly. These results support keeping the baseline.
They leave the major module-level constraints and guided force admission
open, so withhold acceptance. Layer 2.5 simulation and Phase 2 remain
out of scope. My earlier source packs were outside this approval scope.

## Reproduce

Prepare a detached builder worktree at `f787418d17a223aae43dccd0f8d3f3383419f5ab`.
Copy `actuator.py` and `study.py` from the verifier commit into its
`evidence/ev2/reference-design-study/`. Use the original private EV1 PDF
cache and the hash-matching Seeed page. The bounded probe needs no
Pololu source because the mutation is explicitly synthetic.

```sh
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-component-pdfs \
EV2_REFERENCE_HTML_DIR=/tmp/ev2-robot-review-src \
EV2_REFERENCE_STUDY=/workspace/ev2-robot-build/evidence/ev2/reference-design-study \
python -B evidence/ev2/reference-critical-review/reproduce.py
```

Supplier references for independent acquisition:
[Pololu carrier](https://www.pololu.com/product/4039/specs),
[Pololu actuator](https://www.pololu.com/product/2312/specs),
[Seeed shield](https://wiki.seeedstudio.com/CAN-BUS_Shield_V1.2/).
