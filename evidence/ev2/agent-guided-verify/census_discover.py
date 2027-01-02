"""Apply unchanged independent relevance rubrics to two one-call workloads."""
from contextlib import closing
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from discover import HERE, EV2, TERMS, Library, Catalog, build, assess

def main():
    profiles = json.loads((HERE/"families.json").read_text())
    with (HERE/"RELEVANCE-FREEZE.tsv").open() as file:
        added = {r["pin"]:r for r in csv.DictReader(file,delimiter="\t")}
    output = {}
    with TemporaryDirectory() as temp:
        index = Path(temp)/"catalog.sqlite"
        build(index,Catalog(p.read_bytes() for p in sorted((EV2/"pilot").glob("*/packs/*.json"))))
        with closing(Library(index)) as lib:
            for name, profile in profiles.items():
                eligible, critical = set(profile["eligible"]), set(profile["critical"])
                named = sorted({node["id"] for family in eligible
                                for node in lib.browse(TERMS[family])["categories"]}|{"thermal"})
                cases = {}
                for mode, options in (("text",{}),("named",dict(named=True,families=named))):
                    start = perf_counter_ns()
                    response = lib.discover(profile["query"],**options)
                    elapsed = (perf_counter_ns()-start)/1e6
                    scored = {}
                    for card in response["cards"]:
                        pin = card["pin"]
                        if pin in added:
                            label=added[pin]
                            found=set(label["families"].split(",")) if name in label["designs"].split(",") else set()
                        elif 400013 <= int(pin.split("-")[-1].split("@")[0]) <= 400016:
                            found=set()
                        else:
                            found={assess(card,name)}
                        scored[pin]=sorted(found&eligible)
                    recovered={f for v in scored.values() for f in v}
                    cases[mode]=dict(cards=scored,missing=sorted(eligible-recovered),
                                     critical_missing=sorted(critical-recovered),calls=1,
                                     bytes=len(json.dumps(response,ensure_ascii=False).encode()),
                                     api_ms=round(elapsed,3))
                output[name]=cases
    print(json.dumps(output,sort_keys=True,indent=2))

if __name__=="__main__":
    main()
