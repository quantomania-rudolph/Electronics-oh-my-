"""Bounded reviewer replay. Run with EV2_REFERENCE_STUDY on the exact builder tree."""
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, os.environ["EV2_REFERENCE_STUDY"])
import actuator
import study
from verification import run


def actuator_engine_probe():
    blob = b"Explicit synthetic evidence bytes for independent engine mutation only"
    design, artifacts = actuator.fixture(blob, "gold")
    invalid = run(design, artifacts=artifacts)
    assert invalid["status"] == "blocked" and invalid["trace"] is None
    print("Original source pin rejects synthetic bytes")
    # New in-memory fixture pin only. No manufacturer bytes are being admitted.
    original = actuator.PIN
    actuator.PIN = sha256(blob).hexdigest()
    try:
        for label, force, diagnostic in (
            ("gold", "200", "INCLUSION_PROVED"),
            ("poison", "520", "VIOLATION_PROVED"),
        ):
            design, artifacts = actuator.fixture(blob, label)
            report = run(design, artifacts=artifacts)
            check = report["b5"]["semantic"]["checks"]["force"]
            assert report["trace"]["values"]["actuator-force"] == [force, force]
            assert (check["status"], check["diagnostic"], check["exploratory_comparison"]) == (
                "UNKNOWN", "UNREVIEWED_DEMAND", diagnostic)
            print(label, force, check["status"], check["diagnostic"], diagnostic)
        design, artifacts = actuator.fixture(blob, "gold")
        registry = design["registry"]["quantities"]
        registry["q.ratio"] = actuator.q("1", "3", "3", key="ratio")
        # 61/244 equals 1/4, but 61 s exceeds the frozen 60 s ceiling.
        assert Fraction(61, 244) == Fraction(1, 4)
        registry["q.duty"] = actuator.q("1", "0.25", "0.25", key="duty")
        actuator.repin(design)
        report = run(design, artifacts=artifacts)
        assert report["trace"]["values"]["actuator-force"] == ["300", "300"]
        assert report["b5"]["semantic"]["checks"]["duty"]["status"] == "PASS"
        print("Mutated gain yields 300 N. Scalar duty PASS does not close 61 s on-time.")
    finally:
        actuator.PIN = original


def can_input_probe():
    with TemporaryDirectory() as directory:
        for voltage, verdict in (("24", "PASS"), ("37", "FAIL")):
            path = Path(directory) / voltage
            path.mkdir()
            rails = deepcopy(study.DESIGNS["can"])
            source, _, loads = rails[0]
            rails[0] = source, voltage, loads
            _, _, _, report, rail = study.authored(study.Cli(), "can", rails, path)
            values = report["trace"]["values"]
            assert list(map(Fraction, values[f"r{rail}.total"])) == [Fraction("0.07")] * 2
            assert list(map(Fraction, values["study.aggregate_power"])) == [Fraction("0.35")] * 2
            assert study.checks(report) == {"r0.l0": verdict}
            assert report["status"] == "blocked"
            print(voltage, verdict, "0.07 A, 0.35 W, blocked")


if __name__ == "__main__":
    actuator_engine_probe()
    can_input_probe()
