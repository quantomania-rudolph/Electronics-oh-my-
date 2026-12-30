# EV1 Phase B Conversion Control preparation

Assignment B freeze. Six independent authored fixture families, twelve labeled gold/poison cases, across conversion, embedded communications, current sensing, motor/logic distribution and uncertainty. Five families (ten cases) use checked manufacturer component facts. B6 is an explicitly realistic mathematical mock. All wiring, loads, synthetic admissions and review identities are authored test data. This is a preparation handoff with zero engine, mutation, or accumulated suite tests executed.

## READ-ACK and revision boundary

- Electronics-oh-my- launch packet on main at `f5b20f364c1ec4ba862b74d23ff90ca6bfa62709` (packet PR #2; source acquisition PR #1 at `7e114d92b943cd68f8829a664489fb7479ee9066`). Read the packet, source README, manifest and fetch script. No earlier Assignment B branch or PR appeared in the pre-write search.
- Roofing-robot integration reference `b8ee6199b87c3023dbe477ac27efa8b91bed4f64` (B5 PR #173), with B1 `bff30287`, B2 `abb0f76d`, B3 `665f1dac`, B4 `cc563435`. Consulted engineering AGENTS, stage map, #142, plan, graph and extension contracts, study register, review protocol, source seed list, B1–B5 handoffs, B4/B5 reviews and applicable source/test APIs.
- The B6 worker branch was at the B5 merge on recheck. The B6 handoff, gate report, accepted SHA, wire schema/CLI, lock import and extension loader contracts were unavailable. The declarative fixtures preserve B6 inputs and semantic expectations. Native B6 encoding and assertions must be wired when its actual API is available. The stage runner emits a blocked B6 wire status even if the staged assertions match.

## Evidence and independent expectations

The documented script listed ten pins, attempted eight defaults and verified all eight (exit 0). ACS724 and MF-R were explicitly skipped. The three prior seeds INA226, DRV8876 and TPS54302 were fetched and matched independently recomputed pins. The prior ADS1115 URL returned 2,652,082 bytes with a changed SHA-256. Its payload was rejected before extraction. Counts are 12 attempted originals, 11 verified and extracted, one pin mismatch, and two additional flagged originals unattempted. Ten other prior seeds were outside these cases and were not reverified.

`source-acquisition.json` records expected and actual bytes, hashes, revisions, locators and dispositions. Verified PDFs were examined with passive text extraction using Poppler 25.03.0 with seccomp network-socket denial and resource limits. Namespace sandbox startup was unavailable. No executable document actions or links were used. PDF byte matching and passive extraction provide no malware or physical qualification claim. Current ratings, EMC, installation, transient behavior, source variants, and datasheet conditions apply only as indicated in each manifest. INA226 is the documented alternative for the unavailable ACS724/ADS1115 route.

| Family | Gold expectation | Poison expectation |
|---|---|---|
| B1 | DDR-30G-5 adjustment admits 5 V; ideal demand 10 W | G-12 minimum adjustment 9 V, so 5 V is a proved violation |
| B2 | 300 mA simultaneous load | 550 mA; both derived-demand B5 checks remain UNKNOWN, with opposite exploratory outcomes |
| B3 | VCC 5 V and VIO 3.3 V pass their local rail comparisons | Swapped VCC 3.3 V fails; 5 V still meets the standalone VIO window |
| B4 | INA226 scoped VBUS/VS comparisons pass and ideal shunt drop is 10–20 mV | Missing shunt resistance blocks drop and routes the information gap; local supply checks remain scoped |
| B5 | Backward buck current 0.125 A, total 1.325 A, forward supply power 15.9 W | Removed current producer blocks three required outputs; main VIN comparisons remain |
| B6 | Shared realization cancels to 0 V; service-only scope edit stales the synthetic review | Separate equal-bounds realizations give −2 V to +2 V |

All expected B5 gates are BLOCKED. The physical nets are provisional authored declarations. A local rating match, computed value, or reviewed optional stub cannot discharge the overall gate. The dormant B5 probe is explicitly false with no required output. An unknown guard is outside the frozen case changes for this assignment. Unbound evidence, unresolved sources, synthetic conditions and intended poisons are recorded in the manifests. `relations.py` has 13 physical lines overall, including four physical lines for the shunt relation and five for the explicit efficiency relation. Both use the existing trusted custom adapter contract and a pinned source-file SHA.

## Reproduction

From the Electronics-oh-my- root:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 validation/ev1/phase-b/conversion-control/run_checkpoint.py --static-only
```

Static integrity passed for six families and twelve cases. AST syntax checks passed for both Python files. Frozen hashes for individual inputs, six independent outcomes, source evidence and runner are in `FREEZE.sha256`. Combined oracle hash (SHA-256 of the six `sha256sum B?.expected.json` lines) is `961a0f76594e2eeb5118cc2386f308a7af96ab6f954deaa67d7dfd8722884fd7`.

After independent B6 acceptance and verification of the accepted engine checkout, the staged B1–B5 observations can be recorded with:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 validation/ev1/phase-b/conversion-control/run_checkpoint.py \
  --engine /path/to/clean/Roofing-robot \
  --accepted-b6-sha "$EV1_ACCEPTED_B6_SHA" \
  --observed /tmp/ev1-conversion-control-observed.json
```

The runner checks the checkout and B6 documents before importing engine code. Exit 1 records staged assertion errors or mismatches. Exit 2 after successful staged assertions means the native B6 interchange path still requires binding and audit. The accepted SHA and execution authorization must come from the integration gate. Freeze-preserving repairs to the runner can be reviewed after handoff. The staged and wire-level entry points have zero runtime verifications so far. No full suite was started.
