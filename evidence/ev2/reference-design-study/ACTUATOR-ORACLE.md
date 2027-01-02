# Frozen bounded electromechanical supplement

An independent follow-on to the already frozen purchased-module study.
The earlier reference-study rows and the seven-design gate are unchanged.
This is a hypothetical guarded bench lever fixture built around the
purchased Glideforce LACT12-12V-20, Pololu item 2312, 12 V, 20:1,
without feedback. Its body and rod clevis/mount interfaces are declared
axial and aligned throughout the narrow modeled position. The lever has
synthetic instantaneous perpendicular moment arms of 50 mm at the
actuator and 100 mm at the external load. These are declared static
geometry, with negligible friction for the fixture, rather than a model
of the entire travel or a measured product assembly.

Use [Pololu item 2312 specifications](https://www.pololu.com/product/2312/specs)
as exact seller-published module evidence. The privately downloaded
55,728 byte snapshot hashes to
`baa930985544587eb9ce4287bbcc98ba32faf45eb621bd76ad746188b35b7b07`.
The exact sheet identifies nominal 12 V operation, 11.8 in usable
stroke, 110 lbf dynamic force, and 25% duty cycle with at most one
minute of continuous operation in four minutes. The same page rounds
equivalent force into multiple units. For this study adopt a conservative
480 N external design ceiling, below 110 lbf using 4.448221615 N/lbf.
Use only the dynamic rating for a moving scenario. Holding, bracket
stress, off-axis loads and reliability are independent unresolved checks.

| Family | Critical | Independently frozen label |
| --- | --- | --- |
| Axial force and lever relation | Yes | 100 N load × (100/50) = 200 N actuator demand, under 480 N. 260 N load → 520 N, over both 480 N and the source's rounded 500 N. Missing input/source → UNKNOWN; published static ratings do not resolve it. |
| Usable shaft travel | Yes | 11.8 × 25.4 = 299.72 mm. Synthetic 250 mm under, 310 mm over. Unknown linkage envelope stays UNKNOWN even if shaft travel fits. |
| Operating duty | Yes | 45 s on / 240 s = 18.75% under and ≤60 s. 70 s / 240 s exceeds both. Missing cycle/ambient stays UNKNOWN. |
| Electrical interface | Yes | Exact nominal 12 V. Bench supply assumptions: 8 A startup capability vs published 7 A inrush, 6 A adverse, missing source/harness/driver evidence UNKNOWN. Current budget is a conditional screening inequality. |
| Speed under task-specific load | Yes | Source has no-load and max-load points. Unknown intervening profile stays UNKNOWN without validated curve and time target. |
| Mounting, clevis and final load path | Yes | Purchased bracket interfaces exist. No admissible structural rating, installed geometry over stroke, side-load or fastener evidence, so UNKNOWN. |

The exact hand-calculated force values and scalar comparison polarity
are frozen independent of the engine. Native EV1 B5 may abstain for
derived demand lacking reviewed evidence lineage. This is a binding/
engine capability result, while an absent matching shipped rule is a
catalog gap. Source facts and test-only synthetic graph inputs remain
separate. No dynamic simulation, hardware permission or qualification.
