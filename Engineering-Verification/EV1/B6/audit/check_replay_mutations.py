"""Independently perturb the repaired CLI and API replay-option boundaries."""
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from check_mutations import EV1, invoke


CASES = (
    ("cli", 'kwargs["expected_lock"] = read(args.lock)',
     'if read(args.lock) is not None: kwargs["expected_lock"] = read(args.lock)',
     "supplied_null_lock_and_workflow_are_malformed", "--lock"),
    ("cli", 'kwargs["workflow"] = read(args.workflow)',
     'if read(args.workflow) is not None: kwargs["workflow"] = read(args.workflow)',
     "supplied_null_lock_and_workflow_are_malformed", "--workflow"),
    ("verification", "if expected_lock is not _OMITTED:",
     "if expected_lock is not _OMITTED and expected_lock is not None:",
     "@test_api_rejects_explicit_nonrecord_replay_options", "expected_lock"),
    ("verification", "if workflow is _OMITTED:",
     "if workflow is _OMITTED or workflow is None:",
     "@test_api_rejects_explicit_nonrecord_replay_options", "workflow"),
    ("verification", 'if canonical_json(lock) != canonical_json(manifest["audit_lock"]):',
     "if False:", "lock_current_and_changed_design", "test_lock_current_and_changed_design"),
)


def main():
    killed = 0
    controls = set()
    with TemporaryDirectory() as directory:
        root = Path(directory)
        for number in range(1, 7):
            stage = f"B{number}"
            shutil.copytree(EV1 / stage, root / stage, ignore=shutil.ignore_patterns("__pycache__"))
        for module, original, replacement, test, failure_marker in CASES:
            path = root / "B6" / f"{module}.py"
            body = path.read_text(encoding="utf-8")
            if test not in controls:
                baseline = invoke(root, test)
                if baseline.returncode:
                    print(baseline.stderr)
                    return 1
                controls.add(test)
            if body.count(original) != 1:
                raise ValueError(f"Expected one mutation site in {module}: {original}")
            path.write_text(body.replace(original, replacement), encoding="utf-8")
            try:
                result = invoke(root, test)
            finally:
                path.write_text(body, encoding="utf-8")
            rejected = (result.returncode == 1 and "ERROR:" not in result.stderr
                        and any(line.startswith("FAIL:") and failure_marker in line
                                for line in result.stderr.splitlines()))
            killed += rejected
            print(f"{module} {failure_marker}: {'detected' if rejected else 'not detected'}")
            if not rejected:
                print(result.stderr)
    print(f"{killed}/{len(CASES)} mutations detected on {len(controls)} passing controls")
    return int(killed != len(CASES))


if __name__ == "__main__":
    sys.exit(main())
