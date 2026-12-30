"""EV1 B6 command line. Invoke with the Python interpreter from the repo."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path[:0] = [str(ROOT / stage) for stage in ("B1", "B2", "B3", "B4", "B5")]

from checks import canonical_json
from interchange import MAX_ARTIFACT, MAX_INPUT, bounded_read, identifier, loads
import verification


def read(path):
    format = "yaml" if Path(path).suffix.lower() in (".yaml", ".yml") else "json"
    return loads(bounded_read(path), format=format)


def supplied(entries, limit, *, result=False):
    items = {}
    total_bytes = 0
    for entry in entries:
        name, equals, path = entry.partition("=")
        identifier(name, "CLI artifact")
        if not equals or not path or name in items:
            raise ValueError(f"CLI_ARTIFACT_MAPPING: {name}")
        if result:
            pin, separator, path = path.partition(":")
            if not separator or not path:
                raise ValueError(f"CLI_RESULT_MAPPING: {name}")
        blob = bounded_read(path, limit)
        total_bytes += len(blob)
        if total_bytes > verification.MAX_TOTAL_ARTIFACT:
            raise ValueError("CLI_ARTIFACT_TOTAL_LIMIT")
        items[name] = (pin, blob) if result else blob
    return items


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "plan", "run", "diff", "report"):
        command = sub.add_parser(name)
        command.add_argument("design")
        command.add_argument("--source", action="append", default=[], metavar="ID=PATH")
        if name == "diff":
            command.add_argument("after")
            command.add_argument("--after-source", action="append", default=[], metavar="ID=PATH")
        if name in ("run", "report"):
            command.add_argument("--result", action="append", default=[], metavar="ID=SHA256:PATH")
            command.add_argument("--workflow")
            command.add_argument("--lock")
    args = parser.parse_args(argv)
    try:
        data = read(args.design)
        kwargs = {"artifacts": supplied(args.source, MAX_ARTIFACT)}
        if args.command in ("run", "report"):
            kwargs["submissions"] = supplied(args.result, MAX_INPUT, result=True)
            if args.workflow is not None:
                kwargs["workflow"] = read(args.workflow)
            if args.lock is not None:
                kwargs["expected_lock"] = read(args.lock)
        if args.command == "diff":
            output = verification.diff(data, read(args.after),
                                       after_artifacts=supplied(args.after_source, MAX_ARTIFACT), **kwargs)
        else:
            output = getattr(verification, args.command)(data, **kwargs)
        encoded = canonical_json(output)
        if len(encoded) > 16 * MAX_INPUT:
            raise ValueError("OUTPUT_LIMIT")
    except (OSError, ValueError, ImportError) as error:
        print(canonical_json({"schema_version": 1, "status": "error", "diagnostic": str(error)}), file=sys.stderr)
        return 2
    print(encoded)
    return 1 if output["status"] == "blocked" else 0


if __name__ == "__main__":
    sys.exit(main())
