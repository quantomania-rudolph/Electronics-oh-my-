"""Perturb one B5 branch at a time and require its independent oracle to fail."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile


MUTATIONS = (
    ("inclusive_becomes_strict", "checks", 'return a <= b if equality == "inclusive" else a < b',
     "return a < b", "test_strict_lower_equality_and_cross_component_evidence"),
    ("overlap_passes", "checks", 'return "UNKNOWN", "POSSIBLE_VIOLATION"',
     'return "PASS", "POSSIBLE_VIOLATION"', "test_shared_reference_modules"),
    ("threshold_uses_favorable_bound", "checks", "proved = ordered(demand.hi, limit.lo)",
     "proved = ordered(demand.hi, limit.hi)", "test_synthetic_threshold_uses_both_adverse_bounds"),
    ("invariant_owner_ignored", "checks", 'if check["component"] != owner:',
     "if False:", "test_exact_obligation_identity"),
    ("review_subject_digest_ignored", "operations", 'record["subject_digest"] != target["digest"]',
     "False", "test_canonical_and_stale_review"),
    ("follow_up_early", "operations", 'timestamp(last) + timedelta(days=3) <= when',
     'timestamp(last) + timedelta(days=2) <= when', "test_request_replay_time_boundary_and_metadata"),
)


def main():
    root = Path(__file__).resolve().parents[2]
    upstream = [root / f"B{stage}" for stage in range(1, 5)]
    for name, module, before, after, test in MUTATIONS:
        with tempfile.TemporaryDirectory() as directory:
            patched = Path(directory)
            for candidate in ("checks", "operations"):
                shutil.copy(root / "B5" / f"{candidate}.py", patched)
            source = patched / f"{module}.py"
            code = source.read_text()
            if code.count(before) != 1:
                raise SystemExit(f"{name}: mutation anchor is absent or ambiguous")
            source.write_text(code.replace(before, after))
            paths = [patched, root / "B5/tests", *upstream, *(stage / "tests" for stage in upstream)]
            env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, paths)))
            selector = f"test_independent_b5.IndependentB5.{test}"
            command = [sys.executable, "-m", "unittest", "-v", selector]
            result = subprocess.run(command, cwd=patched, env=env, capture_output=True, text=True)
            if result.returncode != 1 or f"FAIL: {test}" not in result.stderr:
                raise SystemExit(f"{name}: no expected assertion failure\n{result.stdout}{result.stderr}")
            print(f"Detected {name} with {test}")


if __name__ == "__main__":
    main()
