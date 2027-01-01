"""Measure the compact API against an unmodified external verifier freeze."""
from argparse import ArgumentParser
from contextlib import closing
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import sys

EV2 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EV2))
from catalog_text import canonical
from index import Catalog
from library import Library, build


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("freeze", type=Path)
    args = parser.parse_args()
    spec = spec_from_file_location("frozen_discover", args.freeze / "discover.py")
    frozen = module_from_spec(spec)
    spec.loader.exec_module(frozen)
    fixtures = json.loads((args.freeze / "families.json").read_bytes())
    out = {}
    paths = sorted(EV2.glob("pilot/*/packs/*.json"))
    with TemporaryDirectory() as temp:
        db = Path(temp) / "catalog.sqlite"
        build(db, Catalog(path.read_bytes() for path in paths))
        with closing(Library(db)) as lib:
            for name, row in fixtures.items():
                start = perf_counter_ns()
                result = lib.discover(row["query"])
                wall_ms = (perf_counter_ns() - start) / 1e6
                original = [card for card in result["cards"] if int(card["pin"].split("-")[-1].split("@")[0]) < 400000]
                relevant = {card["pin"]: frozen.assess(card, name) for card in original
                            if frozen.assess(card, name) in row["eligible"]}
                fresh = [card["pin"] for card in result["cards"] if card not in original]
                out[name] = {"cards": len(result["cards"]), "bytes": len(canonical(result).encode()),
                             "ms": round(wall_ms, 3), "relevant_original": relevant,
                             "irrelevant_original": sorted(card["pin"] for card in original if card["pin"] not in relevant),
                             "new_pins_review_pending": fresh}
    print(json.dumps(out, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
