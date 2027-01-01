"""Independent frozen scoring for both original assisted and compact workloads."""
import csv
from contextlib import closing
import json
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from discover import HERE, EV2, TERMS, Library, Catalog, build, assess

def main():
    profiles = json.loads((HERE/"families.json").read_text())
    with (HERE/"RELEVANCE-FREEZE.tsv").open() as file:
        additions = {x["pin"]:x for x in csv.DictReader(file,delimiter="\t")}
    def score(cards, name, profile):
        scored = {}
        for pin, card in cards.items():
            if pin in additions:
                x = additions[pin]
                assigned = set(x["families"].split(",")) if name in x["designs"].split(",") else set()
            else:
                assigned = {assess(card,name)}
            scored[pin] = sorted(assigned & set(profile["eligible"]))
        found = {family for values in scored.values() for family in values}
        return dict(relevance=scored, missing=sorted(set(profile["eligible"])-found),
                    critical_missing=sorted(set(profile["critical"])-found))
    out = {}
    with TemporaryDirectory() as tmp:
        from pathlib import Path
        db = Path(tmp)/"library.sqlite"
        build(db,Catalog(p.read_bytes() for p in sorted((EV2/"pilot").glob("*/packs/*.json"))))
        with closing(Library(db)) as lib:
            for name, profile in profiles.items():
                def meter():
                    calls, size, elapsed = [], [], []
                    def query(method,*args,**kwargs):
                        start = perf_counter_ns()
                        ret = method(*args,**kwargs)
                        elapsed.append((perf_counter_ns()-start)/1e6)
                        size.append(len(json.dumps(ret,ensure_ascii=False).encode()))
                        calls.append(method.__name__)
                        return ret
                    def stats():
                        return dict(calls=len(calls),bytes=sum(size),ms=round(sum(elapsed),3))
                    return query, stats
                query, stats = meter()
                init = query(lib.find,text=profile["query"],view="invariant")
                nodes = {f:query(lib.browse,TERMS[f])["categories"] for f in sorted(profile["eligible"])}
                ids = sorted({n["id"] for group in nodes.values() for n in group}|{"thermal"})
                result = query(lib.batch,[dict(view="invariant",category=i,limit=50) for i in ids])
                cards = {c["pin"]:c for page in [init,*result["results"]] for c in page["items"]}
                for pin, card in sorted(cards.items()):
                    assert query(lib.find,pin=pin,limit=1)["items"] == [card]
                assisted = score(cards,name,profile)|stats()
                assisted["category_missing"] = sorted(f for f in nodes if not nodes[f])
                query, stats = meter()
                compact = query(lib.discover,profile["query"])
                out[name] = dict(assisted=assisted,
                                 compact=score({c["pin"]:c for c in compact["cards"]},name,profile)|stats(),
                                 original_text_cards=len(init["items"]))
    print(json.dumps(out,sort_keys=True,indent=2))

if __name__ == "__main__":
    main()
