"""Source replay and exact EV1 predicate checks for the component pilot."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from import_edg import HERE, MANIFEST, compile_packs, pin

EV2 = HERE.parents[1]
EV1 = EV2.parent / "EV1"
for stage in ("B1", "B2", "B3", "B4", "B5"):
    sys.path.insert(0, str(EV1 / stage))
from checks import _compare
from propagation import Interval


PACKS = HERE / "packs"
CASES = json.loads((HERE / "predicate-cases.json").read_bytes())["cases"]
EXPECTED = {
    "gold": "PASS",
    "poison": "FAIL",
    "boundary": "PASS",
    "missing": "unknown",
}


class ComponentPilot(unittest.TestCase):
    def test_exact_committed_packs_use_public_cli(self):
        output = subprocess.check_output([
            sys.executable, str(EV2 / "catalog.py"), "import",
            *map(str, sorted(PACKS.glob("*.json"))),
        ])
        result = json.loads(output)
        component = result["packs"][pin("P", 1)]
        self.assertEqual(component["import"], {
            "accepted": 11, "rejected": 35, "duplicate": 0, "quarantined": 0,
        })
        self.assertEqual(result["packs"][pin("P", 2)]["count"], 42)

    def test_reimport_is_byte_exact_and_idempotent(self):
        checkout = Path(os.environ["EV2_EDG_CHECKOUT"])
        with TemporaryDirectory() as directory:
            command = [sys.executable, str(HERE / "import_edg.py"), str(checkout), directory]
            for _ in range(2):
                subprocess.run(command, check=True)
                for committed in PACKS.glob("*.json"):
                    self.assertEqual((Path(directory) / committed.name).read_bytes(),
                                     committed.read_bytes())

    def test_byte_drift_fails_closed(self):
        original = Path(os.environ["EV2_EDG_CHECKOUT"])
        with TemporaryDirectory() as directory:
            checkout = Path(directory)
            for entry in MANIFEST["files"]:
                path = entry["path"]
                (checkout / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(original / path, checkout / path)
            changed = checkout / MANIFEST["files"][0]["path"]
            changed.write_bytes(changed.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "pin mismatch"):
                compile_packs(checkout)

    def test_committed_expressions_on_frozen_cases(self):
        rules = json.loads((PACKS / "component.json").read_bytes())["rules"]
        self.assertEqual({rule["pin"] for rule in rules},
                         {pin("R", int(number)) for number in CASES})
        for rule in rules:
            number = str(int(rule["pin"].split("-")[-1].split("@")[0]) - 300000)
            case = CASES[number]
            expr = rule["expression"]
            self.assertEqual(expr["demand"], "demand")
            self.assertEqual(expr["limit"]["binding"], "limit")
            self.assertEqual(rule["review"]["state"], "candidate")
            observations = {key: rule["cases"][key] for key in EXPECTED}
            self.assertEqual(observations, {key: [f"component:{number}:{key}"] for key in EXPECTED})
            for label, expected in EXPECTED.items():
                with self.subTest(rule=rule["pin"], case=label):
                    if case[label] is None:
                        self.assertEqual(rule["missing"], expected)
                        continue
                    demand = Interval(*case[label])
                    limit = Interval(*case["limit"])
                    actual, _ = _compare(demand, limit, expr["op"], expr["equality"], expr["overlap"])
                    self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
