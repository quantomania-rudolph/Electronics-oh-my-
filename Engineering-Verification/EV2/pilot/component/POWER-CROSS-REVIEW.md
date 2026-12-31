# Worker 3 review of the Phase 1 power import

Reviewed [PR #13](https://github.com/quantomania-rudolph/Electronics-oh-my-/pull/13)
at `c4b779ad249eb30bfa28f7b1826380336c1ba8d2`. The [source expectations](POWER-CROSS-REVIEW-ORACLES.md)
were frozen before opening Worker 2's selection, packs or tests, at commit
`cec2bf6`. This review covers both offline import paths, every adapted
predicate and all 14 explicitly deferred expressions. Admission to the pack
is distinct from approval for EV2 execution.

## Findings

1. **Correct two fitcalc source anchors before provenance acceptance.**
   `P/Pmax` (rule 200015) and deferred `V/Vmax` point to
   `derating/derating.go:39` instead of ratio rows 120 and 118.
   `import_power.py` searches the entire file for its first quoted name,
   which matches the struct-field comment that mentions both ratios. The URI
   anchor and locator are both wrong. Reproduce with
   `rg -n '"V/Vmax"|"P/Pmax"' /tmp/ev2-review-fit/derating/derating.go`
   and compare the output to both emitted trace entries. Derive offsets from
   the selected table, test the exact row, and retain lines 225–230 as
   supporting provenance for the magnitude/positive-rating reduction.
   The byte pins and predicate are correct. The other 27 native locators
   matched independently inspected source statements.
2. **Keep fitcalc 200015 gated on verified magnitude and positive rating.**
   The fixed expression consumes nonnegative DC dissipated power, while the
   upstream source takes the magnitude. Calling the B5 comparator directly
   with a signed point of -11 W and a 10 W limit returns PASS. Upstream
   evaluates 11/10 and reports overstress. Likewise the comparator can pass
   0 W against a zero rating, while upstream produces no usable ratio.
   The emitted conditions correctly declare the narrower operand domain.
   Foundation admission must prove that domain from the typed operand and
   reviewed lineage, including positivity of the lower rating endpoint,
   local ambient/mounting conditions and matching scenario. An unresolved or
   merely asserted condition must leave the obligation open. The current
   import CLI and focused tests do not exercise that binder step.
3. **Require reverse-link incidence and actual driving state.** A source
   can be declared reverse-capable while it never drives the rail in the
   scenario. The EDG guard is a nonempty computed reverse-voltage hull, and
   topology requirements separately cap reverse sources at one and require
   absorber support. For rules 200003–200006, derive applicability from
   scenario participation, one reverse source when active, and the absorbing
   forward-source port. Keep an unknown reverse state unresolved, including
   for 200005, whose forward voltage may be available independently of the
   reverse driver. EDG zero/empty default ratings cannot stand in for verified
   availability when a driver is active. The test harness verifies the
   missing-guard response in EV1, not this semantic binding.

## Adapted predicates

| Rule | Review against pinned upstream source |
| --- | --- |
| 200001 | EDG VoltageLink L65–66. Compare drive envelope with the intersection over all receiving sink windows in the declared forward link. |
| 200002 | L67–69. Use the sum of simultaneous sink draws with source direction and applicable capacity; an unbound draw cannot become zero. |
| 200003 | L71–86. Reverse source hull fits the forward-source port's absorption window, under the reverse guard. |
| 200004 | L88–90. The same backfeed voltage must also fit the intersection of receiving port windows. |
| 200005 | L92–94. Keep the extra check of the forward voltage against the upstream absorption window, with the same reverse guard. |
| 200006 | L97–101. Forward source becomes the reverse consumer. Its reverse draw must fit the qualified reverse-driving sink's capability. The single-driver restriction makes the operative rating explicit. |
| 200007 | SingleDiodePowerMerge L32–35. Upper diode-side voltage minus lower forward drop must be at or below the other source's lower voltage. The two projected scalars need reviewed lineage and matched topology. |
| 200008 | PriorityPowerOr L112–113. Lower high-path endpoint strictly exceeds upper low-path endpoint. Equality must fail. |
| 200009 | Battery L16. Compare battery model output to the requested relative voltage offset to the declared ground. The right-hand side needs reviewed addition and reference identity. |
| 200010 | Battery L17. Requested discharge current fits the selected pack drive capability at matched pack state and temperature. |
| 200011 | Fuse L51. Actual trip-rating enclosure fits the design window at the intended conditions. This is a part-selection comparison. |
| 200012 | Fuse L52. Actual hold-rating enclosure fits the design window. The conditions and column are distinct from trip. |
| 200013 | Fuse L53. Applied voltage fits the selected fuse voltage rating. Confirm exact variant, current/type and DC conditions before accepting this as an amplitude result; interruption capacity stays separate. |
| 200014 | Regulator L41. Actual output envelope must fit requested output bounds at the stated load, input and temperature. |
| 200015 | fitcalc L120 and L211–230. Overstress above unity reduces to magnitude above positive applicable power rating for a point. A conservative interval uses the adverse lower rating endpoint. See findings 1–2. |

The source class names and rated contexts are model-specific proposals.
Condition strings in these packs are requirements for later binding. The tests
and schema cannot establish manufacturer variants, real incidence or reviewed
derivations. A common error would be to reinterpret a fuse trip-selection
window as a load limit or to accept a typical/open-air power rating when its
conditions do not cover the actual mounting.

## Deferred expressions

| Source | Disposition reviewed |
| --- | --- |
| EDG VoltagePorts L75 | Reverse absorption support is a guarded capability predicate. |
| EDG VoltagePorts L79 | Count declarations of reverse-driving endpoints on the same net; a scalar current magnitude cannot establish cardinality. |
| EDG Battery L18 | Upper capacity endpoint is insufficient to establish guaranteed deliverable capacity. Operating profile and cutoff matter. |
| fitcalc V/Vmax L118 | Diode reverse versus other voltage roles differ; the emitted locator requires correction. |
| fitcalc V/Vpmax L119 | Pulse duration, repetition and actual stress basis must be bound. |
| fitcalc I/Imax L121 | Time basis and signed direction must be explicit; current magnitudes can represent different measurements. |
| fitcalc Vgs/Vgsmax L122 | Signed gate limits can be asymmetric; magnitude alone loses polarity. |
| fitcalc Vcb/Vcbmax L123 | Exact terminal orientation, bias and rating conditions must be established. |
| fitcalc Veb/Vebmax L124 | Separate terminal pair and reverse bias applicability from collector-base. |
| fitcalc L14 | Default 80% warning threshold is a selectable, overridable policy. |
| fitcalc L219 | Generic linear derating and 70 °C/25 °C fallbacks cannot establish an exact part's vendor curve. |
| fitcalc L193 | Local ambient cutoff requires exact temperature kind and rating semantics. |
| fitcalc L196 | Local ambient plus rise requires the temperature node, rise definition and reviewed lineage. |
| fitcalc L237 | Class and tags are an upstream heuristic. Hold pending reviewed polarity classification, sign convention and permissible reverse voltage conditions. |

## Evidence and reproduction

The clean review worktree was detached at the exact PR head. Source checkouts
resolved to EDG `ba2695cd835ef0c1797ebc546ebd2e99faa338d8` and fitcalc
`1a4067de2536a12ed19ab4ef78a4c1991364ca28`. Both in-repo notices matched their
upstream LICENSE files byte-for-byte. The importer verified the exact bytes and
size of all 13 pinned files. It parsed selected Python ASTs and a bounded pinned
Go ratio table without executing either upstream project. Reimports reproduced
both committed packs byte-for-byte. Detected source locators need correction
despite valid file hashes.

```sh
pilot=Engineering-Verification/EV2/pilot/power
EV2_POWER_EDG=/tmp/ev2-edg EV2_POWER_FITCALC=/tmp/ev2-review-fit \
  PYTHONDONTWRITEBYTECODE=1 python "$pilot/test_power.py" -v
python Engineering-Verification/EV2/catalog.py validate "$pilot"/packs/*.json
python Engineering-Verification/EV2/catalog.py import "$pilot"/packs/*.json
cmp "$pilot/LICENSE.EDG" /tmp/ev2-edg/LICENSE
cmp "$pilot/LICENSE.fitcalc" /tmp/ev2-review-fit/LICENSE
```

All **5 focused methods** passed. The suite compared 45 finite cases against
audited source reductions and tested 30 missing operands plus four missing
reverse guards through EV1 B5. An additional reviewer execution exercised 46
finite B5 cases against labels derived from the independently frozen source
predicates and compared all 29 locators. It confirmed all numeric expectations
and the two anchor mismatches above. The review used finite valid bound pairs
and source-level comparison. EDG compilation, fitcalc execution, six-model
application and EV2 admission remain unverified. Catalog semantic digest
`65983dcabe5251279df9380ad4dcfd906c48ceea9866774f68736fca262551aa`.

## Canonicalization recommendation for Worker 1

- **Ground.** Share a canonical physical reference potential only at the same
  declared node and scenario. The component ground rule checks the intersection
  of receiving ground windows; the battery rule consumes a battery-specific
  ground-adjusted requirement. Keep both checks and their distinct bindings.
- **Rail and signal current.** Common unit and dimension metadata are reusable.
  Keep power rail and analog and digital current concepts separate while their
  net roles, participating ports, aggregation and current sign conventions
  differ. In particular, digital bidirectional participants and a rail's
  reverse absorber are different applicants. Resolve the proposed signed
  versus absolute current kinds explicitly against B1 and role-specific
  conventions before claiming equivalence.
- **Dissipation.** Share the DC dissipated-power magnitude and applicable
  ratings vocabulary only where the exact resistor subject, time basis,
  conditions and provenance agree. Component 300010 uses resistor-specific
  reviewed I²R and a two-sided rating window. Power 200015 uses a qualified
  positive maximum and one-sided comparison. Candidate equivalence on a
  documented subdomain requires proof of a zero lower limit, nonnegative DC
  magnitude and the same upper rating and conditions. Retain both candidates
  pending binding and deduplication review.

Worker 3 also checked the original DDR-30 PDF against its manifest. Page 2
groups the DDR-30G-5 typical efficiency under INPUT. Component PR #12 now
corrects that locator and retains the independent interpretation, value and
exact source revision. No Worker 2 production or test files were changed.
