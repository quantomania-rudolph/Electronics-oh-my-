"""Compare the same seven frozen text intents with and without named families."""
import argparse
from collections import Counter
from contextlib import closing
import csv
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

EV2 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EV2))
from index import Catalog
from library import Library, build


def measure(frozen, profiles, labels, library):
    totals = {"text": Counter(), "named": Counter()}
    designs = {}
    for design, profile in profiles.items():
        eligible, critical = set(profile["eligible"]), set(profile["critical"])
        # Resolve the independently authored named workload outside either timed call.
        families = sorted({node["id"] for family in eligible
                           for node in library.browse(frozen.TERMS[family])["categories"]} | {"thermal"})
        by_query = {}
        for mode in totals:
            options = {"named": True, "families": families} if mode == "named" else {}
            start = perf_counter_ns()
            result = library.discover(profile["query"], **options)
            elapsed_ms = (perf_counter_ns() - start) / 1e6
            bytes_used = len(json.dumps(result, ensure_ascii=False).encode())
            recovered, unknown = set(), []
            for card in result["cards"]:
                pin = card["pin"]
                if pin in labels:
                    row = labels[pin]
                    found = set(row["families"].split(",")) if design in row["designs"].split(",") else set()
                elif int(pin.split("-")[-1].split("@")[0]) >= 400013:
                    unknown.append(pin)
                    continue
                else:
                    found = {frozen.assess(card, design)}
                recovered.update(found & eligible)
            by_query[mode] = {"cards": len(result["cards"]), "eligible_recovered": sorted(recovered),
                              "critical_omitted": sorted(critical - recovered), "new_unscored": unknown,
                              "response_bytes": bytes_used, "api_ms": round(elapsed_ms, 3)}
            totals[mode].update(calls=1, cards=len(result["cards"]), bytes=bytes_used, api_ms=elapsed_ms,
                                eligible=len(recovered), critical=len(critical & recovered), unscored=len(unknown))
        designs[design] = by_query
    return {"totals": totals, "designs": designs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("freeze", type=Path)
    path = parser.parse_args().freeze
    spec = spec_from_file_location("frozen_discover", path / "discover.py")
    frozen = module_from_spec(spec)
    spec.loader.exec_module(frozen)
    profiles = json.loads((path / "families.json").read_bytes())
    with (path / "RELEVANCE-FREEZE.tsv").open() as stream:
        labels = {row["pin"]: row for row in csv.DictReader(stream, delimiter="\t")}
    with TemporaryDirectory() as temp:
        db = Path(temp) / "library.sqlite"
        build(db, Catalog(item.read_bytes() for item in sorted(EV2.glob("pilot/*/packs/*.json"))))
        with closing(Library(db)) as library:
            print(json.dumps(measure(frozen, profiles, labels, library), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
