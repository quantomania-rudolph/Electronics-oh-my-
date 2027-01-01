"""Measure equal before/after discovery workloads against unchanged verifier labels."""
import argparse
from contextlib import closing
import csv
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

EV2 = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(EV2), str(EV2 / "tests")]
from index import Catalog
from library import Library, build
from named_discovery import measure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-taxonomy", type=Path, required=True)
    parser.add_argument("--freeze", type=Path, required=True)
    args = parser.parse_args()
    with (args.freeze / "RELEVANCE-FREEZE.tsv").open() as stream:
        labels = {row["pin"]: row for row in csv.DictReader(stream, delimiter="\t")}
    profiles = json.loads((args.freeze / "families.json").read_bytes())
    spec = spec_from_file_location("frozen_discover", args.freeze / "discover.py")
    frozen = module_from_spec(spec)
    spec.loader.exec_module(frozen)
    paths = sorted(EV2.glob("pilot/*/packs/*.json"))
    output = {}
    with TemporaryDirectory() as scratch:
        for mode in ("before", "after"):
            path = Path(scratch) / f"{mode}.sqlite"
            files = [file for file in paths if mode == "after" or file.parents[1].name != "expansion"]
            catalog = Catalog(file.read_bytes() for file in files)
            options = {"taxonomy_path": args.baseline_taxonomy} if mode == "before" else {}
            build(path, catalog, **options)
            with closing(Library(path)) as library:
                outcome = measure(frozen, profiles, labels, library)
                outcome["categories"] = library.db.execute("SELECT count(*) FROM categories").fetchone()[0]
                outcome["direct_invariant_categories"] = library.db.execute(
                    "SELECT count(DISTINCT m.category) FROM membership m "
                    "JOIN cards c ON c.pin=m.pin WHERE m.direct=1 AND c.view='invariant'").fetchone()[0]
                outcome["strata"] = dict(library.db.execute("SELECT view,count(*) FROM cards GROUP BY view"))
            outcome["index_bytes"] = path.stat().st_size
            output[mode] = outcome
    print(json.dumps(output, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
