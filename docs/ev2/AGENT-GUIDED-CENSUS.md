# Expected census and named-family discovery

This builder repair follows the [second critical HOLD](https://github.com/quantomania-rudolph/Electronics-oh-my-/blob/5fc54fc4b4d5144d12bd44b353e2f760c78b70d3/evidence/ev2/agent-guided-critical/SECOND-RETEST.md)
and the [independent verifier](https://github.com/quantomania-rudolph/Electronics-oh-my-/tree/65fc6e71a4545c9a3a5dd834cdebcac20484d94d/evidence/ev2/agent-guided-verify).
Both evidence trees and their oracle labels remain untouched.

## Expected census workflow

An independent reviewer authors an `ev2.census@1` JSON document with a
`rows` array. Each row names `family`, `scope`, `subject`, `scenario`,
and Boolean `critical`. An independently approved exclusion may additionally
specify its exact `exclusion_reason`. The application author submits the
usual application inventory, including the disposition and linked selections.
The expected census contains no inferred rule-to-part relationships.

1. Run `guided-plan` with `--census reviewed-census.json` to compute the
   proposed `expected_census_subject`. The digest covers the exact EV1
   lock, scenario, catalog pack byte hashes and canonical expected rows.
2. The independent operator supplies the expected digest separately using
   `--census-receipt SHA256`. This digest is distinct from the application
   approval in `--trust`. Rerun `guided-plan` with both census arguments
   before obtaining the application receipt. That application receipt now
   binds the independent expected census.
3. Pass the census file and independent digest to `guided-run` or
   `guided-export`. A stale or mismatched census receipt rejects the request.
   Missing, unexpected, criticality-mismatch and unreviewed-exclusion rows
   are distinct diagnostics. Missing expected critical families remain
   visible and block completion even after fresh approval of the submitted
   application. Withheld census authorization leaves coverage unassessed.

Duplicate keys and inactive subjects are rejected. Reordering rows changes
neither review subject. A changed lock, scenario, catalog or expected set
needs a new independent authorization and application approval. Compare
the previous and replacement canonical rows during that independent review.
The reconciliation covers the reviewed census scope. A selected PASS
retains its narrow meaning, and a reconciled census can still have open
critical evidence or application gaps.

## Named-family shortlist

```sh
python -B Engineering-Verification/EV2/library.py discover /tmp/ev2-library.sqlite 'battery protection' \
  --named --family battery.storage --family battery.bms --family protection \
  --per-family 3
```

Named mode ranks direct before inherited members, uses the same frozen
intent as a lexical tie-break, and returns at most four cards per family
page for up to 20 requested families. Each unique card appears once.
Family rows carry their own ranked pins, counts, gap flags and next offset.
Use `--family-offset` with the specific family to continue its page.
An exact `--select` remains the opt-in path for a full typed scaffold.

Builder measurement against the unchanged original relevance rubric and
12-pin retest supplement. Both strata used the same seven frozen query
strings, current catalog, serializer and API timing boundary. The named
stratum additionally supplied category IDs resolved from the verifier's
authored family aliases. Alias preparation was outside the timed calls.
Four new pins await relevance labels and were left unscored.

| One-call stratum | Calls | Bytes | API time | Eligible found | Critical found | Unscored card hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original text | 7 | 85,531 | 9.204 ms | 34/83 | 30/44 | 16 |
| Named family | 7 | 129,964 | 13.930 ms | 60/83 | 44/44 conditional | 21 |

Named retrieval reproduces the last assisted conditional family counts
at seven calls. The original text top-K recovered four fewer eligible
families than the previous retest on the smaller scored catalog.

## Bounded source follow-up

Four source-pinned projections bring the catalog to 42 candidates. None
was admitted or counted as a newly covered frozen pair.

- Victron Lithium Smart Rev 21, 01/2026, exact 12.8 V 100 Ah LFP-Smart,
  physical PDF pages 38–39. The storage check uses a conservative
  365-day projection of the one-year limit at 25 °C when fully charged.
  The two charge checks cover regulated pack-terminal voltage and charge
  operating temperature. Pack terminal voltage is separate from per-cell
  voltage and from the charger setting. The installed BMS, charger mode,
  measurement scope and applicable supplier revision still need review.
- TI DRV8256P SLOSE50A physical page 15, §7.3.2. The VREF linear-domain
  screen uses the 3.3 V upper boundary. It does not establish a winding
  current, current-regulation tolerance or continuous thermal rating.
  Actual motor coverage still needs the declared VREF and applicable
  accuracy band, an approved derivation and a winding requirement.

Exact byte pins and replay anchors are in the manufacturer `sources.json`.
The PDFs remain private manufacturer references. The existing connector
candidate cannot rate a harness. Confirm the actual assembly, gauge,
terminations, loaded conductors, bundle and ambient with the design owner
before acquiring its rating. For batteries, obtain the installed or
independently relevant exact pack, storage service conditions, charger
configuration and applicable revision before crediting new design pairs.

The independent gate stays at 79/83 eligible and all critical. The last
independent result was 60/83 and 44/44 conditional, with at most 35/44
when the identified unspecified configurations are excluded. Nineteen
additional eligible pairs still require independent credit. No frozen
design received an inferred part assignment.

## Scoped builder reproduction

The [repair commands](AGENT-GUIDED-REPAIR.md) stage PDFs and regenerate
candidate packs. The manufacturer importer fetches and verifies the
additional Victron original under the same private-cache rules.

```sh
ev2=Engineering-Verification/EV2
python -B -m unittest discover -s "$ev2/tests" -q
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-pdfs python -B "$ev2/tests/guided_replay.py"
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-pdfs EV2_MANUFACTURER_PDF_DIR=/tmp/ev2-manufacturer \
  python -B "$ev2/pilot/manufacturer/test_manufacturer.py" -q
mkdir -p /tmp/ev2-second-freeze
git archive 65fc6e71a4545c9a3a5dd834cdebcac20484d94d evidence/ev2/agent-guided-verify | tar -x -C /tmp/ev2-second-freeze
python -B "$ev2/tests/named_discovery.py" /tmp/ev2-second-freeze/evidence/ev2/agent-guided-verify
```

The next verifier run should exercise the fresh-approval deletion, demotion
and relabel controls against an independently provisioned census receipt.
Then evaluate the two discovery strata separately using the unchanged
denominator, and freeze relevance and polarity expectations before scoring
the new candidates. The accumulated suite remains gated.
