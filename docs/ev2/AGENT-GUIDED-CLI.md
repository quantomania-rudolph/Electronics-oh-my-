# Discovery and explicit application

The [review repair](AGENT-GUIDED-REPAIR.md) adds compact discovery, a 12-rule manufacturer candidate batch and the reviewed coverage inventory. The pilot counts and baseline benchmark on this page describe the original guided handoff.

The [approved revision](AGENT-GUIDED-V1.md) governs this interface. The catalog
preserves all 26 source-backed candidates and both source cross-reviews.
The two battery candidates cover pack voltage and discharge. Chemistry,
charge, BMS, thermal, wiring and storage have dedicated discovery categories
and missing rule coverage. Motor, conversion, sensing and communications
categories separate battery-related inquiry from other applicable families.

## Find and shortlist

From the repository root, with the EV2 requirements installed, in Bash:

```sh
ev2=Engineering-Verification/EV2
packs=()
for pack in "$ev2"/pilot/*/packs/*.json; do packs+=(--pack "$pack"); done
python -B "$ev2/library.py" build /tmp/ev2-library.sqlite "${packs[@]}"
python -B "$ev2/library.py" browse /tmp/ev2-library.sqlite 'battery pack'
python -B "$ev2/library.py" browse /tmp/ev2-library.sqlite BMS
python -B "$ev2/library.py" find /tmp/ev2-library.sqlite --view invariant --category battery
python -B "$ev2/library.py" find /tmp/ev2-library.sqlite --category power --exact
python -B "$ev2/library.py" find /tmp/ev2-library.sqlite --text 'regulator operating' --limit 10
python -B "$ev2/library.py" find /tmp/ev2-library.sqlite --related EOM-R-200010@1
python -B "$ev2/library.py" detail /tmp/ev2-library.sqlite EOM-R-200010@1
```

Taxonomy records expose aliases, parents, children and related categories.
Related categories and rules suggest lines of inquiry. Browse distinguishes
absent coverage, candidates and records requiring design review. Find returns
up to 50 compact cards with exact revision, view, rationale, applicability
context, maturity and source pin. Facets include view, scope, maturity and
category. Category queries include descendants by default. Use `--exact`
for direct membership, `--alias` and optionally `--language` for normalized
alias lookup, and `--offset` for pagination up to 1,000. Compare the snapshot
pin between pages if the database may have been rebuilt. Detail retrieves the
entire record. Batch takes a JSON array of 1–25 `Library.find` keyword
dictionaries and reuses one read-only connection. Python exposes
`library.build` and `library.Library`.

The component families are browsable in taxonomy. Invariant, dependency,
variant/condition, policy and vocabulary manifests keep distinct record views
and stable pins. The integrated pilot contains no production dependency or
variant pack. A reviewed design can supply its own corresponding exact
packs and B1–B6 declarations.

## Apply an exact selection

An agent authors the design and any new B1 definitions, B3 relationships,
B5 native checks and standard adapter declarations using the existing B6
interchange. Use an explicit application and the [typed review overlay](CATALOG-RUNTIME.md).
The application shape is:

```json
{
  "version": "ev2.guided@1",
  "applications": [
    {
      "pin": "EOM-R-200001@1",
      "scope": "net",
      "subject": "r0.supply",
      "scenario": "normal",
      "bindings": {"demand": "rail.drive", "limit": null}
    }
  ],
  "open_requirements": ["Acquire the simultaneous operating envelope of all declared rail loads"]
}
```

Each slot explicitly names a scenario-active B3 value or is null. A selected
operand must match the catalog's exact type, graph scope, approved observations
and conditions or lineage. The command records missing evidence as UNKNOWN.
A search result carries no authority to fill a slot.

```sh
python -B "$ev2/ev2.py" guided-plan design.json application.json \
  --overlay reviewed-overlay.json --source DOC_ID=source.pdf "${packs[@]}"
python -B "$ev2/ev2.py" guided-run design.json application.json \
  --overlay reviewed-overlay.json --source DOC_ID=source.pdf \
  --catalog-source SOURCE_SHA256=upstream-source --trust approved-receipts.json "${packs[@]}"
python -B "$ev2/ev2.py" guided-export design.json application.json \
  --overlay reviewed-overlay.json --source DOC_ID=source.pdf \
  --trust approved-receipts.json "${packs[@]}" --design-only > /tmp/exported.design.json
python -B Engineering-Verification/EV1/B6/cli.py run /tmp/exported.design.json \
  --source DOC_ID=source.pdf
```

The operator provisions the independently approved digest array. The
application review pin covers the EV1 lock, catalog pack bytes, exact
selections, overlay and engine. Observations, rule records and the overlay
have separate approvals. A guided application approval cannot promote a
candidate. Run emits untouched B6 results under `upstream` and the explicitly
selected catalog outcomes. Export emits the authored B6 design after review
validation. For newly authored native checks or dependencies, put their exact
declarations in the B6 input before review. The earlier automatic-binding
CLI and replay remain available for historical reproduction. The revised
checkpoint uses `guided-run`.

## Builder checks

```sh
python -B -m unittest discover -s "$ev2/tests" -v
python -B evidence/ev1/datasheets/fetch_datasheets.py --output-dir /tmp/ev2-pdfs
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-pdfs python -B "$ev2/tests/guided_replay.py"
python -B "$ev2/tests/pilot_predicates.py"
python -B "$ev2/tests/benchmark_library.py"
```

The six-model builder replay exercised one explicitly selected test invariant
per design, using pinned manufacturer evidence and test-only receipts. It
observed six PASS, six FAIL and six UNKNOWN with cold/warm parity. All six
overall B6 designs remained blocked. The actuator case tests CLI planning,
execution and reviewed export, then runs the exported design directly in B6
and compares the raw result. Use `guided_replay.py --demo /tmp/ev2-demo` to
retain the private fixture. Keep that directory and its evidence outside Git.
None of the 26 shipped pilot candidates was promoted.

## Synthetic discovery timing

Linux x86-64 worker, AMD EPYC 9V74, 3 exposed logical CPUs, Python 3.12.14
and SQLite 3.53.1. Times in milliseconds, p50 / p95. Seeded metadata-only
records. 120 warm queries for each exact, facet and selective FTS case,
30 broad FTS queries and seven fresh CLI processes doing one exact lookup.
The broad query `battery` matches one quarter of the synthetic cards.
Process timings include startup with the filesystem cache available.

| Cards | DB bytes | Build ms | Cold CLI | Exact | Battery facet | Selective FTS | Broad FTS |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 1,138,688 | 42.445 | 35.875 / 45.994 | 0.010 / 0.012 | 0.070 / 0.089 | 0.026 / 0.043 | 0.220 / 0.246 |
| 10,000 | 10,186,752 | 259.981 | 34.552 / 37.790 | 0.011 / 0.012 | 0.076 / 0.128 | 0.031 / 0.050 | 1.634 / 1.855 |
| 100,000 | 102,252,544 | 2,315.963 | 36.768 / 37.519 | 0.012 / 0.014 | 0.078 / 0.099 | 0.141 / 0.200 | 15.761 / 16.210 |

Independent discovery recall, design coverage and admission remain open.
Freeze family and outcome expectations before reviewing discovery or runtime
results. Then measure critical-family omissions and false-safe results on the
existing six designs, a distinct battery design if needed and non-battery
controls. The accumulated suite is reserved for the revised gate.
