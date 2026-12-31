"""Source-native operator inventory and exact independent synthetic cases.

EDG ba2695c: VoltagePorts 66,69,84,88,92,99; PowerConditioning 32,113;
Battery 16,17; Fuse 51,52,53; VoltageRegulator 41; AnalogPort 61,63,64,66;
DigitalPorts 94,105,117; CrystalPort 19; GroundPort 49; Resistor 316;
Led 222. fitcalc 1a4067d derating.go uses P/Pmax and Overstress above
unity, with magnitude required here as an independently reviewed input.
"""

WITHIN = (
    *(f"EOM-R-{i}@1" for i in (*range(200001, 200007), *range(200009, 200015))),
    *(f"EOM-R-{i}@1" for i in range(300001, 300012)),
)
UPPER = ("EOM-R-200007@1", "EOM-R-200015@1")
STRICT_LOWER = ("EOM-R-200008@1",)
# Deliberately uses partial overlap for range poison.
CASES = {
    "within": (
        (("7/3", "11/3"), ("2", "4"), "PASS"),
        (("3", "13/3"), ("2", "4"), "FAIL"),
        (("2", "4"), ("2", "4"), "PASS"),
        (None, ("2", "4"), "UNKNOWN"),
    ),
    "upper": (
        (("7/3", "7/3"), ("3", "3"), "PASS"),
        (("10/3", "10/3"), ("3", "3"), "FAIL"),
        (("3", "3"), ("3", "3"), "PASS"),
        (None, ("3", "3"), "UNKNOWN"),
    ),
    "strict_lower": (
        (("10/3", "10/3"), ("3", "3"), "PASS"),
        (("7/3", "7/3"), ("3", "3"), "FAIL"),
        (("3", "3"), ("3", "3"), "FAIL"),
        (None, ("3", "3"), "UNKNOWN"),
    ),
}
