# Third independent bounded retest — HOLD

Verified the exact current PR #15 head
`f787418d17a223aae43dccd0f8d3f3383419f5ab`.
Reviewed the builder census handoff and critical report at
`5fc54fc4b4d5144d12bd44b353e2f760c78b70d3`.
New source relevance and comparator polarity were frozen before outcomes
at `c0e7e1082c0e73e26726db1e1e605d98e1366afd`, file SHA-256
`eefa37cf4c85cbc073cbcbda652a4e4e79a50364f860137a1382d9e7a1e44d0c`.
Previous oracles, source judgments and 83 eligible / 44 critical
design-family pairs remain unchanged.

## Census controls on the real guided fixture

Intact selected, unresolved and independently authorized exclusion rows
reconcile the reviewed scope. The unresolved critical BMS row remains
open. Both row-order permutations yield identical runtime reports,
including approval subject. Freshly authorizing a submission that
deletes, demotes, relabels or tries to exclude the reviewed critical row
still emits the expected missing, criticality mismatch, unexpected or
unreviewed exclusion diagnostic. The narrow VM PASS remains visible
alongside the blocked overall report and an open critical family.
This fixes the prior fresh-approval disclosure failure.

The real plan/run entry points reject duplicate expected and submitted
keys, nonexistent expected and submitted subjects, wrong expected and
submitted scenarios, changed EV1 graph lock, changed catalog pack
inventory and a stale receipt. Withholding independent receipt yields
unassessed coverage and remains blocked. On intact inputs, the actual
guided report's raw B6 payload and the native EV1 API report from the
reviewed export are identical. The export reproduces the authored design.
These are test-only authorizations with one exact fixture and no implied
engineering completion. [Raw controls](census-application.json)

## Search with the unchanged frozen denominator

| Workload | Calls | Eligible | Critical | Card precision | UTF-8 JSON bytes | API time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original plain text find | 7 | 0/83 | 0/44 | No cards | Historical | Historical |
| Previous compact text | 7 | 38/83 | 34/44 | 47/77 | 82,058 | 10.654 ms |
| Current compact text | 7 | 34/83 (41.0%) | 30/44 | 40/82 (48.8%) | 85,531 | 11.062 ms |
| Previous broader assisted | 259 | 60/83 | 44/44 conditional | 83/162 | 340,331 | 11.178 ms |
| Current named-family | 7 | 60/83 (72.3%) | 44/44 conditional | 76/134 (56.7%) | 129,964 | 15.975 ms |

Named calls use independent authored family/category inputs in addition
to the same seven original frozen intent strings. Category alias preparation
is outside the timed calls. Times are summed local API wall time, with the
final measurement run alone, and exclude startup and alias preparation.
Bytes use the same standard UTF-8 JSON serialization. Named discovery
recovers the broader workflow's conditional coverage in fewer calls and
approximately 62% fewer bytes. The text-only top-K lost four eligible and
four critical pairs. [Per-design cards and omissions](census-discovery.json)

The new Victron and DRV8256P cards contribute zero additional covered
pairs under the pre-output rubric. The previous conditional BMS and
logger options still lack installation/configuration evidence. Excluding
just the six unspecified BMS and three logger critical configuration
opportunities leaves at most 35/44 critical pairs. This is an upper bound
on supported candidate relevance, not verified installed applicability.
The retest exercised the existing actuator VM fixture through EV1 and
four new predicates with hypothetical comparator inputs. Zero of those
four have established actual applicability on the seven frozen designs.
No shipped card gained production admission.

## Source and comparator checks

Exact source replay rebuilt the pinned manufacturer packs byte for byte.
The full catalog had 42 candidates. All four new rules retained candidate
status and separate exact dedup groups. Independent PDF reading verified
Victron's 25 °C fully charged one-year storage basis, 14–14.4 V
single-pack charge-terminal range (14.2 V recommended), and +5 to +50 °C
charging range, separately from storage/discharge conditions and float
voltage. The 365-day conversion is conservative. TI specifies that the
DRV8256P linear VREF relation applies at or below 3.3 V; its source
formula does not establish the installed winding current, regulation
accuracy or continuous thermal limit. Source hashes are in the freeze.
Original bytes are held privately, with no redistribution grant established.

19 focused methods passed (17 EV2, 2 manufacturer). All 16 independent
numeric comparator cases matched the frozen 8 PASS, 4 FAIL, 4 UNKNOWN
labels. No actual voltage/state/charge data was assigned to the models
to manufacture additional results. The full suite remains deferred.

## Final recommendation

HOLD on 60/83, nineteen short of the unchanged 79/83 threshold. The
census repair and named path are worth retaining. A third pass over
generic catalog sources without owner evidence is unlikely to resolve
the gate. Request a single design-owner evidence packet before further
acquisition. It should identify the exact relevant pack/revision and
storage service state for the six storage pairs, the exact harness or
conductor/termination and installation conditions for the six wiring
pairs, and the selected chemistry/charger/mode and applicable source
revision for the five chemistry and five charging pairs. For the actuator
motor pair, obtain actual VREF, regulation mode and accuracy band,
the reviewed derivation and the independent winding/current requirement.
If those designs intentionally remain abstract and the owners cannot
provide these facts, preserve HOLD and treat the current foundation as a
prototype. Additional targeted acquisition is justified only for the
model/conditions actually established by that evidence.

## Reproduce

Copy this independent evidence folder into a detached checkout of the
exact PR #15 SHA. Run from that checkout. Keep the private sources out of
Git.

```sh
ev2=Engineering-Verification/EV2
p=evidence/ev2/agent-guided-verify
export EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-audit-pdfs
export EV2_MANUFACTURER_PDF_DIR=/tmp/ev2-verify-manufacturer
python -B evidence/ev1/datasheets/fetch_datasheets.py --output-dir "$EV1_TEST_DRIVE_PDF_DIR"
python -B "$ev2/pilot/manufacturer/import_sources.py" --ev1 "$EV1_TEST_DRIVE_PDF_DIR" --manufacturer "$EV2_MANUFACTURER_PDF_DIR" --out /tmp/ev2-census-reimport --fetch
python -B "$ev2/pilot/manufacturer/test_manufacturer.py" -q
python -B -m unittest discover -s "$ev2/tests" -q
python -B "$p/census_discover.py"
python -B "$p/census_apply.py"
```
