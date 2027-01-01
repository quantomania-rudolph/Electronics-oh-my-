# Independent source expectations for the power review

Frozen against reviewed-head identifier `c4b779ad249eb30bfa28f7b1826380336c1ba8d2`
before opening its generated packs, selection or tests. Read the source pins from
its manifest and inspected those upstream check definitions.

- EDG forward voltage is the source envelope contained in the intersection of
  the forward sink envelopes. Forward sum of sink currents fits the source
  interval. With limit [0, 5], [1, 4] and [0, 5] fit; [4, 6] does not.
  Neither an empty aggregate nor a missing sink may become a fabricated limit.
- The six reverse checks first protect capability, reverse-source cardinality
  and voltage/current directions. Reverse voltage in both operating windows,
  the forward voltage in the source absorption window, and the reverse drawn
  current in the sink capabilities are distinct from forward power. Hold these
  until the signed directions, scenario guards and membership can be carried.
- Battery voltage requires explicit ground-referenced addition. With requested
  relative voltage [3, 4], reference [1, 1], the permissible absolute interval
  is [4, 5]. Its requested current is checked against output capability. The
  capacity condition deliberately uses the upper bound, so [5, 10] with a
  requested 8 clears the upstream expression but cannot guarantee 8.
- Fuse selected-device trip and hold envelopes are inside the respective
  requested selection windows, with different trip and hold semantics and
  applicable conditions. Fuse voltage is the reverse applicant direction:
  operating voltage is contained by the selected rating envelope. Regulator
  output lies inside the requested output envelope.
- EDG high-priority FET path lower voltage must strictly exceed its low-path
  upper voltage. For high [5,6] and low [3,4], yes. For [4,6] and [3,4], no.
  The other diode comparison subtracts a lower diode drop from an upper rail
  endpoint, then compares with the lower endpoint of the opposing rail. It
  needs an explicit reviewed derived input.
- fitcalc iterates seven distinct pairs of magnitude and positive rating:
  maximum and pulse voltage, dissipation, current, gate-source,
  collector-base and emitter-base voltage. Positive rating 10 and signed
  observation -10 gives unity and no hard overstress, while -11 does. A
  warning at 0.8 is a configurable policy outcome and cannot be treated as a
  universal bound. Missing, zero, or negative rating yields no upstream
  ratio and must be unknown in EV2. Any transposition from point stress to
  interval comparison must use a nonnegative magnitude and the adverse
  rating endpoint. For magnitude [8,9] and uncertain rating [8,10],
  the claimed comparison cannot establish PASS. VoltageKey substitutes
  class-specific physical quantities. Keep terminal pairs distinct, and
  confine any DC adaptation to explicit matching source, time and thermal
  applicability. Thermal derating, ambient/junction issues, polarized
  reverse stress, warning policy and worst-of-sweep need separate semantics.
