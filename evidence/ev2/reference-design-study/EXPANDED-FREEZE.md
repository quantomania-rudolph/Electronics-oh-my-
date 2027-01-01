# Expanded pre-output relevance freeze

Candidate PR #15 `9c2f998edad84761eb5de36dd16dea7b5ca8630d`. All
previous oracles and matrices are intact. Labels below precede all
expanded retrieval scoring and application execution.

For the original 83/44 study, credit 500001 to rail current for
stepper_stage, can_node and redundant_supply only where the exact
DDR-30G-5 supplies the modeled downstream load. Credit 500005 to
redundant_supply rail voltage for each exact DR-RDN20 input, without
assigning reverse/OR behavior to the input window. Both are bounded
opportunities in already eligible families. Other new module pins
receive no original-family credit. Do not infer a carrier from a
silicon part, a compatible pack from a nominal rail, or wire ampacity
from a connector. The prior 26/12/4 relevance rules stay unchanged.

For the 15-family OTS study, 500001 is relevant to can rail current
(alongside the existing current candidate). 500048 is relevant to the
drive's exact Pololu 4039 bench input; 500049 and 500050 are relevant
to external control as bounded module supply/logic and frequency
screens. The continuous motor-output case is not served by 500051's
short peak rating. None of the new pins supplies exact DDR-30G-5
input tolerance, Seeed host feed or termination, or harness evidence.
Victron 500064 and 500065 are neighboring scopes only: neither rates
the logger's 5 V rail nor substitutes for the exact pack charge-target
requirements. Prior pin labels stay in force.

The four 500073–500076 pins are retrospective study-targeted cards.
500073 fits the force type and exact moving axial 12 V module; the
489 N conservative published comparison passes 200 N and 485 N
and fails 520 N. Independently compare the same forces to the 480 N
study design ceiling. 500074 screens shaft travel against the
11.81 inch specification row (0.299974 m); 0.25 m passes and
0.31 m fails. The earlier conservative 11.8 inch bound and frozen
labels remain unchanged. 500075 and 500076 jointly cover the single
original duty-family row, requiring both on-time and fraction. The
six corrective outcomes remain unchanged; the separately declared
60 s control is scoped to the documented duty example. 500076 is
an authored policy, not broad independent evidence of allowable
continuous on-time in every operating regime. No additional
actuator critical family is covered by these four cards.

DDR-30G-5 p.2 exact 6 A output, DR-RDN20 p.1 21–28 V input, and
Victron pack identity were reviewed against existing pinned originals.
Prior private Pololu bytes remain usable for the unchanged baseline
fixture and are not the expanded catalog source. Newly pinned
4039 `aa57db14634166573041b0b33a169a4f72c7ff3303fdc5dece4a0165a63ffc3b`
and item 2312 `1b60322cb32716814391d481e76eae141e5f20dec27380004506785f1eb5e6c3`
require exact authenticated bytes for expanded application. No source
equivalence is inferred from matching titles or overlapping limits.
Unverified source bytes must produce no reviewed guided PASS.
