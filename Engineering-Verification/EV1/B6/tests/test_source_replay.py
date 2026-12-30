"""Source-backed CLI replay. The standard suite always verifies unavailable-byte behavior.

Set EV1_B6_PDF_DIR to additionally require the genuine-byte test in the runner.
Direct invocation always requires the private PDF directory.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from b6_fixtures import SECTORS, vertical
from checks import canonical_json
from verification import __file__ as api_file

BAD_DEMAND = {"motion": "40", "power": "30", "sensing": "6"}
CLI = Path(api_file).with_name("cli.py")


def replay(pdf_dir):
    cases = []
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp, "design.json")
        for sector, (doc, _, _, _, _, expected) in SECTORS.items():
            evidence = Path(pdf_dir, doc + ".pdf")
            for kind, design, verdict in (
                ("nominal", vertical(sector), "PASS"),
                ("outside", vertical(sector, demand=BAD_DEMAND[sector]), "FAIL"),
                ("derived", vertical(sector, derived_demand=True), "UNKNOWN"),
            ):
                path.write_text(canonical_json(design), encoding="ascii")
                command = [sys.executable, str(CLI), "run", str(path), "--source", f"{doc}={evidence}"]
                outcome = subprocess.run(command, capture_output=True, check=False)
                if outcome.returncode not in (0, 1):
                    raise AssertionError(outcome.stderr.decode())
                output = json.loads(outcome.stdout)
                if output["source_artifacts"][doc]["state"] != "verified":
                    raise AssertionError(output["source_artifacts"])
                check = output["b5"]["semantic"]["checks"]["rail"]
                if check["status"] != verdict or output["trace"]["values"]["rating"] != expected:
                    raise AssertionError((check, expected))
                if not check["inputs"]["rating"]["assertion"]["locator"] or output["qualification"] != "not_evaluated":
                    raise AssertionError(check)
                if kind == "derived" and check["diagnostic"] != "UNREVIEWED_DEMAND":
                    raise AssertionError(check)
                cases.append((sector, kind, verdict, output["status"]))
    return cases


class VerifiedSourceReplay(unittest.TestCase):
    def test_source_byte_gate_and_scoped_replay(self):
        if "EV1_B6_PDF_DIR" in os.environ:
            results = replay(os.environ["EV1_B6_PDF_DIR"])
            self.assertEqual(len(results), 9)
        else:
            # Offline fixtures still exercise every sector through the CLI. Explicit
            # verification requires the separately supplied, rights-restricted PDFs.
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp, "design.json")
                for sector, (doc, *_) in SECTORS.items():
                    with self.subTest(sector=sector):
                        path.write_text(canonical_json(vertical(sector)), encoding="ascii")
                        outcome = subprocess.run([sys.executable, str(CLI), "run", str(path)],
                                                 capture_output=True, check=False)
                        self.assertEqual(outcome.returncode, 1, outcome.stderr)
                        output = json.loads(outcome.stdout)
                        self.assertEqual(output["source_artifacts"][doc]["state"], "missing")
                        self.assertIsNone(output["b5"])


if __name__ == "__main__":
    for case in replay(sys.argv[1]):
        print(*case)
