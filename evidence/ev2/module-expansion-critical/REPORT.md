# Critical review of the mechanical/module expansion

Reviewed builder #15 `9c2f998edad84761eb5de36dd16dea7b5ca8630d`
and verifier corrective #16 `147a664d5076a0e83d750d15a89e9ef67be03ae0`.
Recommend retaining the scoped candidate expansion and **HOLD for
checkpoint acceptance or field admission**. Review oracle froze at
`56548a0b766f4289a5bd19b9a099181444a4649c` before API execution.
The corrective report uses the earlier baseline and is independent evidence
for orthogonal duty and reviewed-derived force, with test-only receipts.
It does not validate the expanded catalog or replace any frozen denominators.
I excluded my inherited component source interpretations from this review.

## Independently exercised evidence

- Private source fetches hash-matched Thomson, ROBOTIS, Victron, Mean Well
  HDR-60, DDR-60, DRC-100 and NPB-120. Pin validation rejected fresh Pololu
  4039 and 2312 files. The latter did not match either the expansion's
  exact snapshot requirement or the frozen retrospective fixture; no
  re-pin. Glimpse-level public product confirmation does not reconstruct
  approved bytes. No complete manufacturer reimport or Pololu guided
  admission is claimed.
- Pinned Thomson PDF page 19 confirms 1.7 kN dynamic, 18 kN only at full
  retraction, 100–1000 mm order span in 50 mm increments, 25% full-load
  duty at 25 °C for B017, 1.2 mm end play, and the HD24 18–32 V DC window.
  Note 5 excludes supply PWM. HD24-B017 is a voltage/load prefix, not an
  exact order code for stroke and mounting. Require exact order options
  and verified fixture conditions, as the cards specify.
- Mean Well DRC-100B source keeps CH1 load current and CH2 charger current
  distinct and requires their combined power budget. NPB-120-24 target
  range checks configuration only; it does not authorize battery chemistry
  or pack charge. HDR-60 AC-frequency and DC-input checks require
  separate power regimes. Victron charge/discharge current cards require
  exact BMS, charger when relevant, and conditions. ROBOTIS W350-T
  excludes the -R bus and its serial range is a screen, not a supported
  discrete rate list. A value within the numeric span does not establish
  actual protocol compatibility.
- The fresh knowledge import reproduced both dependency and reference
  packs byte-for-byte. Modern Robotics LICENSE and Python core matched
  the pinned MIT SHA-256 files. Its six functions remain references, not
  registered adapters or executable interval relations. They need axes,
  frames, Jacobians/inertias and the actual vector operating point. The
  four EDG dependencies re-imported from exact expression anchors. They
  are electrical templates for positive load sum, sink-window intersection,
  diode-drop difference and selected-path identity. They cannot infer
  connected participants, conduction or sharing. No claim of physically
  qualified dependency application is made.
- `reproduce.py` passed 21 finite comparator and 21 missing-input checks
  spanning mechanical and electrical regimes. Ten guided checks on the
  pinned Thomson PDF exercised dynamic gold/boundary, over-limit and
  negative magnitude, crossed role, stale lineage, changed source,
  wrong variant, and static exact/missing/extended context. Dynamic 1700
  PASS, 1701 and -1 FAIL. Wrong role, lineage, source and variant remained
  UNKNOWN. At 5000 N the retracted static fixture passed, missing
  context was UNKNOWN and extended was N/A. All overall reports were
  blocked. Two scoped builder tests also passed. No false-safe output
  was observed for any untouched candidate in the reviewed controls.

## Material follow-up

1. **Exact-model intent can be displaced in named discovery.** With
   `per_family=1`, `Pololu-4039 motor supply` in `motor` returns the
   STSPIN820 chip rule EOM-R-400001 and hides the exact carrier EOM-R-500048.
   `DDR-30G-5 configured output voltage` in `conversion.regulator`
   returns generic EOM-R-200014 and hides exact EOM-R-500003.
   `discovery.py:79–85` orders directness and lack of variant restriction
   ahead of lexical relevance. That preserves a generic lane but can
   invert explicit SKU intent. Put exact part/variant matches in a short
   separate lane before the generic family shortlist, then preserve the
   current behavior for broad intents. Retest both at the original cap
   and report source-backed relevance, not category presence.
