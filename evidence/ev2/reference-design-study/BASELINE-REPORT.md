# Independent purchased-module reference study — baseline

Exact PR #15 `f787418d17a223aae43dccd0f8d3f3383419f5ab`. The
earlier seven-design, 83 eligible / 44 critical HOLD is separate and
unchanged. This study uses three source-backed hypothetical module
integration fixtures, without a claim that a manufacturer supplied or
physically qualified the integrated design.

The source-backed proposal froze at
`8a15e4e6a39537907e41108119bf5d79a535ae76`.
The founder's purchase/integration clarification was encoded at
`ce8e4e85e2e0ef6ca5031f11aacba2505ac9669f` before any library or
EV1/guided run. The purchased-module matrix uses the latter scope and
keeps the earlier proposal intact. No expanded source pack was evaluated.

| Stage | Applicable design-family pairs |
| --- | ---: |
| Scoped design opportunities | 15, including 13 critical |
| Exact source or independently specified derived relationship exists | 11/15 |
| Appropriate named-discovery card | 6/15, including 5/13 critical |
| Exact operand binding exercised through baseline or authored native EV1 | 6/15 |
| Deterministic comparison or derivation completed | 6/15, including 4/13 critical |
| Scoped independently frozen oracle agreement | 6/6 completed |

The stage counts are separate, since authored native checks can close
a small scoped fixture even when discovery has no matching card.
Available source includes a conditional module capability card cited by
its manufacturer, where actual conditions may remain unknown. It also
includes exact declared synthetic operands for the power/current
calculations. Partial rail evidence, such as a board resistor without
bus topology, is recorded separately. Three out-of-scope rows are N/A.
[Matrix](matrix.tsv)

Original text retrieved three relevant card/intent pairs from 32 cards.
Named retrieval returned six relevant pairs from 27 cards. The logger
found the exact RECOM and three Victron cards, and the logger and CAN
workloads found the forward current family. The motor shortlist surfaced
IC-level candidates rather than Pololu 4039's module-level input,
thermal or IN/IN constraints. The CAN shortlist surfaced
TCAN1051HGV pin-level cards, which are the wrong component and scope
for the purchased Seeed shield. It omitted the DDR exact input window.
A Molex connector card offers an evidence lead only. It cannot rate the
unspecified conductor and assembled wiring.

## Actual execution and interventions

The Python authoring script reuses fixture constructors to write ordinary
EV1 B1/B2/B3/B5/B6 JSON. It adds one explicit B3 aggregate power relation
per design with the standard B4 VI operator. The engine propagates the
already declared simultaneous current sum into this new relation.
Discovery, planning, checking, export and replay are public CLI
subprocesses. Two source/lineage digest helpers are used during fixture
authoring because the command path has no equivalent receipt calculator
for those inputs. The runner records separate fixture-only operator
receipt data and never supplies independent or real-world approval.

Native EV1 computes 0.10 A and 0.50 W for the logger, 0.50 A and 12 W
for the drive, and 0.07 A and 0.35 W for the CAN interface. Simultaneous
branch poison raises them to 1.06 A and 5.30 W, 1.50 A and 36 W,
and 0.29 A and 1.45 W respectively. The script makes the independent
modeled-budget comparison, and the native engine returns exact numbers.
The B5 native external-input windows return three gold PASS and three
poison FAIL outcomes. The driver document is the exact carrier
snapshot with module-specific conditions. The Mean Well case uses the
exact G-5 input window. Missing pinned artifacts block native outputs.

The separately exercised shipped RECOM candidate stays UNKNOWN.
In a temporary reviewed fixture copy with private exact bytes, the
guided run gives PASS at 12.8 V and FAIL at 6.5 V. Omitted binding,
stale lineage and tampered catalog bytes stay UNKNOWN. Stale separately
provisioned census approval is rejected. The reviewed fixture export
reproduces the authored input, and native B6 reproduces the guided
raw upstream report. Repeated guided CLI results agree exactly.

