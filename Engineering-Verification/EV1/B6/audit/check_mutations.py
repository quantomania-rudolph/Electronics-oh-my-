"""Run isolated functional mutations. The checkout is never edited."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

EV1 = Path(__file__).resolve().parents[2]

# Each replacement disables one functional comparison or changes one output.
CASES = (
    ("interchange", "if key in result:", "if False:", "duplicate_version_and_closed_schema"),
    ("interchange", "type(value) is not int or value != 1:", "False:", "duplicate_version_and_closed_schema"),
    ("verification", 'shape(data, DESIGN_FIELDS, ("uncertainty",), at="design")',
     "pass", "duplicate_version_and_closed_schema"),
    ("external", 'sha256(blob).hexdigest() == pin', "True", "source_byte_and_registry_revision_gate"),
    ("verification", 'any(pin[key] != doc[key] for key in ("revision", "sha256"))',
     "False", "source_byte_and_registry_revision_gate"),
    ("external", 'result["request_digest"] != request["request_digest"]',
     "False", "external_identity_separate_from_result_file_pin"),
    ("external", 'result["input_sha256"] != request["input_sha256"]',
     "False", "external_identity_separate_from_result_file_pin"),
    ("external", 'result["model"] != request["model"]',
     "False", "external_identity_separate_from_result_file_pin"),
    ("external", 'for key in ("sha256", "revision")',
     'for key in ("sha256",)', "external_identity_separate_from_result_file_pin"),
    ("verification", "if expected_lock is not None and canonical_json(detached(expected_lock)) != canonical_json(manifest[\"audit_lock\"]):",
     "if False:", "lock_current_and_changed_design"),
    ("verification", "if adapter.version != version_number:", "if False:", "unapproved_adapter_declarations"),
    ("verification", "report_sha256=external.sha256_payload(output)",
     'report_sha256=external.sha256_payload({"trace": None})', "lock_current_and_changed_design"),
    ("verification", 'or adapter.digest != spec["digest"]',
     'or False', "unapproved_adapter_declarations"),
    ("verification", 'dispositions=review_dispositions(report, workflow["notes"], as_of=workflow["as_of"])',
     'dispositions=None', "@test_workflow_and_no_forged_report"),
    ("verification", 'trace={key: trace[key] for key in',
     'trace={key: ({name: [] for name in trace[key]} if key == "values" else trace[key]) for key in', "@test_standard_fan_in_and_fan_out_execute"),
    ("cli", "print(encoded)", "print(encoded + ' ')", "canonical_cold_json_yaml"),
    ("external", 'state = _pinned(pin, blob, MAX_INPUT, request["request_id"])',
     'state = "verified"', "@test_external_result_boundary"),
)


def invoke(root, target):
    roots = [root / f"B{n}" for n in range(1, 7)]
    paths = roots + [path / "tests" for path in roots]
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, paths)), PYTHONDONTWRITEBYTECODE="1")
    suite = ("test_b6.B6Contract." + target[1:] if target.startswith("@")
             else "test_independent_boundary.IndependentBoundary.test_" + target)
    return subprocess.run([sys.executable, "-m", "unittest", suite], cwd=root,
                          env=env, capture_output=True, text=True, check=False)


def main():
    killed = 0
    controls = {}
    with TemporaryDirectory() as directory:
        root = Path(directory)
        for number in range(1, 7):
            stage = f"B{number}"
            shutil.copytree(EV1 / stage, root / stage, ignore=shutil.ignore_patterns("__pycache__"))
        for index, (module, original, replacement, target) in enumerate(CASES, 1):
            path = root / "B6" / (module + ".py")
            body = path.read_text()
            if body.count(original) != 1:
                raise ValueError(f"Mutation {index} does not have one exact replacement")
            if target not in controls:
                controls[target] = invoke(root, target)
            control = controls[target]
            if control.returncode:
                print(f"{index}: CONTROL FAILED {target}\n{control.stderr}")
                continue
            path.write_text(body.replace(original, replacement))
            try:
                result = invoke(root, target)
            finally:
                path.write_text(body)
            detected = result.returncode == 1 and "FAIL:" in result.stderr
            killed += detected
            print(f"{index}: {'KILLED' if detected else 'SURVIVED OR ERROR'} {module} {target}", flush=True)
            if not detected:
                print(result.stderr)
    print(f"{killed}/{len(CASES)} mutations killed on {len(controls)} baseline controls")
    return int(killed != len(CASES))


if __name__ == "__main__":
    sys.exit(main())
