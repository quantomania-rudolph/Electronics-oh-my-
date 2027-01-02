# Track A mechanical relationships

Track A is stacked on PR #15 at `9c2f998edad84761eb5de36dd16dea7b5ca8630d`.
The pilot adds **39 distinct relations** for purchased-module integration.
The existing 118 invariant candidates remain in the combined catalog.
The baseline's independent HOLD and exact-source follow-up still apply.

| Family | Standard dependency candidates | Reference-only relations |
|---|---:|---:|
| Statics and load paths | 1 | 10 |
| Joints, actuator leverage and travel | 1 | 3 |
| Mounting, bearings and section deformation | 0 | 11 |
| Inertia, friction and energy | 0 | 13 |
| Total | 2 | 37 |

Both dependency candidates consume and produce explicit B3 quantities.
The reaction complement consumes total load and an independently solved
support reaction. Treat a negative signed result as an open contact question.
The axial actuator calculation consumes load force and a positive, reviewed
force gain for the declared pose. Near-toggle, disconnected load paths and
contact changes require a pose-appropriate model and review. The existing
EV1 `difference` and `fulcrum` operators handle only the scalar arithmetic.
Both templates are candidates. Scenario incidence, role binding, physical
inputs and review receipts remain design obligations.

The catalog has no new compatibility predicate or conditional invariant.
The compiler records 37 declined execution projections alongside their
reference cards. A beam with distributed loading, multiple redundant
supports, rotating contact or an actual fastener group needs geometry,
boundary conditions and a suitable solver or reviewed calculation. The
pilot leaves those gaps explicit. It does not define new engine operators.

## Sources and exact part facts

Twelve sections of OpenStax *University Physics Volume 1* have exact
snapshot hashes. The current online edition identifies its license as
CC BY-NC-SA 4.0. Track A cites the section headings and writes its own scope
notes for ordinary physics relationships. It does not include textbook
text, examples, diagrams or copied code.

NSK *Rolling Bearings for Industrial Machinery*, internally identified as
E1103d 2025 B-10, is the source of six of the 37 reference cards. Its
manufacturer URL uses the older E1103b filename. The fixed pin distinguishes
the observed revision. Physical PDF page 177 supplies the exact open 6204
basic dynamic and static radial ratings, outside diameter and width.
These four part facts are in `part-facts.json`. They are not direct
allowable combined-load ceilings or fit tolerances. Physical pages 22–23
cover basic/adjusted life, operating conditions and reliability. The original
catalog is approximately 313 MB and remains in the private source cache.

The numeric projection check also covers the prior Thomson HD24-B017
dynamic axial source fact from physical page 19. It independently locates
the dynamic-load table, matches the exact B017 row, reads the kN value, and
converts it to N before comparing both the new projection ledger and the
existing manifest bound. The regression test rejects a change from 1700 N
to 17000 N with identical original bytes. The NSK parser independently
reads the four values from the 6204 row and verifies the requested field
mapping and units. Both use bounded page extraction through Poppler. These
checks have builder coverage and await independent review. They do not
cover all numeric claims in the original 118-rule catalog.

The machine-readable `supplier-requests.json` records three open requests
for thrust-adjacent mount data and bearing fit. No suppliers were contacted.
SKF and Schaeffler leads did not produce a usable complete exact-variant
source for this pass. Fastener preload, combined stress, fatigue, and rated
support capacity remain open. No generic method supplies these limits.

## Reproduce and inspect

Store original HTML and NSK PDF bytes outside Git using the names, URIs
and pins in `sources.json`. Keep the independently pinned Thomson PDF in
the prior private expansion cache. Current workspace paths are
`/workspace/scratch/ev2-mech-a` and `/workspace/scratch/ev2-expansion`.
Packs can be used for discovery without staging vendor originals. Exact
rebuild requires the retained snapshots and rejects changed live responses.

```bash
ev2=Engineering-Verification/EV2
track="$ev2/pilot/mechanical_relations_a"
export EV2_MECH_A_CACHE=/workspace/scratch/ev2-mech-a
export EV2_EXPANSION_PDF_DIR=/workspace/scratch/ev2-expansion
out=$(mktemp -d)
python -B "$track/compile_pack.py" --cache "$EV2_MECH_A_CACHE" \
  --thomson-cache "$EV2_EXPANSION_PDF_DIR" --out "$out"
diff -r "$track/packs" "$out/packs"
python -B "$track/test_track_a.py" -q
python -B "$ev2/catalog.py" validate "$ev2"/pilot/*/packs/*.json
```

For named Track A categories, merge the disjoint
`taxonomy-extension.json` into a temporary copy of the current taxonomy.
The helper refuses collisions. Shared taxonomy integration is deferred
until both tracks are reviewed. Plain text and exact pins are available
with the existing unmodified CLI.

```bash
PYTHONPATH="$track" python -B -c 'import json,sys; from compile_pack import merge_taxonomy; print(json.dumps(merge_taxonomy(*(json.load(open(p)) for p in sys.argv[1:]))))' \
  "$ev2/taxonomy.json" "$track/taxonomy-extension.json" > "$out/taxonomy.json"
packs=()
for pack in "$ev2"/pilot/*/packs/*.json; do packs+=(--pack "$pack"); done
python -B "$ev2/library.py" build "$out/library.sqlite" --taxonomy "$out/taxonomy.json" "${packs[@]}"
python -B "$ev2/library.py" find "$out/library.sqlite" --category mechanical.a.mounts --view reference
python -B "$ev2/library.py" find "$out/library.sqlite" --text 'bearing seating'
python -B "$ev2/library.py" detail "$out/library.sqlite" EOM-D-520012@1
```

The scoped tests exercise exact pack regeneration, corrupted source
abstention, three projection mutations, deterministic catalog build,
family and text retrieval, and B4 positive, boundary, negative, missing
and wrong-dimension cases for both dependencies. The model fixtures use
authored inputs and do not qualify a real installation. No accumulated
suite was run. Supply the source snapshots to the independent verifier
privately when needed, and review all plant-specific quantities separately.
