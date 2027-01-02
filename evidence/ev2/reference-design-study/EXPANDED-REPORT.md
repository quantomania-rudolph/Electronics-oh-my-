# Expanded independent retest — HOLD

Exact GitHub PR #15 head `9c2f998edad84761eb5de36dd16dea7b5ca8630d`.
The expanded scoring freeze `c7ac320571f73fd6e08ad775439c1f35d6540639`
precedes expanded retrieval and evaluation. The separate exact execution
cases were frozen at `77eca84` before those runs. Earlier freezes, the
83/44 gate, the OTS 15/13 matrix, and the six-critical actuator study
retain their original denominators. This PR adds audit evidence only.

## Source, scope and retrieval

118 invariant candidates and 118 structural groups were observed.
The four retrospective Glideforce cards explicitly target the frozen
study. Treat them separately from general module expansion. No
shipped rule was promoted to production review or independent approval.

| Study | Stratum | Relevant per design-family | Critical | Card precision |
| --- | --- | ---: | ---: | ---: |
| Original 83/44 | Text CLI, seven calls | 31/83 | 28/44 | 37/84 |
| Original 83/44 | Named CLI, seven calls | 60/83 | 44/44 conditional | 77/158 |
| OTS 15/13 | Text CLI, three calls | 5/15 | 5/13 | 5/36 |
| OTS 15/13 | Named CLI, three calls | 6/15 | 5/13 | 7/30 |
| OTS 15/13 | Union of two CLI strata | 8/15 | 7/13 | Different workloads |
| Actuator | Text CLI, one call | 3/6 | 3/6 | 4/12 |
| Actuator | Named CLI, one call | 2/6 | 2/6 | 3/7 |

The actuator named shortlist returned the fraction card but omitted the
separate continuous-on-time card. Duty counts only when both are
retrieved. The four retrospective cards recover three exact
applicable families in text. None establishes mount capacity,
loaded speed or actual startup capability.

The legacy text workload lost three previously retrieved pairs
(34 to 31). Named retains 60/83, below 79/83. A new DDR-30G-5
output-current card and a DR-RDN20 input card fit existing overlapping
families. No inference of a Pololu carrier, compatible pack or harness
into the old designs. The earlier conditional critical credit still
includes nine unspecified configurations, so at most 35/44 remain if
those are excluded. There is no seven-design hardware or full-family
application sweep in this retest. Legacy CLI outputs were 83,595 and
141,128 UTF-8 stdout bytes in 497.949 and 525.736 ms total respectively,
including Python subprocess startup. These are distinct from the prior
in-process API timings and serialization. Named alias resolution was
outside those calls.

The OTS source/declared-relation stage remains 11/15. Two new exact
4039 cards are useful in text, but the expanded exact HTML is
unavailable. The external control card narrows the voltage screen,
while whole interface/timing verification remains open. The
peak-current card cannot rate continuous capability. The complete
Seeed feed and CAN termination still lack admissible matching evidence.
The DDR G-5 output-current card is relevant and selects against its
actual fixture component. The old exact input-window native comparison
remains a distinct authored check. Six OTS rows had a correct binding,
deterministic completion and agreement, including four critical rows.
The new guided current trial improves the path for an already
completed arithmetic family, with no extra family completion credit.
[Expanded matrix](expanded-matrix.tsv)

## Executed paths and false-safe controls

Replayed the entire reference runner, native actuator runner and
corrective runner on the expanded implementation. Original private
sources were used under their original locks. The native and guided
reference outcome objects matched the previous output. The actuator
gold, poison, missing and the complete corrective result matched
their previous output. This includes distinct ratio and continuous
on-time, B5 UNKNOWN on propagated force, the test-only guided
200 N PASS and 520 N FAIL, and supplier PASS vs independent design
ceiling exceedance at 485 N.

The new DDR-30G-5 rule `500001` bound to the actual authored CAN
fixture's downstream B3 current sum. Solely in a temporary reviewed
copy and with synthetic applicable line/mounting/derating conditions,
0.07 A passed and 6.01 A failed its 6 A source screen, missing
binding abstained, and tampered source abstained. Exact reviewed
export and native B6 replay matched guided upstream. This is a
component check rather than complete converter or CAN acceptance.
The shipped rule remains a candidate.

