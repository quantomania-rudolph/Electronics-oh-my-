# Frozen OTS integration scope addendum

This scope implements the founder's clarification received after the
initial freeze but before library discovery or guided execution. The
initial label file remains intact. The battery/RECOM logger retains its
pack and packaged converter. Subsequent design scope changes apply
only to this reference study. The original seven-design gate stays HOLD.

- The positioning controller uses purchased Pololu item 4039,
  DRV8256P carrier, as a black box. Its external VIN/return is 24 V.
  Supplier operating envelope is 4.5–48 V with the 48 V battery
  restriction. The frozen bench 24 V remains PASS and 49 V FAIL.
  Separate motor output is a synthetic continuous 0.8 A requirement,
  with 2.0 A adverse continuous load and absent thermal conditions
  UNKNOWN. Pololu publishes about 1.9 A continuously and 6.4 A
  momentary with cooling dependence. Count output capability as
  evidence pending until an applicable mounting/thermal operating
  point is established; no verified PASS at the nominal requirement
  from this fixture. Internal VREF regulation is N/A to the black-box
  integration gate. Original chip polarity remains an auxiliary label
  only. External IN/IN/control levels and exact carrier-to-motor
  wiring remain open. Exact terminal assembly, gauge, mounting and
  connector/contact ratings are unavailable.
- The communications design integrates purchased Seeed CAN-BUS Shield
  V1.2 with its documented Arduino-compatible SPI host (modeling
  Arduino UNO), DB9 external interface and on-board 120 Ω termination
  in the unmodified board. DDR-30G-5 remains the upstream nominal 5 V
  supply. Use the frozen 0.05 A shield / 0.02 A control load allocation
  as synthetic design demand. Internal HGV VCC/VIO requirements and the
  synthetic separate 3.3 V rail no longer apply. Exact external module
  input tolerance and host-feed path are unresolved. Termination needs
  explicit endpoint count, cable and intervening terminations, absent in
  this compact fixture; the nominal 120 Ω board resistor is insufficient.
  Non-battery control remains unchanged.
- Pack, charger, and BMS are separate purchased interfaces for the logger.
  Exact installed BMS/charger settings, harness/connector and qualified
  input limits for the instrumentation load remain open. The pack manual
  establishes module-level references under named conditions, even where
  current authoring leaves the exact scenarios unresolved.

The new scoped matrix replaces drive motor_regulation with motor_output
and adds applicable drive external_control and wiring. It replaces
CAN VCC with module_supply and marks the old VIO row N/A without adding
an internal substitute. Applicable denominator is 15 rows, with 13
critical. The original seven-design denominator remains 83/44.
No manufacturer reference design claim or physical qualification.

Pinned private HTML snapshots used for exact source identity:
- [Pololu 4039 specs](https://www.pololu.com/product/4039/specs), 55,999 bytes,
  SHA-256 2b58f3cfeb94957e1434eadbea626acb06cc5848bd57dde1fc9f049686dd828c.
- [Seeed CAN-BUS Shield V1.2](https://wiki.seeedstudio.com/CAN-BUS_Shield_V1.2/),
  89,321 bytes, SHA-256 9f33f2c4359f58b1845edca08f92757be788c1de09a2ec9949792d0f6e7dd4b2.
Only narrow facts and URLs are recorded in Git. The page snapshots stay
private. A changed published document needs review before repinning.
