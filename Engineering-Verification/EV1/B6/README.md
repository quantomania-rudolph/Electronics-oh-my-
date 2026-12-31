# EV1 B6 executable interchange

Run from the repository root with Python 3.11 or newer. Install the existing pinned PyYAML dependency for YAML. JSON works without it. The CLI outputs one canonical JSON line. Exit 0 indicates a valid design, plan, or completed declared-check run. Exit 1 includes a structured blocked result on stdout. Exit 2 indicates malformed input or a command error and emits a diagnostic on stderr.

```sh
python -m pip install -r Engineering-Verification/EV1/B1/requirements-test.txt
python Engineering-Verification/EV1/B6/cli.py validate design.json --source doc=/private/source.pdf
python Engineering-Verification/EV1/B6/cli.py plan design.yaml --source doc=/private/source.pdf
python Engineering-Verification/EV1/B6/cli.py run design.json --source doc=/private/source.pdf
python Engineering-Verification/EV1/B6/cli.py diff before.json after.json --source doc=/private/old.pdf --after-source doc=/private/new.pdf
python Engineering-Verification/EV1/B6/cli.py report design.json --source doc=/private/source.pdf --lock lock.json
```

Repeat `--source ID=PATH` for each locally supplied source byte artifact. The design contains IDs and pins. Only CLI arguments select local files. `validate` checks registry, graph, adapter, and check-pack contracts. `plan` adds declared incidence, structural dependencies, guard states and coverage, including inactive and unresolved branches. `run` invokes the real B5 check runner with the same B4 evaluation used for the exported exact trace. `report` reruns the design and returns the full JSON report, including the raw B5 result, B6 blockers and provenance, optional review dispositions, and request queue. `diff` validates both designs before comparing authored records by JSON Pointer and reports before/after lock identities. Each API operation in `verification.py` accepts dicts, explicit byte mappings and optional trusted adapter objects. Import with EV1/B1 through EV1/B6 on `PYTHONPATH`.

## Design schema v1

| Field | Contract |
|---|---|
| `schema_version` | Integer 1 |
| `registry` | B1 record with reviewed assertions, source references, and authored assumptions |
| `component_graph` | B2 record pinned to B1 via `registry_digest` |
| `dependency_graph` | B3 record pinned to B1 and B2 by their digests |
| `check_pack` | B5 rules, exact checks, and coverage declarations |
| `scenario` | An exact B1 scenario ID |
| `adapters` | One selection per definition used by the declared relations |
| `source_pins` | Exact document ID → `{revision, sha256}`, covering all registry documents |
| `external_models` | Map of explicit external request IDs. Use `{}` if none |
| `uncertainty` | Optional `interval` (default) or `affine` |

Canonical interchange uses UTF-8 JSON with sorted object keys, ASCII escapes and compact separators. An exact digest covers canonical design data, so formatting and object-key order are immaterial while a list reorder changes that identity. Use quoted exact decimal strings and B1 units for quantities. YAML uses a restricted safe loader and the same JSON data types. Duplicate keys and upstream duplicate IDs are errors. YAML aliases, anchors, explicit tags, merge keys and implicit non-JSON objects are rejected. Schema v1 is the first published B6 bundle. `migrate(design, target_version=1)` explicitly copies v1. Unknown or legacy bundles require a separate reviewed converter that preserves source document pins and recomputes upstream graph references after any material transformation. Loading never migrates or repins a design.

A standard adapter entry has `kind: standard`, `version: 1`, an exact B4 preset `operation`, and an optional bijective `roles` map. A reviewed caller can register an existing B4 `custom_adapter` object through the Python API, keyed by B1 definition ID. Its design entry has `kind: custom`, exact `version`, and the B4 adapter `digest`. The registry, declared relationship revision and role bindings still pass B1/B3 validation. There is no config-driven import or execution. Authorized callables are responsible for determinism, termination, code review and accurate implementation fingerprints. The CLI accepts standard presets. B4 cycles remain unresolved regardless of custom entries.

The audit lock pins canonical design bytes, B1–B3 graph identities, selected adapters, expected source pins, external request identities, Python/PyYAML versions and the B1–B6 source module bytes. Save the `audit_lock` object and pass it back as `expected_lock` or `--lock` to replay against the same inputs and runtime. Source-byte status and external result byte pins are recorded alongside the lock. `report_sha256` covers the whole output body before that field is added. These are integrity and reproducibility identifiers. Publisher authenticity and reviewer identity remain caller responsibilities.

## Workflow and external records

`--workflow PATH` supplies `{as_of, notes, events}` with explicit UTC time and B5 review/request records. Notes are checked against freshly issued B5 report data. Raw check verdicts and gates survive approved dispositions. The reports include prepared request specs and optional replayed queue, with no mail or scheduling effects.

External request declarations have `schema_version: 1`, `model: {id, version, sha256}`, a nonempty `inputs` map, and a nonempty `conditions` map. The plan generates an envelope with canonical-input `input_sha256` and an exact `request_digest` binding the request to design and scenario. Model SHA-256 identifies the caller-reviewed model artifact. B6 never runs that artifact.

A result is strict JSON with `schema_version`, `request_digest`, `model`, `input_sha256`, `conditions`, `status`, `outputs`, and `evidence`. Use status `complete`, `failed` or `unavailable`. Complete records require nonempty outputs and evidence. Failed and unavailable records require empty outputs. Evidence maps document IDs to `{revision, sha256, locator}` with verified source bytes and a nonempty locator. Provide the exact result file digest independently with `--result ID=SHA256:PATH` or API `submissions={ID: (pin, bytes)}`. A missing result, wrong file or model pin, stale request/input/condition identity, or unverified evidence keeps the outer run blocked. Output content and locator interpretation require review. External outputs cannot become B1 facts, B4 values, or an issued B5 report through this interface.

## Limits

Source pins verify bytes against exact document revisions. Any absent or incorrect declared source blocks B5 execution, even when the declared source would be unused in the selected scenario. Structural validation and planning remain available. Exact rational traces, exploratory derived values and the conservative B5 declared demand restriction are preserved. No B6 output qualifies physical hardware. B6 adds no caching, model execution, topology inference, supplier contact, or automatic evidence admission.

Each design/result/workflow document is capped at 2 MiB, 40 levels and 120,000 visited nodes. The CLI caps emitted JSON at 32 MiB. Source artifacts are capped at 32 MiB each and 96 MiB aggregate, with a separate 96 MiB aggregate for external results and at most 128 request declarations. B1–B5 retain their own limits. A trusted custom Python adapter executes in-process. There is no process sandbox, CPU deadline, or global memory guarantee. Large-graph limits and independent model/evidence review belong to the checkpoint.