The four retrospective module rules also matched all 14 frozen
numeric probes, including missing inputs and split duty. Their
expanded source bytes were unavailable, so no admitted positive
guided test for those new pins is credited. The originally pinned
force and duty fixture results are not counted as newly pinned
source application. No critical false-safe in the exercised
negative/unknown controls: 0/3 new DDR controls, 0/11 prior
corrective duty/force restrictions, and 0/3 native supply-window
poisons. The 11 count includes the five duty component
failure/unknown obligations and six supplier-force rejection or
abstention obligations. Unexecuted fixtures count as untested.
No physical qualification claim.

## Exact source discrepancies and regression

14/21 entries in the expanded manufacturer manifest authenticated.
All seven new Pololu HTML pins mismatched their live downloads.
In particular, item 4039 manifest pin begins `aa57db14` and live
began `cddecfa8`; item 2312 manifest pin begins `1b60322c`
and live began `e5adcb68`. Full hashes are in
[the source ledger](expanded-source-status.json). The earlier
private item 4039 `2b58f3cf…` and 2312 `baa93098…` remain
usable only under original locks. Same SKU and matching high-level
parameters do not establish byte equivalence. The new 2312 stroke
row projects 11.81 in to 0.299974 m, distinct from the frozen
11.8 in / 0.29972 m. They agree only on the 0.25 m and 0.31 m
fixture polarities. No silent repin.

- Full EV1 invocation once: 447 discovered, 446 passed, one skipped.
  B6's `test_pinned_chip_board_and_stress_controls` requires its
  separate exact manufacturer PDF cache.
- Full EV2 core discovery once: 17/17 passed.
- Existing component, power and manufacturer pilot suites: 4+6+2 passed.
- Expansion scoped suite: two passed (typed/search and guided Thomson
  exact-PDF boundary), one executed then errored at the missing exact
  Pololu 4039 file in `test_rebuild_and_pin_poison`. Full reimport,
  its tamper phase and downstream replay in that method are blocked.
  This is an evidence-access failure and cannot be counted as green.
  [Recorded outputs](expanded-test-results.txt)

Retain the mechanical discovery and demonstrated fixture paths.
Acceptance remains HOLD for the unchanged 95% gate, incomplete
installed scope and private expanded Pololu source provenance. The
retrospective lift does not demonstrate generalized mechanical
coverage. Focus on secure access to exact pinned bytes and actual
owner evidence for the 19 missing pairs before treating expansion
as an acceptance result. No production change, authorization,
merge or Phase 2.

## Reproduce

Copy this evidence directory and its sibling `agent-guided-verify`
into a detached checkout of the exact implementation SHA. Set private
cache paths from the corresponding earlier reports. Run from root:

```sh
ev2=Engineering-Verification/EV2
p=evidence/ev2/reference-design-study
export EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-audit-pdfs
export EV2_REFERENCE_HTML_DIR=/tmp/ev2-reference-sources
PYTHONDONTWRITEBYTECODE=1 python -B Engineering-Verification/EV1/run_contract_tests.py --full
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest discover -s "$ev2/tests" -v
python -B "$p/study.py"
python -B "$p/actuator.py"
python -B "$p/corrective.py"
python -B "$p/expanded.py"
export EV2_MANUFACTURER_PDF_DIR=/tmp/ev2-verify-manufacturer
export EV2_EDG_CHECKOUT=/tmp/ev2-audit-edg EV2_POWER_EDG=/tmp/ev2-audit-edg EV2_POWER_FITCALC=/tmp/ev2-audit-fit
for pilot in component power manufacturer; do python -B -m unittest discover -s "$ev2/pilot/$pilot" -v; done
(cd "$ev2/pilot/expansion" && EV2_EXPANSION_PDF_DIR=/tmp/ev2-expanded-private python -B -m unittest -v test_expansion)
```

Validate each expansion artifact private byte-for-byte against its
manifest before using `import_modules.py`. Do not substitute fresh
Pololu downloads if their digests differ.
