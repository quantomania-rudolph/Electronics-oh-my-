# Second focused critical review — HOLD

Builder PR #15 `4f653f0aa6287458eeb8e265bf004b17303a1254`.
Verifier PR #16 `65fc6e71a4545c9a3a5dd834cdebcac20484d94d`.
Read REPAIR-RESULTS, REPAIR-ORACLE, RELEVANCE-FREEZE, repair-coverage,
repair-discovery, and the original frozen families. The original ORACLE
and families files match `c7261119ee6a2bfdd9f29aea4dbe80d355780035`.
The verifier branch's production source is historical, so the probes ran
in a separate exact builder worktree with the verifier's apply helper.

## One material disclosure defect

At builder `guided.py:59–92`, coverage shape and links validate relative
to the rows supplied by the author. At `runtime.py:481–482,589–621`,
critical blockers are derived only from those rows. The ordinary application
digest detects changes to a previously approved request. A legitimately new
application approval covers the reduced request but says nothing about its
completeness against an independent census.

Minimal reproduction: in the exact builder checkout place the verifier's
`apply.py` at `evidence/ev2/critical-retest-scratch/apply.py`, a temporary
path at the same directory depth. Set
`EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-component-pdfs`. Load
`native_fixture("actuator", CASES["actuator"], None)` from that module.
Use one selected rail_voltage row linking the original exact application,
and a critical unresolved BMS row scoped to design/actuator/normal. For each
mutation call `plan(..., artifacts=artifacts, overlay=overlay)` and add
its application and overlay digests to fixture trust, then call
`run(..., application=request, artifacts=artifacts, overlay=overlay,
trusted_receipts=trust)`. These are synthetic test authorizations.

| Input | Observed |
| --- | --- |
| Two rows intact | disclosed_scope_only, one critical open, blocked |
| Delete BMS | disclosed_scope_only, zero critical open, blocked |
| Demote BMS to noncritical | disclosed_scope_only, zero critical open, blocked |
| Replace BMS family with an invented family and demote | disclosed_scope_only, zero critical open, blocked |
| Duplicate BMS row | Rejected |
| Replace BMS scope/subject with nonexistent port | Rejected |

Upstream blocked all accepted controls. This demonstrates a missing coverage
disclosure and no observed false-safe outcome.

**Small repair.** Introduce a separate expected census receipt over an explicit,
independently frozen set of (family, scope, subject, scenario, critical)
records, domain-separated and pinned to the EV1 lock, active scenario and exact
catalog pack digest map. Supply its expected pin separately from the agent's
application approval via the operator-controlled review channel. A current
approval on a reduced submission cannot substitute for that expected pin.
Bind the expected pin into the application approval and emitted report.
Check active subject and unique keys before canonicalizing any list. Compare
the submitted key set exactly with the approved one and compare criticality on
matching keys. Emit missing, unexpected and criticality mismatch diagnostics,
retain missing expected critical rows as open, and block completion. Require
nonempty review evidence for exclusions and retain separate selected outcomes.
For the narrow initial contract an independently reviewed census may identify
the required family for a selected application; do not infer that relationship
from taxonomy or prose. No census means unassessed, never reconciled. Declare
independently authorized census replacements as new revisions scoped to a
changed lock, scenario or catalog and show their explicit differences.

Independent retest: fresh application approvals on deleted, demoted and
relabeled rows under the original expected census must reject or show the
expected critical gap. Also test duplicate expected and submitted rows,
a real subject attached to the wrong scenario, nonexistent scope/subject,
wrong graph or pack pin, absent census receipt, exact matched selected and
unresolved rows, and valid row ordering permutations. Reuse the original
upstream fixture, with no need to repeat numeric application audits.

## Small acquisition plan with an explicit ceiling

Remaining opportunities by exact assisted gap rows: storage for all six
battery designs; wiring for actuator, can_node, motor_aux, protected_can,
redundant_supply and stepper_stage; chemistry and charge for the five
battery models other than the logger; motor for actuator. The logger's
other conditional credits are already counted. To add 19, touching only
three of the four large families plus motor can add at most 18
(6+6+5+1). Therefore all four large families need genuine relevant
coverage. No fixed SKU can now establish 19 actual applicable pairs.
The frozen rubric credits charger/chemistry/connector options only where
the named assumptions are independently justified, and currently gives
logger-only conditional charge/chemistry options. Making the same option
available to five other designs does not change that fact. Seek exact
design-level pack service and harness evidence first, and retain shortages
in the frozen denominator.

