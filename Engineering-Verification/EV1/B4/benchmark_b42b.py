"""Synthetic larger B4 workload. Measure precompiled graph propagation only."""
from statistics import median
from time import perf_counter
import tracemalloc

from b4_fixtures import EVM_ADAPTERS, derived, evm_module_pair, graph, identity, relation
from propagation import PropagationCache, propagate, standard_adapter


def workload(cones, depth, edited=False):
    snapshot, physical, data = identity(both=True)
    for cone in range(cones):
        head = "backup" if cone == 0 and edited else "load"
        for level in range(depth):
            value = f"v{cone}.step{level}"
            derived(data, value)
            relation(data, f"copy.{value}", "identity", {"i": head, "o": value})
            head = value
        data["required_outputs"]["normal"].append(head)
    return graph((snapshot, physical, data))


def module_workload(cones, edited=False):
    snapshot, physical, data = evm_module_pair()
    for cone in range(cones):
        voltage, power = f"rail{cone}.v", f"rail{cone}.p"
        derived(data, voltage)
        derived(data, power, "W")
        relation(data, f"allocate.{cone}", "identity", {"i": "bus", "o": voltage})
        current = "buck.input.i" if edited and cone == 0 else "driver.input.i"
        relation(data, f"power.{cone}", "input_power", {"v": voltage, "i": current, "p": power})
        data["required_outputs"]["normal"].append(power)
    return graph((snapshot, physical, data))


def measure(graphs, adapters, cache, uncertainty="interval"):
    times = []
    for index in range(11):
        target = graphs[index % 2]
        start = perf_counter()
        propagate(target, "normal", adapters, cache=cache, uncertainty=uncertainty)
        times.append((perf_counter() - start) * 1000)
    return f"{median(times):.2f} [{min(times):.2f}, {max(times):.2f}]"


def main():
    for cones, depth in ((32, 8), (64, 16)):
        original, changed = (workload(cones, depth, edited) for edited in (False, True))
        adapters = {"identity": standard_adapter(original.registry, "identity", "identity")}
        cache = PropagationCache()
        for graph_ in (original, changed):
            cold = propagate(graph_, "normal", adapters)
            assert cold["numerical_complete"]
            assert cold == propagate(graph_, "normal", adapters, cache=cache)
            assert cold["values"] == propagate(graph_, "normal", adapters, uncertainty="affine")["values"]
        targets = original, changed
        print(f"{cones * depth + 1} relations, {depth} affected by changed binding (ms, median [min, max])")
        print("  cold:", measure(targets, adapters, None))
        print("  warm:", measure(targets, adapters, cache), cache.stats())
        print("  affine cold:", measure(targets, adapters, None, "affine"))

    targets = tuple(module_workload(512, edited) for edited in (False, True))
    adapters = {definition: standard_adapter(targets[0].registry, definition, operation, roles)
                for definition, (operation, roles) in EVM_ADAPTERS.items()}
    cache = PropagationCache()
    for target in targets:
        report = propagate(target, "normal", adapters)
        assert report["numerical_complete"]
        assert report == propagate(target, "normal", adapters, cache=cache)
    print("1030 relations, 1 changed current binding (synthetic replication of EVM fixture)")
    print("  cold:", measure(targets, adapters, None))
    print("  warm:", measure(targets, adapters, cache), cache.stats())
    print("  affine cold:", measure(targets, adapters, None, "affine"))

    # Numerical memo storage only. Fill with distinct real keys through
    # standard endpoint tuples of one-input identity adapter shape.
    cache = PropagationCache(max_entries=4096)
    sample = cold_identity_keys(4096)
    tracemalloc.start()
    for key, outputs in sample:
        cache._put(key, outputs)
    print("Memo fill retained/peak traced bytes (includes generated retained keys):",
          *tracemalloc.get_traced_memory(), cache.stats())
    tracemalloc.stop()


def cold_identity_keys(count):
    from propagation import Interval, _numerical_cache_key

    target = workload(1, 1)
    adapter = standard_adapter(target.registry, "identity", "identity")
    records = target.data["values"]
    for index in range(count):
        interval = Interval(index, index + 1)
        yield _numerical_cache_key(adapter, {"i": "source"}, {"o": "load"},
                                   {"i": interval}, records), {"o": interval}


if __name__ == "__main__":
    main()
