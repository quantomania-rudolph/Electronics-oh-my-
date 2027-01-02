# Track A and B integration — HOLD

Base PR #15 `9c2f998edad84761eb5de36dd16dea7b5ca8630d`. Integration copies
PR #18 `a9400d63f45805945bd2dd74c723e740bbee685a` and PR #19
`25bb7d9cbccbfc102cf542e31d6caacf1f8170a7` onto a distinct candidate branch.
No original PR, main or foundation-repair branch was merged. The old
118-invariant baseline, old expected labels and their HOLD remain intact.

| Stratum | Before | Added | Integrated |
| --- | ---: | ---: | ---: |
| Candidate invariants | 118 | 1 | 119 |
| Existing-operator dependency candidates | 4 | 6 | 10 |
| Track A/B reference-only leads | 0 | 51 | 51 |
| Added exact part profiles | 0 | 1 | 1 |

Track A contributes two structural calculations, a signed force-reaction
complement and axial force using a reviewed gain. Track B contributes
four calculations for signed terminal power, DC supply demand, converter
output/loss and temperature from a declared local rise. The source exact
NSK-6204 table supplies four part facts outside the executable packs.
The Thomson dynamic rating is an existing fact with a repeated exact
projection check. The one invariant is the exact Littelfuse interrupting
capability case. No field admissions were made. The 51 additions are
reference-only, not additional executable relations. No 100-relation
milestone or independent final acceptance is claimed.

## Integration and source checks

- Applied both taxonomy extensions with fail-closed category and entry
  collision checks. Taxonomy mutation tests verify existing entry
  collision and cross-view collision rejection.
- Audited normalized signatures over the original and new packs,
  resolving concept IDs into declared semantic roles, units, context and
  condition keys. Excluded dependency revision labels and record pins
  from the identity check. A renamed dependency using new concept pins
  still fails as a structural duplicate. Distinct `difference` templates
  preserve signed force versus diode terminal voltage roles. This is a
  structural audit, not an algebraic equivalence or applicability proof.
- Catalog combined semantic SHA-256
  `30b8cfe85fe0398fb1066fa2847acfd7e340bdc0b3c911bc70e4276892230533`.
  Manual before/after study opportunities remain separate and unchanged.
- Track A and Track B rebuilt byte-identically from source. Verified
  23 unique source files for 24 cache uses. Thomson's shared bytes were
  stored once. Exact source byte counts, hashes, locators and cache uses
  are in [source-cache-inventory.json](source-cache-inventory.json) and in the
  track entries. Integration preserved the original packs byte-for-byte.
  The entire earlier 118-rule manufacturer's private corpus was outside
  this rebuild.
- The generated private bundles stay under `/tmp/ev2-int-private` in the
  selected workspace. `small-sources.tar` is 20,715,520 bytes, SHA-256
  `07aee378e057ec68b6ee0b31cb0865ef0af7c5667efe4ae3439a5101bc078460`.
  The separately staged `large-nsk.tar` is 313,047,040 bytes, SHA-256
  `913a4b13ac6bef447e3fd0b2e52d142ee02cf800fdf009b65f811d44cd75cbd3`.
  No vendor original was committed or published. No Library upload was
  needed for this same-workspace review. Use the private source inventory
  for another authorized reviewer; do not replace a pin with changed bytes.
- Consolidated ten [draft evidence requests](supplier-requests.json).
  The two requests naming HD24-B017 ask different fields. Track A needs
  transverse clevis force/moment while Track B needs loaded speed/input
  current. Both remain open. Every request is `not_contacted`.

## Executable recipe boundary

No new recipe was added. The two independently authored test chains
already demonstrate declared force/gain and DC conversion/current with a
known electrical input. No reviewed model closes that mechanical-to-
electrical boundary for a real selected drive. Existing operations
cannot multiply torque by angular speed; `power_vi` is fixed to volts
and amperes. The signed result of the support-reaction complement cannot
be inserted as an absolute positive fulcrum input without a verified
contact state and magnitude conversion. Do not insert an assumption to
hide that boundary. A reviewed manual calculation for a selected actual
drive and load case was unavailable.

