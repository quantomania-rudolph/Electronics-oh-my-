"""EV2 discovery, translation and design verification CLI."""
import argparse
import json
from pathlib import Path
import re
import sqlite3
import sys

EV1 = Path(__file__).resolve().parents[1] / "EV1"
if __name__ == "__main__":
    sys.path[:0] = [str(EV1 / stage) for stage in ("B1", "B2", "B3", "B4", "B5", "B6")]

from catalog import _canonical, _read
from cli import read, supplied
from index import Catalog, rebuild, search
from interchange import MAX_ARTIFACT, MAX_INPUT
from runtime import run
from translation import translate


def _catalog_options(command):
    command.add_argument("--pack", required=True, action="append", metavar="JSON")
    command.add_argument("--allow-synthetic", action="store_true")


def _review_options(command):
    command.add_argument("--catalog-source", action="append", default=[], metavar="SHA256=PATH")
    command.add_argument("--trust", metavar="JSON", help="Independent operator-controlled array of approved digests")


def _trust(path):
    if path is None:
        return ()
    result = read(path)
    if not isinstance(result, list) or any(
        type(value) is not str or not re.fullmatch(r"[0-9a-f]{64}", value) for value in result
    ):
        raise ValueError("trust input must be an array of lowercase SHA-256 digests")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("index")
    build.add_argument("database")
    _catalog_options(build)
    find = sub.add_parser("search")
    find.add_argument("database")
    for name in ("pin", "kind", "scope", "alias", "language", "text"):
        find.add_argument("--" + name)
    find.add_argument("--facet", nargs=2, metavar=("NAME", "VALUE"))
    find.add_argument("--limit", type=int, default=20)
    translate_command = sub.add_parser("translate")
    translate_command.add_argument("observation")
    _catalog_options(translate_command)
    _review_options(translate_command)
    execute = sub.add_parser("run")
    execute.add_argument("design")
    execute.add_argument("--overlay")
    execute.add_argument("--lock", metavar="SHA256")
    execute.add_argument("--workflow", help="EV1 operational workflow JSON or YAML")
    execute.add_argument("--result", action="append", default=[], metavar="ID=SHA256:PATH")
    execute.add_argument("--source", action="append", default=[], metavar="ID=PATH")
    _catalog_options(execute)
    _review_options(execute)
    args = parser.parse_args(argv)
    try:
        if args.command == "search":
            options = vars(args).copy()
            del options["command"]
            result = search(options.pop("database"), **options)
        else:
            catalog = Catalog(map(_read, args.pack), allow_synthetic=args.allow_synthetic)
            if args.command == "index":
                rebuild(args.database, catalog)
                result = catalog.summary
            else:
                evidence = supplied(args.catalog_source, MAX_ARTIFACT)
                trust = _trust(args.trust)
                if args.command == "translate":
                    result = translate(catalog, read(args.observation), artifacts=evidence, trusted_observations=trust)
                else:
                    result = run(catalog, read(args.design), artifacts=supplied(args.source, MAX_ARTIFACT),
                                 catalog_artifacts=evidence, overlay=read(args.overlay) if args.overlay else None,
                                 trusted_receipts=trust, expected_lock=args.lock,
                                 workflow=read(args.workflow) if args.workflow else None,
                                 submissions=supplied(args.result, MAX_INPUT, result=True))
        print(_canonical(result))
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        print(json.dumps({"status": "error", "diagnostic": str(error)}), file=sys.stderr)
        return 2
    return int(isinstance(result, dict) and (result.get("status") == "blocked"
                                            or result.get("state") in {"ambiguous", "unknown"}))


if __name__ == "__main__":
    raise SystemExit(main())
