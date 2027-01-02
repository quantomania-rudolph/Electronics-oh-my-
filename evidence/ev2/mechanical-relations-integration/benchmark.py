"""Compare bounded public discovery calls on the original and integrated catalogs."""
from contextlib import closing
from pathlib import Path
from statistics import median
import json
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from integrate import A, B, EV2, load
from index import Catalog
from library import Library, build

OLD_FAMILIES = {
    "actuator": ["battery", "motor", "protection", "power.rail"],
    "stepper_stage": ["battery", "motor", "conversion.regulator", "power.rail"],
    "motor_aux": ["battery", "motor", "conversion.regulator", "power.rail"],
    "can_node": ["battery", "communications", "conversion.regulator", "power.rail"],
    "redundant_supply": ["power.merge", "power.rail", "conversion.regulator"],
    "protected_can": ["battery", "protection", "communications", "conversion.regulator"],
    "battery_logger": ["battery", "battery.charge", "battery.storage", "power.rail"],
}
MECHANICAL = {
    "glideforce_axis": ("LACT12-12V-20 axial force stroke duty", ["mechanical.linear", "mechanical.actuation"]),
    "thomson_axis": ("HD24-B017 axial force static travel", ["mechanical.linear", "mechanical.geometry"]),
    "support_reaction": ("Vertical reaction from reviewed complement load", ["mechanical", "mechanical.strength"]),
    "actuator_gain": ("Axial actuator force from reviewed positive lever gain", ["mechanical", "mechanical.actuation"]),
    "signed_drive": ("Signed DC drive port electrical power", ["power.rail", "electromechanical"]),
    "interrupt_case": ("MINI 297 DC interrupting capability", ["protection.fuse", "power.rail"]),
}


def measure(library, workloads, named):
    rows = []
    for name, (intent, families) in workloads.items():
        start = perf_counter_ns()
        result = library.discover(intent, named=named, families=families if named else ())
        elapsed_ns = perf_counter_ns() - start
        payload = json.dumps(result, ensure_ascii=False).encode()
        rows.append({"fixture": name, "pins": [card["pin"] for card in result["cards"]],
                     "response_bytes": len(payload), "milliseconds": round(elapsed_ns / 1e6, 4)})
    return {"calls": len(rows), "bytes": sum(x["response_bytes"] for x in rows),
            "median_ms": median(x["milliseconds"] for x in rows), "rows": rows}


def main():
    base_taxonomy, frozen = map(Path, sys.argv[1:3])
    old_workload = {name: (row["query"], OLD_FAMILIES[name]) for name, row in load(frozen).items()}
    paths = sorted(EV2.glob("pilot/*/packs/*.json"))
    original = [path for path in paths if path.parents[1] not in (A, B)]
    summaries = {}
    with TemporaryDirectory() as directory:
        for label, packs, config in (("before", original, base_taxonomy),
                                     ("after", paths, EV2 / "taxonomy.json")):
            db = Path(directory) / (label + ".sqlite")
            build(db, Catalog(path.read_bytes() for path in packs), config)
            with closing(Library(db)) as library:
                summaries[label] = {
                    f"{workload}_{mode}": measure(library, cases, mode == "named")
                    for workload, cases in (("original", old_workload), ("mechanical", MECHANICAL))
                    for mode in ("text", "named")
                }
                if label == "after":
                    for category, view, text, expected in (
                        ("mechanical.a.statics", "dependency", "vertical reaction", "EOM-D-520003@1"),
                        ("mechanical.a.joints", "dependency", "axial actuator", "EOM-D-520012@1"),
                        ("power.rail", "dependency", "signed DC drive power", "EOM-D-620001@1"),
                        ("protection.fuse", "invariant", "interrupting", "EOM-R-620001@1"),
                    ):
                        hits = library.find(category=category, view=view, text=text)["items"]
                        assert expected in {card["pin"] for card in hits}, expected
    print(json.dumps(summaries, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
