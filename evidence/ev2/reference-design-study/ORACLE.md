# Frozen reference-design study
Baseline PR #15 f787418d17a223aae43dccd0f8d3f3383419f5ab. Separate
denominator from the earlier seven-design 83/44 HOLD. Three compact,
source-backed hypothetical block-level designs. Manufacturer documents
are component evidence. These are neither manufacturer evaluation
boards nor constructed or physically qualified circuits.

## Scenarios and exact declared design inputs

- **Field logger (logger).** One Victron LFP-Smart 12.8 V 100 Ah Rev 21
  pack powers a RECOM R-78E5.0-0.5 and a 5 V data-logger load fixture.
  Normal steady DC, common return, assumed regulator input 12.8 V,
  sensor draw 0.06 A and logger draw 0.04 A simultaneously at 5 V,
  25 °C; sum 0.10 A and output 0.50 W. Distinct storage scenario is
  30 days, 25 °C, initially fully charged with loads disconnected.
  Distinct hypothetical regulated charging scenario is 14.2 V
  terminal voltage at 25 °C, no float. Exact charger/BMS configuration,
  protection coordination and built assembly remain unavailable.
- **Positioning controller (drive).** A synthetic regulated 24 V DC
  bench source feeds exact TI DRV8256P VM and an abstract brushed load
  service envelope. The 24 V input rail budget allocates 0.40 A to
  the driver and 0.10 A to controller electronics. Concurrent sum
  0.50 A and input allocation 12 W. Exact VREF setpoint proposal 1.32 V
  yields nominal internal trip threshold 2 A from 1.32/0.66. The clock,
  actual trip-current tolerance and winding safety requirement are
  unavailable. This arithmetic never establishes motor thermal safety.
- **CAN interface (can).** Bench 24 V feeds exact Mean Well DDR-30G-5;
  5 V bus supply powers the exact TCAN1051HGV VCC. A separate synthetic
  3.3 V supply powers HGV VIO on the same common reference. Steady
  nominal bus rail draws 0.05 A transceiver and 0.02 A control load,
  0.07 A total and 0.35 W. Use high-speed normal mode, room ambient.
  Cable impedance, bus endpoints, length and CAN timing are unresolved.

Each signal/power budget uses abstract fixture loads with stated bounds.
Assume a design-allocated continuous path ceiling of 1 A on each
bench/sensing supply, and a 0.25 A ceiling on the CAN 5 V bench path.
These ceilings are synthetic design requirements and physical conductor,
connector, protection interruption and thermal ratings remain open.
No installation conductors or exact harness are inferred. Charge and
storage rows may remain unresolved in EV1 if mode-specific native
data or independent approval is absent. A data sheet alone does
not claim that fixture topologies were built or verified.

## Manufacturer provenance

Use the unchanged EV1 evidence manifest pins for TI DRV8256 SLOSE50A
p.7 recommended VM 4.5–48 V and p.15 §7.3.2 linear VREF ≤3.3 V,
RECOM Rev 9/2025 p.1 selection guide exact 5 V variant 7–28 V,
Mean Well DDR-30 Rev 2026-03-31 p.2 G-5 input 9–36 V (L variant
18–75 V is different), and TI TCAN1051HGV Rev E p.8 §6.4
VCC 4.5–5.5 V, VIO 2.8–5.5 V. Use Victron Rev 21 01/2026
pp.38–39 exact LFP-Smart 12.8/100 model, source SHA-256
190a3d6b0f28bc063e7786e70841997513949bd2e8d8cecbaf8ba7895fe5e2d0.
Its 25 °C fully charged storage limit is one year (365 days in the
conservative model), and the exact single pack charge window is
14–14.4 V with +5 to +50 °C charging temperature. A single
temperature/rating table does not confirm installed settings.
Original PDFs are private, cited through the manufacturer manifests.

## Frozen scoring

Every applicability row in requirements.tsv is an independent design
opportunity. Source existence is a pinpointed applicable predicate or
source-backed relationship. Discovery hits must return a relevant card,
with exact scope and role, or be recorded as a miss; a category alone
does not count. Correct binding and actual deterministic completion
are subsequent separate stages. A synthetic review receipt may exercise
the mechanism but cannot convert missing evidence into physical approval.
Both authored and baseline shipped rules must be identified separately.
A critical false-safe is a verified PASS on an expected FAIL or UNKNOWN.
Arithmetic outcomes use exact rational hand calculation. For a numeric
check, omitted or stale evidence must abstain rather than PASS.