1. **One exact pack document can support three families.** For designs
   where the owner confirms a compatible candidate and mode, acquire the
   same pack's published operating and storage manual, plus the chosen
   charger configuration if there is charging. A source lead with both
   12.8 and 25.6 V variants is Victron Lithium Smart's technical data
   and installation manual. Use a storage-temperature containment check
   only for the stated storage duration/conditions, a chemistry-scoped
   terminal/program voltage enclosure for the named LFP model and
   manufacturer-recommended safe charging settings, and a separate
   charge current or charging-temperature check against the recommended
   bound for its actual configuration. Tie the predicates to exact
   mode and units. Cell voltage, pack voltage and charger settings are
   separate applicants. An installed or service charge profile and
   supplier-approved revision are mandatory for binding. For a smaller
   12 V example Power-Sonic PSL-SC-1270 gives a cycle-dependent CC/CV
   instruction and chemistry; the public PDF checked here did not expose
   a separate storage limit, so acquire its supplier storage instructions
   if independently relevant. Do not substitute it or the Victron family
   for a modeled pack. Molicel P42A charge revisions and the BQ25798
   configuration already in the pilot are not a universal storage,
   chemistry, or charge source. A storage chart/test or transport range
   is insufficient for an allowed storage limit.
2. **One exact conductor/assembly rating path for wiring.** Request
   actual manufacturer part, conductor gauge and length, loaded
   conductors, routing, bundle, ambient, termination and continuous
   scenario. For a genuinely selected portable-cord architecture the
   Southwire American Mustang SJOOW spec 70125 is an authoritative
   identification lead; get the matched supplier ampacity table and
   installation basis before writing a limit. A marketed conductor count
   or insulation temperature rating alone cannot establish ampacity.
   Check simultaneous continuous conductor draw against the lower
   applicable continuous conductor/termination rating with explicit
   matched conditions. Use a separately known connector rating only
   for its part of the path; the existing Molex Table 5 cannot rate a
   harness. If the architecture is internal harness or PCB, obtain its
   exact assembly rating and document the distinction. No new ampacity
   number was taken from the leads.
3. **One existing-source motor check ×1.** Pinned TI DRV8256E/P
   SLOSE50A §7.3.2 and the applicable current-accuracy rows supply the
   PWM current-regulation threshold for the actuator's declared
   DRV8256P. For a declared VREF within its linear domain, a reviewed
   B3 division plus the source's applicable current-band accuracy can
   produce the trip-threshold interval. Test against an independent
   author-approved motor/driver operating requirement for the same
   winding/regulation scenario. Crossing the valid VREF or accuracy
   band, absent tolerance/thermal evidence, or an unknown winding
   requirement must stay unresolved. The threshold is distinct from
   continuous motor current and thermal capacity.

If actual evidence makes all four families relevant, their maximum is
22 opportunities before motor; a defensible 19 could be storage 6,
wiring 6, chemistry 4, charge 3, or another pre-frozen allocation.
The present source and architecture evidence does not justify those
credits. The smallest source set is therefore conditional on owner
evidence and cannot guarantee recovery. Critical recall stays 44/44
conditional discovery and at most 35/44 when the identified unspecified
parts/configurations are excluded. Report those numbers separately from
guided execution or production admission.

Reference leads, externally sourced and requiring exact version and rights
checks before acquisition: [Victron exact-model technical data](https://www.victronenergy.com/media/pg/Lithium_Battery_Smart/en/technical-data.html),
[Victron manual](https://www.victronenergy.com/upload/documents/Lithium_Battery_Smart/15958-Manual_Lithium_Smart_Battery-pdf-en.pdf),
[Power-Sonic exact pack data](https://www.power-sonic.com/wp-content/uploads/datasheets/psl-sc-1270.pdf),
[Southwire spec 70125](https://assets.southwire.com/adaptivemedia/rendition?clid=SAPDAM&id=335deb755a0a9a62d49e05b7d347d2d394002083&prid=origin).
The Power-Sonic copy inspected privately hashed to
`3be70a576e136382e83caa886e9883f5169ada8a884151156259a7fbaf0894fc`.
No permission to redistribute originals, tables or curves was verified.
Use minimal reviewed facts and provenance with upstream bytes kept private;
prefer a lawfully redistributable alternative where source expressions
would need redistribution.

## Compact retrieval retest

One-call discovery returns 38/83 in 82,058 cumulative bytes. Assisted
returns 60/83 in 340,331 bytes over 259 calls. Add optional authored family
IDs to the existing shortlist, reserving a small number of ranked,
deduplicated invariant pins per requested family ahead of phrase/text
fallback. Return one unique compact card per pin and per-family lists of
pins, counts, explicit gaps, and an indicator of further pages.
Full evidence/scaffold is opt-in only for selected pins. Keep ancestor
membership distinct from exact relevant coverage. Measure the seven
original text-only calls unchanged and a separate named-family one-call
stratum against the same pre-frozen relevance rubric. Report useful family
recall and bytes independently, and leave the original floor and omission
criteria intact.
