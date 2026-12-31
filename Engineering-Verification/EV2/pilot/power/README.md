# EV2 Phase 1 power and protection pilot

Worker 2 scope for [Issue #8](https://github.com/quantomania-rudolph/Electronics-oh-my-/issues/8).
Base `6374fcbffdc5ec013d9054a22197c0fa1661010f` fixes the
`ev2.catalog@1` import interface. The accepted EV1 baseline is
`1760429c3bdd69829633ecfed6a98b1c122c6202`. Git ancestry shows that the
six-model test-drive head `b09e07fee43b1ff701873e130d93c3c89def2958` is
included in that accepted baseline. GitHub still lists PR #7 itself as open.

## Inputs and dispositions

[sources.json](sources.json) pins revision, exact path, bytes and SHA-256
for every input and audited reference. The included notices apply to the EDG
and fitcalc material, respectively. Reimport reads bounded local bytes and
checks every pin before parsing. EDG is parsed as Python syntax with selected
methods and a finite set of comparator forms. fitcalc uses a bounded,
source-specific parse of the ratio table and the hard-overstress branch.
Reimport never imports or executes either upstream package.

| Selected inventory | Included as candidate | Deferred from execution | Duplicate |
| --- | ---: | ---: | ---: |
| EDG BSD-3-Clause, exact five files and six methods | 14 | 3 | 0 |
| fitcalc MIT, selected ratio and stress branches | 1 | 11 | 0 |
| Total | 15 | 14 | 0 |

All 15 are adaptations. No manual threshold or direct vendor rating was
imported. The catalog labels included rules `candidate`. The 14 deferred
source expressions have trace-level `rejected` dispositions and exact
citations, because v1 `quarantined` requires an executable local target.
The vocabulary contains 26 proposed concept records and 30 observed operand
dispositions. Raw source expressions remain unresolved alias tokens until
review. The 56 vocabulary import admissions do not count as rules.

- EDG rules 200001–200006 adapt `VoltageLink.contents` for forward voltage
  containment and aggregate current plus four distinct reverse-capable link
  checks. Source/sink describe the forward roles. In reverse the forward source
  draws current and the sole declared reverse source supplies it. The intended
  operands preserve the source assignments: intersect every sink voltage
  envelope, add simultaneous forward loads, and keep reverse draw and its
  provider's current rating separate. The reverse guard requires declared
  connectivity, one declared reverse source and qualified absorption.
- EDG rules 200007–200008 apply only to their respective power merge classes.
  The diode path ceiling is maximum diode-side input less minimum validated
  diode drop; it may equal the minimum direct-path voltage. The diode-and-FET
  priority source check instead requires strictly separated input envelopes.
  Both comparisons consume explicitly reviewed endpoint projections.
- EDG rules 200009–200014 cover battery output window and discharge coverage,
  fuse trip and hold rating selection, fuse voltage rating and regulator output
  window. A fuse selection window is a design requirement. Trip and hold ratings
  require matching conditions and are distinct from load current. The voltage
  check is an amplitude check for the selected DC rating; interrupting capacity,
  trip time, harness faults, pulse/recovery behavior and simultaneous effects
  require separate evidence and checks.
- fitcalc rule 200015 adapts the hard DC power overstress decision. An applicable
  positive rating makes the ratio predicate exactly equivalent to a comparison
  against rated power. The model supplies nonnegative dissipated power and a
  rating that applies at the actual local thermal and mounting conditions.
  Custom warnings, fitcalc's default fraction and generic linear derating are
  excluded. This rule does not evaluate transient mean power, thermal networks
  or ambient/junction limits.

The selected EDG `within` model checks whole finite nonempty envelopes,
including equality at both ends. Catalog overlap is `conservative_fail` to
match that source behavior. Absence of bounds stays UNKNOWN. EDG ideal/unbounded
defaults or an empty range are outside this adaptation. All selected rules
are scoped to a qualified steady-state DC case. Source code supplies predicate
semantics; the required scenario, ratings and reviewed numbers for an actual
part or system come from its own design/evidence. No source part variant is
implied by an EDG class. Typed scope/roles and condition names here are
proposals for foundation integration, including exact part/scenario matching.

The EV1 fetch entry point verified eight original PDFs and skipped the two
flagged files. Offline inspection of the pinned TPS2660 original showed
separate recommended, absolute maximum and reverse polarity applicability,
including the RTN configuration. The DDR-30 and R-78E manuals use conditional
derating graphs; the DR-RDN20 original distinguishes its reverse voltage
rating and thermal derating. Those source families remain separate from the
executable generic checks; no vendor PDFs or curve values are distributed.
MF-R was among the flagged files; no original MF-R values were used. Space
policy documents, manufacturer curve digitization, unverified connector
ratings and charger program defaults were outside this selected inventory.

## Reproduce

From the repository root, with Python 3.11+ and the EV2 requirements installed:

```sh
pilot=Engineering-Verification/EV2/pilot/power
git clone https://github.com/BerkeleyHCI/PolymorphicBlocks.git /tmp/ev2-edg
git -C /tmp/ev2-edg checkout --detach ba2695cd835ef0c1797ebc546ebd2e99faa338d8
git clone https://github.com/rveen/fitcalc.git /tmp/ev2-fit
git -C /tmp/ev2-fit checkout --detach 1a4067de2536a12ed19ab4ef78a4c1991364ca28
python -m pip install -r Engineering-Verification/EV2/requirements.txt
python evidence/ev1/datasheets/fetch_datasheets.py --output-dir /tmp/ev2-power-datasheets
EV2_POWER_EDG=/tmp/ev2-edg EV2_POWER_FITCALC=/tmp/ev2-fit PYTHONDONTWRITEBYTECODE=1 python "$pilot/test_power.py" -v
python Engineering-Verification/EV2/catalog.py validate "$pilot"/packs/*.json
python Engineering-Verification/EV2/catalog.py import "$pilot"/packs/*.json
sha256sum "$pilot"/packs/*.json
```

Six scoped methods passed, including the fitcalc source locator regression. They exercise the CLI importer twice against the
pinned originals and compare byte equality to both committed packs. They also
test source hash and size poison, catalog counts, duplicate signatures and
pack ordering. Catalog CLI validation returned `valid:true`. Both imports
used real catalog mode.

- Component SHA-256 `5d3f2eb5d8a2d05bcac6536e28e058e2833020f0c92f820855d1ddf5f96a0e76`
- Vocabulary SHA-256 `c856f2f94671c42221f990f0e9f2cf18a8f52db5c7f169fad2346ef54644a984`
- Semantic bundle SHA-256 `ab5c31d13b4aef8c4271ae7420b05f8ef9d92a0a6a1ba8f289e9b5ec7a3fefd0`

The first scoped test run exposed a fixture directory creation error for a
root-level pinned file. The fix made creation idempotent. Labels and emitted
packs were unaffected.

## Oracle and independent review handoff

[test_power.py](test_power.py) records synthetic case inputs and fixed labels
independently reasoned from the upstream predicates. It verifies 15 gold PASS,
15 poison FAIL, 14 boundary PASS and one strict boundary FAIL with the actual
EV1 exact comparator and an audited reduction of the corresponding upstream
operator. For example, forward load enclosures 0.3–0.5 A and 0.4–0.6 A sum to
0.7–1.1 A and fit a 0–1.25 A source window. For the diode path a 5.0 V
maximum input less 0.2 V minimum drop gives a 4.8 V ceiling, which fits a
5.0 V direct floor. A 5.0 V high floor and low ceiling fails strict priority.
A 0.251 W upper bound at a 0.25 W applicable rating exceeds unity.
The harness tests 30 missing-operand results and four missing reverse
applicability flags using EV1 B5's diagnostic paths. The differential is
against static upstream operator semantics on finite comparable intervals
and points, plus the exact positive-rating ratio identity. It does not run
the EDG compiler or fitcalc thermal/report paths.

Requested Worker 3 review at the frozen PR head includes both import paths,
all 15 source adaptations and 14 deferred dispositions. Review focus includes
sign and source/sink reversal, the exact diode/drop and priority projections,
battery capacity quarantine, distinction between fuse threshold/specification
and circuit demand, and the scope of the fitcalc rating. Review should verify
that case labels cover the source meaning independently of the implementation.
[Worker 3 reviewed the original PR head](https://github.com/quantomania-rudolph/Electronics-oh-my-/pull/13#issuecomment-8247071262).
The review covered those 29 expressions and reported 46 additional comparator
trials. This revision corrects both reported locator errors. Deferred
`V/Vmax` anchors at line 118 and admitted-to-pack `P/Pmax` anchors at line
120. The `P/Pmax` rule also cites lines 225–230 for the absolute-value,
ratio and hard-overstress operations. Predicate and case labels are identical
to the reviewed head. Rule activation still requires verified binding.

### Foundation acceptance cases

| Scope | Evidence-backed state | Expected binder behavior |
| --- | --- | --- |
| 200003–200006 | Reverse capability exists, and reviewed scenario evidence proves no reverse driver is driving | Reverse comparison is inapplicable in this scenario. |
| 200003–200006 | Capability is declared, but driving state or incidence is unknown | Applicability is UNKNOWN. Keep the obligation open even when forward voltage is already available for 200005. |
| 200003–200006 | One reverse driver is active on the exact net and the forward-source port is a verified absorber in that scenario | Evaluate with that driver's voltage and, for 200006, its current capability and the absorber's draw. Bind the actual reverse voltage hull from reviewed scenario lineage. |
| 200003–200006 | A driver is active and support is missing or incompatible, or more than one driver can be active | Surface an unresolved or violated topology/capability obligation. An active driver does not become inapplicable through an empty/default voltage or missing rating. |
| 200015 | Signed dissipation of −11 W and a valid 10 W rating for the same subject and conditions | A reviewed magnitude derivation yields 11 W and the comparison fails. A raw signed value is incompatible. |
| 200015 | 0 W and zero rating, missing rating, or an interval whose lower rating bound is nonpositive | No verified comparison. Positive lower endpoint is required over the whole enclosure. |
| 200015 | The positive rating comes from another variant or thermal/mounting condition, or the domain guard is merely asserted | Keep the obligation unresolved until reviewed applicability and lineage establish both operands. |
| 200015 | Nonnegative magnitude enclosure and applicable positive rating enclosure with verified lineage | Compare the upper magnitude with the lower rating. Equality is allowed. |

The reverse capability and cardinality requirements are independently deferred
EDG topology obligations. The catalog conditions identify required evidence,
while the frozen importer has no scenario binder to establish it. The fitcalc
domain uses exact arithmetic after evidence checks and excludes fitcalc's
warning thresholds and temperature fallback policies.

Send Worker 1 the concept proposals for forward rail voltage, sink operating
voltage, aggregate current demand, forward source current capability,
regulator/battery output voltage and dissipation rating. They may overlap
with component-worker concepts. Preserve the distinction between shared-rail
scope and device pin scope, operating vs stress voltage, reverse
driving vs absorption, trip vs hold and time basis. Current local signature
check found zero duplicates. Cross-worker collision review is pending.
The fitcalc capacitor polarity branch is a component-worker candidate.

Open integration risks include trustworthy reviewed lineage for assembled
sink intersections, summed demand, endpoint projections and topology/current
direction. At the frozen contract revision the CLI validates/imports inert
packs. It cannot run EV2 binding, admission, variant/condition translation,
or replay on the six EV1 designs. B5's existing full check path requires
verified admissions and cannot promote these unreviewed derived inputs.
The scoped tests do not establish an EV2 runtime verdict or checkpoint.