2. **The importer verifies provenance and an anchor, not the manual numeric
   projection.** In a temporary one-row subset, changing Thomson 1700 N
   to 17000 N in the manifest still compiled with identical cited bytes
   and locator. The mutated candidate accepts 1800 N; the shipped
   candidate fails. This is not a defect in the shipped ceiling or a
   bypass of candidate admission. It is a meaningful mutation that the
   anchor-only importer cannot detect. Keep cap projections candidate
   until independent row/column, transformation and condition review.
   Add one typed cell/transform assertion per high-consequence copied
   limit where extraction is stable, and retain independent proof for
   manual rows. Generate numeric tests from independently frozen vectors,
   not only the manifest-declared upper endpoint.
3. **Keep conservative and screening policies visibly distinct.**
   489 N is a conservative projection of 110 lbf. The 480 N design cap
   remains a separate authored requirement. Similarly 11.81 in
   (0.299974 m) is a source projection; the frozen study used conservative
   11.8 in (0.29972 m). A separately frozen demand between those values
   would distinguish them. The 60-second cap EOM-R-500076 is an option
   adopted from the one-in-four illustration, not a universal vendor
   maximum across arbitrary cycle bases. Its explanatory condition does
   narrow scope, but the record is mechanically automatic like a source
   rating. Make the explicit design-policy selection visible in the card
   and use a named policy or reviewed design requirement for activation
   before promoting it. Require both independently checked duty terms.
   The Thomson 125 mm span probe passing is expected for a span screen;
   the discrete ordering grid and installed stroke remain prerequisites.
4. **118 describes structural candidate signatures.** Independent import
   produced 118 groups, four dependency records and the separate
   reference view. Those groups include 76 added projections, largely
   replicated comparison shapes for distinct exact variants and scenarios.
   The structural hash includes concept and variant pins, so it cannot
   detect same-meaning projections authored with fresh concept IDs.
   No evidence of 118 independent physical laws or of all 118 admitting
   application follows. A rule family × module × condition census and
   explicit normalized role/variant comparisons are more useful than a
   count target. Named retrieval still has only 60/83 previously scored
   eligible pairs with new hits unscored, while text top-K declined;
   source coverage remains a separate unresolved gate.

## Next highest-yield mechanical work

1. Pick one exact mounted OTS linear axis and demonstrate a reviewed
   geometric/load derivation across its travel. Include instantaneous
   lever arms, sign and singularity, support reactions and margin.
   Reuse the standard fulcrum operation for declared positive gain and
   add a narrowly reviewed adapter only for an unavailable computation.
   Couple it through existing exact transitive lineage to separate
   supplier capability and design ceiling comparisons.
2. Obtain actual load-speed/duty/thermal evidence, actual mount/pin/
   fastener data and axial/off-axis limits. A first supported mounting
   calculation can compare known reactions against an exact manufacturer
   part/interface rating with explicit boundary assumptions. Do not infer
   usable speed from endpoints or stall torque. Add loaded cycle time,
   separate on-time/fraction, clearance and motion-end checks.
3. Next prioritize one exact transmission torque/speed/efficiency path
   and a connected bearing/shaft/load case. The taxonomy has entries for
   transmission, bearings, fasteners and dynamics but those strata lack
   direct executable constraints here. Start with a simple reviewed scalar
   relation and explicit support assumptions. Keep the vector dynamics
   references discoverable until a reviewed frame-aware method exists.

## Reproduce

Use the exact builder checkout plus this review directory. Keep source
originals in a private cache. The script verifies the exact Thomson PDF
and rejects any present mismatched supplier originals.

```sh
python -B evidence/ev2/module-expansion-critical/reproduce.py /tmp/ev2-expansion-critical-src
EV2_EXPANSION_PDF_DIR=/tmp/ev2-expansion-critical-src \
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-component-pdfs \
  python -B Engineering-Verification/EV2/pilot/expansion/test_expansion.py \
  ExpansionTest.test_typed_predicates_and_search \
  ExpansionTest.test_guided_mechanical_boundary_with_private_manufacturer_bytes -v
```

The knowledge replay used `import_knowledge.py --edg /tmp/ev2-edg
--modern /tmp/ev2-expansion-critical-src/modern
--manufacturer /tmp/ev2-expansion-critical-src
--out /tmp/ev2-expansion-critical-rebuilt` and compared both emitted
files using `cmp`. Stage exact Modern Robotics LICENSE and core.py
as specified in its knowledge manifest. Public snapshots may change;
the reported match refers to the bytes checked in this review. No
redistribution grant was established for vendor originals.

No production files, frozen labels or denominators changed. The full
suite and expanded reference matrix remain the verifier's assignment.
