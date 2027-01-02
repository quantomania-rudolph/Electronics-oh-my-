# Track B electromechanical relations

Based on PR #15 `9c2f998edad84761eb5de36dd16dea7b5ca8630d`.
PR #16's [exact-source follow-up](https://github.com/quantomania-rudolph/Electronics-oh-my-/blob/e1195b18797866100d4636bebd915efdf0fe6cc7/evidence/ev2/reference-design-study/SOURCE-FOLLOWUP.md)
remains separate. Its numeric-projection finding motivated a typed row
check for the new fuse candidate. The historical gates and oracles stand.

| Stratum | Added | Scope |
| --- | ---: | --- |
| B3 dependency templates exercised through B4 | 4 | Signed drive-port power, positive supply current from electrical power, forward converter output/loss, thermal node temperature from applicable rise |
| Conditional compatibility predicates | 1 | DC interrupting capability for exact Littelfuse 0297010.WXNV under the source's 32 V DC basis |
| Exact part profiles | 1 | 0297010.WXNV series row and exact ordering page |
| Reference-only entries | 14 | Drive, gear/inertia, screw and belt, braking, thermal and protection evidence |
| Supplier evidence requests | 7 | All `not_contacted` |

The four dependency projections consume explicit input slots and produce
typed engineering values using existing EV1 operators. They are candidates
for independently reviewed use. They add no new solver or physical law.
Their fixture arithmetic is real EV1 execution. Their hypotheses are
synthetic. The fuse comparison produces a narrow rule outcome and performs
no current-time coordination or assembly certification. The combined
catalog has 119 candidate invariants, up from 118. Nothing in either pack
is promoted to production admission.

## Physical boundary and worked software chain

For a declared load of 100 N and a separately reviewed positive gain of 2,
the native fixture computes 200 N with the existing fulcrum operator.
Converting shaft demand to electrical draw is a separate step. The current
EV1 standard operator set lacks a torque–speed product, motor constitutive
equation, reflected inertia and direction-dependent gear efficiency. The
fixture explicitly supplies 60 W at the converter input as a separate
synthetic design datum. At a declared applicable 0.8 efficiency, B6
computes 48 W downstream and 12 W loss. At the same device boundary and
24 V, the downstream draw is 2 A. The graph explicitly binds the 48 W
producer to the current-demand relationship. None of these operating
values establishes prospective fault current, conductor ampacity,
interrupting ability, clearing time, fuse pulse life or qualified operation.

An actual use needs exact mechanical load and speed, direction, continuous/
cyclic regime, motor constants for winding conditions, gearing, controller
mode and an efficiency enclosure. Declare positive terminal voltage and
current into the drive when sourcing. A negative measured signed port
power denotes energy export at that port. Establish whether a battery,
braking resistor or controller accepts that energy before any sizing
credit. Multiplying independent extrema encloses steady DC quantities;
for PWM average power use a valid simultaneous time-domain source.

## Manufacturer and reusable-source evidence

[source manifest](sources.json) identifies revision or byte-snapshot
identity, URL, byte size and SHA-256. The MINI source verifier extracts
current and DC test voltage together from physical PDF page 1, verifies
the revision header and exact 10 A nominal series row on page 2, and
separately requires the exact manufacturer ordering page. The EV1 identifier
`LF-0297010.WXNV` preserves the source SKU `0297010.WXNV` with an
alphabetic prefix required by EV1. Changing 1000
to 10000 A or 32 to 48 V in the manifest fails import. 10 A identifies
the series row. It does not establish continuous current capability
under the installation conditions. 32 V DC is the supplier test basis,
not approval for arbitrary supply, fault or transient regimes. Use
reviewed prospective fault current under that exact applicable basis.

The dependency source is the exact existing EV1 B4 MIT implementation
at the builder base. WPILib's pinned BSD-3-Clause examples are
source-only. No code executed and motor constants were not imported
as manufacturer ratings. Oriental Motor and Littelfuse guidance are
reference-only, with no copied tables, curves, or numerical derating
recommendations. The exact TI, Thomson and Victron originals retain
their earlier byte pins. Manufacturer originals remain private and no
redistribution grant was established. Public HTML snapshots may drift.
The importer refuses substitute bytes. No flagged/quarantined PDF was
retrieved or opened.

## Handoff on unsupported relationships

- **DC motor/gearhead.** Model terminal voltage as winding drop plus
  back EMF, and relate torque to armature current only in a reviewed
  motor model. A gear ratio changes shaft speed and torque oppositely.
  Shaft-referred inertia uses the square of the appropriate ratio.
  These need an exact direction and efficiency, winding temperature
  and applicable motor constants. No stall/no-load interpolation.
- **Linear actuation.** Wheel, belt or screw displacement and force
  depend on pitch/radius, load direction and transmission losses.
  Mechanical power needs a force/speed product or torque/angular-speed
  product with exact dimensional support. Retain motor running current
  and thermal/duty constraints separately. No formula is silently
  represented by the electrical `power_vi` operator.
- **Braking.** Missing source acceptance, charge-basis state, bus
  controller behavior and resistor thermal energy constraints prevent
  closing the loop. The signed port relationship constrains only the
  power at the declared port.
- **Protection.** Time-current bands, pulse energy integration and
  selective coordination need exact time/current data plus validated
  conservative interpolation or manufacturer test points. Existing
  exact scalars alone cannot establish this. The fuse rule cannot
  certify wire or connector protection from the nominal row.

A worker can begin a reviewed mechanical relation extension with a small
typed motor shaft-power/transmission path, then use a properly reviewed
B4 domain contract and pinned model identity. The shipped EV2 dependency
schema accepts only the existing enumerated standard operators and
`runtime._dependency` requires a matching standard adapter and actual
B3 role bindings. Calling the public guide with an invented mechanical
operator fails catalog schema validation. A custom B4 adapter would not
satisfy this EV2 dependency gate. No engine edits or substitutions were
made. The proposed target of about 45 was not reached. The reference
and request inventories describe the currently blocked expansion.

## Reproduce and integrate

Run from the repository root with Python 3.11+, the EV2 requirements
and `pdftotext`. Stage each source marked private under its manifest
filename in a restricted directory. The private cache used for this
run is `/tmp/ev2-track-b-private` in the selected environment. Retain
hash-verified originals privately if another verifier needs them.

```sh
p=Engineering-Verification/EV2/pilot/electromechanical_relations_b
python -B "$p/import_track.py" /tmp/ev2-track-b-private /tmp/ev2-track-b-output
EV2_TRACK_B_PRIVATE=/tmp/ev2-track-b-private python -B "$p/test_track.py" -v
python -B Engineering-Verification/EV2/catalog.py validate "$p"/packs/*.json
```

The tests cover byte-identical reimport and corruption, changed numeric
projection, reversed pack order, all four operations through EV1 with
boundary/invalid and missing-input cases, native B6 declaration replay,
and catalog validation and lookup. Six focused methods passed. The
test-only guided replay returned PASS at 1000 A and FAIL at 1001 A,
with UNKNOWN when the exact ordering page or demand slot was withheld.
The native upstream report was identical on every guided replay and all
overall reports stayed blocked. [Taxonomy proposal](taxonomy-proposal.json)
contains disjoint exact pins for future coordinated integration. The
lookup test overlays it in memory on the frozen taxonomy. The shared
taxonomy was not edited. The study did not perform production admission
or run the accumulated suite.
