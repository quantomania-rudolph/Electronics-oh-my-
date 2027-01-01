"""Synthetic SQLite discovery benchmark. No engineering packs are generated or imported."""
import argparse
from contextlib import closing
import json
import math
from pathlib import Path
import platform
import random
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

EV2 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EV2))
from library import Library, taxonomy, write_index


def synthetic(count):
    families = ("battery.charge", "battery.discharge", "signals.analog", "signals.digital",
                "motor.load", "power.rail", "communications.protocol", "thermal.dissipation")
    views = ("invariant", "dependency", "variant", "component")
    for serial in range(count):
        category = families[serial % len(families)]
        card = {"pin": f"BENCH-{serial:06}@1", "view": views[(serial // 8) % len(views)],
                "scope": "component", "maturity": "benchmark", "title": f"Trace{serial % 9997:04} timing sample",
                "description": "Synthetic index artifact with zero engineering content",
                "categories": [category], "condition_keys": [], "context": {}, "source": []}
        yield card, {"synthetic_serial": serial}, []


def stats(samples):
    values = sorted(samples)
    return {f"p{percent}": round(values[math.ceil(percent / 100 * len(values)) - 1] / 1e6, 3)
            for percent in (50, 95)}


def benchmark(path, count):
    taxonomy_data, closure = taxonomy()
    start = perf_counter_ns()
    write_index(path, synthetic(count), taxonomy_data, closure, dataset="synthetic-benchmark", pin=str(count))
    build_ms = round((perf_counter_ns() - start) / 1e6, 3)
    rng = random.Random(3711)
    operations = {
        "exact": [{"pin": f"BENCH-{rng.randrange(count):06}@1"} for _ in range(120)],
        "facet": [{"view": "invariant", "category": "battery", "limit": 20}] * 120,
        "text_selective": [{"text": f"trace{rng.randrange(min(count, 9997)):04}", "limit": 20} for _ in range(120)],
        "text_broad": [{"text": "battery", "limit": 20}] * 30,
    }
    warm = {}
    with closing(Library(path)) as library:
        for name, cases in operations.items():
            library.find(**cases[0])
            samples = []
            for query in cases:
                start = perf_counter_ns()
                library.find(**query)
                samples.append(perf_counter_ns() - start)
            warm[name] = stats(samples)
    cold = []
    for _ in range(7):
        start = perf_counter_ns()
        subprocess.run([sys.executable, "-B", str(EV2 / "library.py"), "find", str(path),
                        "--pin", f"BENCH-{count // 2:06}@1"], stdout=subprocess.DEVNULL, check=True)
        cold.append(perf_counter_ns() - start)
    return {"records": count, "database_bytes": path.stat().st_size, "build_ms": build_ms,
            "process_cold_ms": stats(cold), "warm_ms": warm}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sizes", type=int, nargs="*", default=[1000, 10000, 100000])
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        database = Path(directory) / "bench.sqlite"
        measurements = [benchmark(database, count) for count in args.sizes]
    print(json.dumps({"dataset":"synthetic", "system":platform.platform(), "python":platform.python_version(),
                      "sqlite":sqlite3.sqlite_version, "measurements":measurements}, indent=2))


if __name__ == "__main__":
    main()
