# Agent-guided review repair

This builder repair follows the independent HOLD at
[df335c6](https://github.com/quantomania-rudolph/Electronics-oh-my-/tree/df335c6f6e137d9ea338466d5270c7a19fb4af3c/evidence/ev2/agent-guided-verify)
and the [critical review](https://github.com/quantomania-rudolph/Electronics-oh-my-/blob/800a4cc96820321278d16d8af8046286e4ecb0b8/evidence/ev2/agent-guided-critical/REPORT.md).
The two independent evidence trees, frozen queries and old logger label
remain unchanged.

## Approvals and coverage

Reviewed export requires both the exact application approval and a valid
B6 manifest with every declared source verified against its bytes. Missing
or changed sources are rejected by export. The same faulty source path
keeps a guided evaluation blocked. The export payload is an authored B6
design. Its raw verification result comes from running B6.

A guided request may include a `coverage` array. Each row identifies
`family`, `scope`, `subject`, `scenario`, `critical`, `state`, `reason` and
`pins`. The states are `selected`, `excluded` and `unresolved`. Selected
rows must link to exact chosen applications. Exclusions and unresolved
rows carry reasons and an empty pin array. Every selected application
must appear if a coverage inventory is supplied. This inventory is in the
independent approval subject. It is a reviewed disclosure of scope.
Unassessed coverage and open critical families block the guided report.
A narrow PASS is still visible alongside those blockers and the raw B6 report.

## Compact discovery

```sh
ev2=Engineering-Verification/EV2
packs=()
for pack in "$ev2"/pilot/*/packs/*.json; do packs+=(--pack "$pack"); done
python -B "$ev2/library.py" build /tmp/ev2-repair.sqlite "${packs[@]}"
python -B "$ev2/library.py" discover /tmp/ev2-repair.sqlite 'battery motor protection' \
  --family battery.storage --select EOM-R-400001@1 --limit 12
```

The response performs exact alias and category lookup, quoted phrase/AND
matching and bounded quoted OR fallback. It deduplicates exact pins and
returns a single short card with source URI, revision, hash and locator.
Family rows distinguish direct and descendant membership, candidate status,
missing coverage and the review boundary. An explicit `--select` emits
a scaffold with null slot IDs, actual roles, units, condition values and
receipt placeholders. Subject and scenario remain null unless supplied
explicitly. The scaffold supplies no topology, measured quantity or approval.

The one-call query returned cards for all seven frozen text inputs (prior
unassisted text search 0/7). Total 77 cards, 77,479 compact UTF-8 bytes, seven
calls, 0.571–2.871 ms per call on the existing Cloud workspace. Under the
verifier's unchanged relevance classifier for the original 26 cards,
24 retrieved hits were relevant, 13 irrelevant. The other 40 hits use new
pins and await independent relevance labels. The previous 204 calls and
208,333 bytes describe the verifier's broader taxonomy-assisted workflow,
including repeated detail lookups. These workloads have different coverage.
The one-call response is a shortlist and does not demonstrate 95% recall.

## Targeted manufacturer candidates

The manufacturer pilot adds 12 exact-source candidate projections, for
38 total catalog candidates. Each candidate is separately review-gated.
No installed hardware, configuration, permitted limit or source evidence
was added to any frozen design. The source manifest records paths, exact
hashes, revisions and pinned physical pages. Reimport validates PDF bytes
and the selected page anchors before emitting deterministic packs. Original
PDFs stay in the private cache.

| Candidate pins | Source or exact role |
| --- | --- |
| 400001–400002 | Recommended STSPIN820 VS and MC33926 steady-state VPWR. Separate transient MC33926 scope. |
| 400003–400004 | Separate TCAN1051HGV VCC bus and VIO logic windows. No termination or timing claim. |
| 400005 | TPS26600 current limit check at the characterized 12 kΩ test point and matching operating mode. Installation and program evidence remain required. |
| 400006 | DR-RDN20 exact reverse-stress screening, with reviewed non-driving path and thermal applicability. |
| 400007–400008 | BQ76952 Rev B configured COV/CUV enclosures including tolerance, against independently set exact cell protection windows. No assumed BMS, default setpoints or permitted cell limits. |
| 400009 | BQ25798 Rev C actual VREG configuration and worst-case per-cell projection against the separately selected P42A V3 charge profile. |
| 400010 | P42A V3 charge temperature scope. Its 0–60 °C row differs from the 0–45 °C 1.7 document, recorded as a rejected alternate for this specific projection. Confirm the applicable supplier revision. |
| 400011 | Exact Mini-Fit Jr BMI Table 5 connector test condition and current, with independently justified applicability and no lower rating. Harness ampacity and protection remain separate. |
| 400012 | Exact R-78E5.0-0.5 selection row, 7–28 V. The separate 6.5 V builder probe fails this window. The earlier 6–28 V generic-row oracle remains frozen for the verifier to correct independently. |

The 16 previously missed critical family opportunities have targeted
candidate slices for independent relevance review. The last independent
eligible coverage remains 44/83, with critical coverage 28/44. Even if all
16 critical additions count and no other pairs change, 60/83 would leave 19
more eligible pairs to reach 79/83. The applicable part/configuration for
BMS, charge, chemistry and wiring remains unknown for the frozen battery
designs. Close this gap first by independently reviewing the exact new
projections, then use the frozen omissions to choose the smallest next
source batch. Storage and unsupported operating families remain visible.

## Reproduction

From the repository root, with Poppler and the EV2 requirements installed:

```sh
ev2=Engineering-Verification/EV2
python -B evidence/ev1/datasheets/fetch_datasheets.py --output-dir /tmp/ev2-pdfs
python -B "$ev2/pilot/manufacturer/import_sources.py" --ev1 /tmp/ev2-pdfs \
  --manufacturer /tmp/ev2-manufacturer --out /tmp/ev2-reimport --fetch
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-pdfs EV2_MANUFACTURER_PDF_DIR=/tmp/ev2-manufacturer \
  python -B "$ev2/pilot/manufacturer/test_manufacturer.py" -v
python -B -m unittest discover -s "$ev2/tests" -q
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-pdfs python -B "$ev2/tests/guided_replay.py"
python -B "$ev2/tests/pilot_predicates.py"
mkdir -p /tmp/ev2-freeze
git archive df335c6f6e137d9ea338466d5270c7a19fb4af3c evidence/ev2/agent-guided-verify | tar -x -C /tmp/ev2-freeze
python -B "$ev2/tests/repair_discovery.py" /tmp/ev2-freeze/evidence/ev2/agent-guided-verify
```

Builder probes cover verified, missing and altered source export, stale
inventory approval, a visible critical BMS gap alongside a narrow PASS,
and the 12 conditional manufacturer predicates with 48 exact
gold/poison/boundary/missing trials. These use explicitly synthetic operand
values and do not grant application or production admission. The verifier
should independently freeze the exact logger boundary and new relevance
criteria, then re-run the unchanged prior controls with the repaired
coverage and shortlist interfaces. Reserve the accumulated suite for the
independent gate.
