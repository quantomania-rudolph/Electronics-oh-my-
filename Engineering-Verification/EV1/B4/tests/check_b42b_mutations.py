from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]).resolve()
python = sys.executable
source = Path("B4/propagation.py")
mutations = [
    ("lose cancellation", 'sign * value', 'value', "case='L1'", 'test_uncertainty*.py'),
    ("collapse symbols", 'key = (identity["symbol"], identity["realization"], *scope)',
     'key = ("collapsed",)', "case='L2'", 'test_uncertainty*.py'),
    ("drop nonlinear remainder", ' + dx * dy', '', "case='N2'", 'test_uncertainty*.py'),
    ("allow zero denominator", 'raise DomainError("denominator interval includes zero")',
     'return Interval(0, 0)', 'test_zero_denominator_withholds_output', 'test_uncertainty*.py'),
    ("ignore unknown guard", 'statuses[rid] = "unknown_guard"', 'statuses[rid] = "inactive"',
     'test_unknown_guard_not_executed', 'test_propagation.py'),
    ("publish partial outputs", 'staged[vid] = _output_interval(result, records[vid])',
     'staged[vid] = values[vid] = _output_interval(result, records[vid])',
     'test_invalid_later_role_does_not_publish_valid_prefix', 'test_uncertainty*.py'),
]
for name, original, poison, witness, pattern in mutations:
    with tempfile.TemporaryDirectory() as temp:
        dest = Path(temp) / "EV1"
        shutil.copytree(root, dest, ignore=shutil.ignore_patterns("__pycache__"))
        target = dest / source
        pristine = target.read_text()
        assert pristine.count(original) == 1, name
        target.write_text(pristine.replace(original, poison))
        run = subprocess.run(
            [python, str(dest / "run_contract_tests.py"), "B4", "--pattern", pattern],
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            capture_output=True, text=True)
        failures = [line for line in run.stderr.splitlines() if line.startswith("FAIL:")]
        found = any(witness in line for line in failures)
        print(f"{name}: exit={run.returncode}, intended assertion={found}, failures={len(failures)}")
        if not found:
            print(failures)