Smallest useful extension handback, subject to separate review and no
production edits in this branch:

1. Add or approve exact dimensional shaft power `N*m × rad/s → W`
   with explicit sign, direction and domain. For a linear axis use
   the separate dimensional pair `N × m/s → W`.
2. Add a reviewed ratio-speed/torque projection for the exact gear
   convention, applicable reduction and matching efficiency/quadrant.
   Keep reflected inertia, backdrive and mechanical loss independently
   sourced. A nonzero verified ratio is required for inverse operations.
3. Connect one selected motor's reviewed voltage, winding current and
   speed/torque model using appropriate winding temperature and controller
   limits. Require exact point or validated envelopes. Connect the existing
   converter/current path only after electrical power is established.
   Fault coordination and regeneration acceptance remain separate checks.

This avoids forcing vector dynamics or curve interpolation into scalar
operators and does not introduce a new solver or touch the current
runtime/census. Missing manufacturer constraints stay in the queue.

## Public discovery and scoped results

Three original Track A focused methods passed at the exact standalone
Track A checkout. Two of those methods deliberately assume an unextended
taxonomy and the original invariant count; running them against integrated
taxonomy trips their expected duplicate/count checks. The actual A pack
rebuild and byte comparison passed in the integrated checkout. Six Track B
focused methods and three integration methods passed at the integrated
checkout. Public catalog validation and library build succeeded. Public
typed `find` retrieved the exact Track A and B dependency candidates
and the Littelfuse invariant. The ordinary named family shortlist
for `MINI 297 DC interrupting capability` still returned the three
earlier generic fuse cards under the default cap. This is the known
exact-model ranking limitation. Named/text invariant shortlists should
not be read as giving dependency/reference completeness.

One run of the bounded [benchmark](benchmark.json) compared the same seven
original frozen text intents and six module/relationship intents against
each index. Named mode uses the explicitly authored family list in the
benchmark script. It is not a new relevance oracle and does not re-score
the frozen study.

| Workload | Calls per side | Before bytes | Integrated bytes | Before / integrated median API ms |
| --- | ---: | ---: | ---: | ---: |
| Original text | 7 | 88,550 | 88,069 | 1.414 / 1.337 |
| Original named | 7 | 68,437 | 68,437 | 0.768 / 0.733 |
| Mechanical/module text | 6 | 68,509 | 67,566 | 0.922 / 0.920 |
| Mechanical/module named | 6 | 31,085 | 31,082 | 0.411 / 0.424 |

Payload is standard JSON UTF-8; API durations exclude process, database
build, setup and interpretation. No inferred design applicability or
broad performance claim. Full suite is deferred until the separately
reviewed integrity repair is coordinated.

## Reproduce

Stage original sources using the two track README instructions and create
mode-0700 directories for the generated private archives. From the repo
root in the selected environment:

```sh
ev2=Engineering-Verification/EV2
review=evidence/ev2/mechanical-relations-integration
git show 9c2f998:Engineering-Verification/EV2/taxonomy.json >/tmp/ev2-int-base-taxonomy.json
git show 65fc6e7:evidence/ev2/agent-guided-verify/families.json >/tmp/ev2-int-old-intents.json
python -B "$review/integrate.py" --base-taxonomy /tmp/ev2-int-base-taxonomy.json \
  --out /tmp/ev2-int-output --a-cache /tmp/ev2-integrated-a \
  --b-cache /tmp/ev2-track-b-private --thomson-cache /tmp/ev2-expansion-critical-src \
  --private-output /tmp/ev2-int-private
cmp /tmp/ev2-int-output/taxonomy.json "$ev2/taxonomy.json"
python -B "$review/test_integration.py" -v
python -B "$review/benchmark.py" /tmp/ev2-int-base-taxonomy.json /tmp/ev2-int-old-intents.json
python -B "$ev2/catalog.py" validate "$ev2"/pilot/*/packs/*.json
```
