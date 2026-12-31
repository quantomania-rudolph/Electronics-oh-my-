"""Run focused EV1 contract suites in isolated Python subprocesses.

Run from any directory. Default requires an explicit stage or --full; do not
accidentally run every suite during a module edit. A stage imports its upstream
contracts and independent fixtures, but discovers only that stage's tests.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
STAGES = ("B1", "B2", "B3", "B4", "B5", "B6")


def stage_dir(name):
    upper = ROOT / name
    return upper if upper.is_dir() else ROOT / name.lower()


def run_suite(directory, import_dirs, pattern):
    if not directory.is_dir():
        print(f"Missing required suite: {directory}", file=sys.stderr, flush=True)
        return 2
    env = dict(os.environ)
    # No inherited PYTHONPATH: do not pick up another stage's similarly named modules.
    env["PYTHONPATH"] = os.pathsep.join(str(path) for path in import_dirs)
    discovery = """
import sys
import unittest
# Prefer this suite over upstream test files with the same module name.
sys.path.insert(0, sys.argv[1])
suite = unittest.defaultTestLoader.discover(sys.argv[1], pattern=sys.argv[2])
if not suite.countTestCases():
    print("No tests discovered", file=sys.stderr)
    sys.exit(2)
sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
"""
    command = [sys.executable, "-c", discovery, str(directory), pattern]
    print(f"== {directory.relative_to(ROOT)} ({pattern}) ==", flush=True)
    return subprocess.run(command, cwd=ROOT, env=env, check=False).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("stage", choices=STAGES, nargs="?")
    group.add_argument("--full", action="store_true")
    parser.add_argument("--pattern", default="test*.py")
    args = parser.parse_args()
    if args.full and args.pattern != "test*.py":
        parser.error("--full cannot be combined with a selective pattern")
    stages = STAGES if args.full else [args.stage]
    failures = []
    for name in stages:
        upstream = [stage_dir(s) for s in STAGES[:STAGES.index(name)+1]]
        paths = upstream + [path / "tests" for path in upstream]
        status = run_suite(stage_dir(name) / "tests", paths, args.pattern)
        if status:
            failures.append((name, status))
    if args.full:
        history = ROOT / "phase-b-reuse"
        if not history.is_dir():
            history = ROOT
        for name in ("reuse_probe", "phase_b_launch"):
            status = run_suite(history / name, [history / name], "test*.py")
            if status:
                failures.append((name, status))
    print("Failed suites: " + repr(failures) if failures else "All requested suites passed.",
          flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
