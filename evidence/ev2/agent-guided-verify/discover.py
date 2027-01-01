"""Measure discovery against frozen design intents using the public read API."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
EV2 = HERE.parents[2] / "Engineering-Verification/EV2"
sys.path.insert(0, str(EV2))
from index import Catalog
from library import Library, build

TERMS = {
    "chemistry": "Li-ion", "pack_voltage": "cell voltage", "charge": "charger",
    "discharge": "discharge current", "bms": "BMS", "thermal": "temperature",
    "wiring": "harness", "storage": "storage charge", "motor": "actuator",
    "protection": "overcurrent", "rail_voltage": "power rail",
    "rail_current": "rail load", "conversion": "converter", "communications": "CAN",
    "digital": "logic level", "redundancy": "power OR", "reverse": "backfeed",
    "analog": "analog link",
}

def assess(card, name):
    """Classify relevance for the reviewed design purpose, including topology."""
    suffix = int(card["pin"].split("-")[-1].split("@")[0])
    if 200003 <= suffix <= 200006:
        return "reverse" if name == "redundant_supply" else None
    # The redundant module does not establish either specific EDG topology.
    # PPTC predicates also do not constitute coverage for a TPS26600 eFuse.
    if 200007 <= suffix <= 200008 or 200011 <= suffix <= 200013:
        return None
    if 300001 <= suffix <= 300004:
        return "analog" if name == "battery_logger" else None
    if 300005 <= suffix <= 300007:
        return "digital" if name in {"can_node", "redundant_supply", "protected_can"} else None
    return {200001:"rail_voltage", 200002:"rail_current", 200009:"pack_voltage",
            200010:"discharge", 200014:"conversion", 200015:"thermal"}.get(suffix)

def audit(library):
    sizes, times = [], []
    def invoke(method, *args, **kwargs):
        start = perf_counter_ns()
        result = method(*args, **kwargs)
        times.append((perf_counter_ns() - start) / 1e6)
        sizes.append(len(json.dumps(result, ensure_ascii=False).encode()))
        return result
    designs = {}
    for name, oracle in json.loads((HERE / "families.json").read_text()).items():
        start, before = perf_counter_ns(), len(sizes)
        eligible, critical = set(oracle["eligible"]), set(oracle["critical"])
        initial = invoke(library.find, text=oracle["query"], view="invariant")
        categories = {}
        nodes = {}
        for family in sorted(eligible):
            nodes[family] = invoke(library.browse, TERMS[family])["categories"]
            categories[family] = [node["id"] for node in nodes[family]]
        ids = sorted({node for category in categories.values() for node in category} | {"thermal"})
        queries = [dict(view="invariant", category=category, limit=50) for category in ids]
        batch = invoke(library.batch, queries)
        cards = {card["pin"]: card for page in [initial, *batch["results"]] for card in page["items"]}
        relevant, irrelevant = {}, []
        for pin, card in sorted(cards.items()):
            detail = invoke(library.find, pin=pin, limit=1)["items"]
            assert detail == [card]
            family = assess(card, name)
            if card["source"] and card["maturity"] == "candidate" and family in eligible:
                relevant[pin] = family
            else:
                irrelevant.append(pin)
        recovered = set(relevant.values())
        designs[name] = {
            "first_text_cards": len(initial["items"]), "category_hits": categories,
            "category_missing": sorted(family for family in eligible if not categories[family]),
            "category_critical_missing": sorted(family for family in critical if not categories[family]),
            "reported_missing_coverage": {family:[n["id"] for n in group if n["executable_coverage"] == "missing"]
                                          for family, group in nodes.items() if group},
            "candidate_hits": relevant, "irrelevant_pins": irrelevant,
            "candidate_missing": sorted(eligible - recovered),
            "candidate_critical_missing": sorted(critical - recovered),
            "query_calls": len(sizes)-before, "response_bytes": sum(sizes[before:]),
            "elapsed_ms": round((perf_counter_ns()-start)/1e6,3),
        }
    control = invoke(library.find, view="invariant", category="power", exact=True)
    parent = invoke(library.find, view="invariant", category="power")
    assert len(control["items"]) < len(parent["items"])
    return {"designs": designs, "queries": len(times), "response_bytes": sum(sizes),
            "median_ms": round(median(times),3), "p95_ms": round(sorted(times)[int(.95*len(times))],3),
            "power_exact": len(control["items"]), "power_descendants": len(parent["items"])}

if __name__ == "__main__":
    with TemporaryDirectory() as scratch:
        index = Path(scratch) / "audit.sqlite"
        build(index, Catalog(path.read_bytes() for path in sorted((EV2/"pilot").glob("*/packs/*.json"))))
        with closing(Library(index)) as library:
            print(json.dumps(audit(library), sort_keys=True, indent=2))