No critical false-safe outcome was observed in the exercised scenarios.
The matrix distinguishes nine uncompleted rows. Missing source evidence
includes exact installed BMS/charger settings, thermal measurement and
mounting conditions, conductor/contact/termination ratings, complete
bus endpoint data, and exact Seeed external input tolerance. Additional
model authoring includes explicit pack storage and charge scenarios, and
reviewed battery-pack evidence attached to the matching exact component.
The current pack predicates were discovered, and these states were
deliberately left unresolved in native execution. Drafting these modes
would improve fixture completeness. It cannot fill the physical gaps.
All fixture designs stay blocked. No physical qualification was tested.
[Raw runs and per-call byte/time counts](baseline.json)

## Reproduce baseline

Copy this directory into a detached checkout of the baseline SHA.
The old and new study freezes and raw results are on PR #16. The
HTML snapshots must match the addendum pins. If manufacturer pages
change, use the retained private approved originals or record a source
miss. Do not silently repin. Leave original downloads outside Git.

```sh
python -B evidence/ev1/datasheets/fetch_datasheets.py --output-dir /tmp/ev2-audit-pdfs
mkdir -p /tmp/ev2-reference-sources
curl -fsSL https://www.pololu.com/product/4039/specs -o /tmp/ev2-reference-sources/pololu-4039.html
curl -fsSL https://wiki.seeedstudio.com/CAN-BUS_Shield_V1.2/ -o /tmp/ev2-reference-sources/seeed-can-v1.2.html
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-audit-pdfs EV2_REFERENCE_HTML_DIR=/tmp/ev2-reference-sources \
  python -B evidence/ev2/reference-design-study/study.py > /tmp/reference-baseline.json
```

No production change or merge. Rerun against a separately provided
expanded pin using the same OTS labels and case scope. Ask the
independent critical reviewer to challenge module identity, both pinned
HTML rows and unresolved evidence dispositions before any acceptance.

## Electromechanical supplement

Separate actuator oracle froze at
`36ffb0dbff9be81955d46264063a06ab691c33af` before its execution.
The exact purchased 12 V Glideforce LACT12-12V-20 OEM-branded
module is a separate fixture. Its checked supplier snapshot records
usable stroke, dynamic force and duty. The prior matrix denominator is
unchanged. The supplement has six critical rows and its own
[matrix](actuator-matrix.tsv).

The single named-product text query returned three chip-specific motor
cards and zero matching actuator force, travel or duty cards. I authored
an external axial mechanical connection, a declared lever calculation
through the existing B3/B4 standard fulcrum adapter, three scoped native
B5 checks and exact supplier evidence. No core edit. EV1 propagated
200 N gold and 520 N adverse. Exploratory B5 force diagnostics agree
with the frozen polarity and the native force result stays UNKNOWN with
`UNREVIEWED_DEMAND` for both. This is a derived-demand admission gap
after successful graph binding and propagation. The independent
design ceiling is 480 N. The native sourced comparison uses 110 lbf
projected to SI. Both thresholds give the same case polarity.

Shaft travel and duty checks gave PASS/PASS at 250 mm and 45/240,
FAIL/FAIL at 310 mm and a conservative rational enclosure of 70/240.
Missing pinned bytes suppressed both propagation and checks. The
electrical inrush screen is only the independent comparison of the
declared 8 A or 6 A budget against 7 A published inrush. Speed,
load-path/clevis structural verification and rated interface/assembly
evidence remain open. Cooling dependence is tracked via relevant
conditions. No timing, combined-load, interlock or physical test was
executed. All controls repeat identically through the native CLI.
[Raw actuator results](actuator-baseline.json)

The main study made 49 calls, issuing 711,797 stdout bytes in roughly
19 seconds of subprocess wall time, including evidence and repeated
reports. The supplement made eight calls. No model tokens or billing
were measured. In the tampered catalog-copy control a verified B6
copy of the same document still supplied valid bytes. When both
source paths were tampered, the rule returned UNKNOWN. This was
explicitly classified as redundant authenticated provenance rather
than accepting corrupted bytes.

For the mechanical supplement, additionally stage the pinned
supplier HTML privately and run:

```sh
curl -fsSL https://www.pololu.com/product/2312/specs -o /tmp/ev2-reference-sources/glideforce-2312.html
EV1_TEST_DRIVE_PDF_DIR=/tmp/ev2-audit-pdfs EV2_REFERENCE_HTML_DIR=/tmp/ev2-reference-sources \
  python -B evidence/ev2/reference-design-study/actuator.py > /tmp/actuator-baseline.json
```
