# Foundation repair integration — HOLD

Draft #20 integrates PR #21 `92fd88c189fe0f8ef80efd7628ab8af8e299b394`
as a cherry-pick on top of the prior integration head
`a143e1078401b8ec98fbc06d4439a6a4d6cec6a2`. Earlier source commits and
frozen evidence remain in place. No merge, approval, field admission or
Phase 2 work.

## Integration-specific changes and controls

- The repair's ordered operand, census, review, runtime and guided export
  changes are present. The pack files and source inventories are unchanged.
  Six separate Track A/B dependency templates ran through guided execution
  with correct ordered role maps and exact scenario/subject binding. Each
  discharged its own test-only, separately authorized v2 census row.
  Applying that same predicate on a neighboring relation yielded a narrow
  PASS but left the originally authorized row open. Swapping the Track A
  difference operands changed native +70 N to −70 N, and guided execution
  returned `wrong_relation_operand_mapping`. The independently scoped
  census therefore remained open. Raw upstream results were preserved.
- The foundation's separate numeric projection gate now applies to every
  catalog literal, without rule/pack ID prefixes. EV2 v1 does not encode a
  trusted manufacturer source type. Bound operands retain their separate
  observation and lineage contracts, and synthetic records cannot enter
  admission. Littelfuse `EOM-R-620001@1` requires the exact 1000 A at
  32 V DC projection claim and receipt. With test-only approvals, 1000 A
  passes and 1001 A fails. When only the numeric-projection approval is
  withheld, approval of the rule, source bytes, overlay and application
  still leaves `UNKNOWN / numeric_projection_review_unverified`.
  Missing ordering-page source or explicit demand likewise stays UNKNOWN.
- The public SQLite discovery index adds a separate `exact_variant_cards`
  lane, bounded to four cards. It recognizes contiguous normalized part
  or variant tokens containing a digit and joins to exact variant pins.
  No substring/fuzzy SKU matching, inferred applicability or admission.
  Generic `cards`, category ordering, and the prior frozen denominators
  stay separate. Pololu 4039, DDR-30G-5 and Littelfuse MINI 297 all
  returned the pertinent pins through this lane for named and text queries.
  Near IDs 40390 and 2970 produce no exact match. The public CLI for
  MINI 297 at named cap one returned EOM-R-620001 in the exact lane and
  EOM-R-200013 in the generic lane. Rebuild previous derived indexes
  to use the new variant tables. No earlier scoring artifact was replaced.

## Scoped verification

25 methods passed across the two integration tests, three structural
integration tests, six Track B methods, two focused foundation controls,
three expected-census tests, three library tests and six runtime tests.
The foundation positive plus incompatible mapping and altered numeric
projection tests completed with exact available EDG and Thomson inputs.
The pre-existing Pololu duty replay was not rerun here. The needed
2312 page SHA-256 is `1b60322cb32716814391d481e76eae141e5f20dec27380004506785f1eb5e6c3`.
This workspace's live download has a different pin and was not used.
The verifier's prior exact-byte archive is required for that replay.
Full suite and checkpoint remain independent tasks. No system hardware
qualification is implied.

Example reproduction from repository root:

```sh
p=Engineering-Verification/EV2
EV2_MECH_A_CACHE=/tmp/ev2-integrated-a \
  python -B evidence/ev2/mechanical-relations-integration/test_repaired_integration.py -v
EV2_TRACK_B_PRIVATE=/tmp/ev2-track-b-private \
  python -B "$p/pilot/electromechanical_relations_b/test_track.py" -v
EV2_EDG_CHECKOUT=/tmp/ev2-edg EV2_EXPANSION_PDF_DIR=/tmp/ev2-expansion-critical-src \
  python -B "$p/pilot/expansion/test_foundation_integrity.py" \
  FoundationIntegrity.test_native_asymmetry_and_fresh_review \
  FoundationIntegrity.test_numeric_mutation_with_fresh_application_and_record_receipts -v
```

The original A/B private bundles remain in `/tmp/ev2-int-private`.
Verified SHA-256 `07aee378e057ec68b6ee0b31cb0865ef0af7c5667efe4ae3439a5101bc078460`
for `small-sources.tar` and
`913a4b13ac6bef447e3fd0b2e52d142ee02cf800fdf009b65f811d44cd75cbd3`
for `large-nsk.tar`. Their 23 unique files and original pins are
unchanged. EDG and the pinned Thomson original are staged at the paths
above. No Library upload or public vendor publication was needed for
the available same-workspace review. The private A/B bundles do not
include the separate Pololu expansion snapshot.
