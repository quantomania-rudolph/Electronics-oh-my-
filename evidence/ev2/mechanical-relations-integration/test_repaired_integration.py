"""Exercise original Track A/B templates under the repaired guided gates."""
from contextlib import closing
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from integrate import A, B, EV2, compile_inventory, load
from library import Library, build
from projection import required

sys.path.insert(0, str(EV2 / "pilot/expansion"))
from test_foundation_integrity import (
    base, bundle, derived, leaf, mk, native, options, overlay_for, q, relation,
    request_for, reviewed, role, run, template,
)

INPUTS = {
    "difference": ({"a": "100", "b": "30"}, {"out": "70"}),
    "fulcrum": ({"force": "100", "ratio": "2"}, {"out": "200"}),
    "power_vi": ({"v": "24", "i": "-2"}, {"p": "-48"}),
    "reverse_pv": ({"p": "48", "v": "24"}, {"i": "2"}),
    "converter": ({"pin": "60", "eta": "0.8"}, {"pout": "48", "loss": "12"}),
    "thermal_add": ({"ambient": "295", "rise": "5"}, {"hot": "300"}),
}


def design_for(catalog, record):
    registry = base()
    identifier = record["definition"].split("@")[0]
    values, _ = INPUTS[record["operator"]]
    dims = {}
    adapters = {}
    for name, binding in (record["bindings"] | record["outputs"]).items():
        concept = catalog.records["concepts"][binding["concept"]]
        dims[name] = concept["unit"], concept["context"]["kind"]
        if name in values:
            unit, kind = dims[name]
            registry["quantities"]["q." + name] = q(unit, values[name], values[name], kind, key=name)
            copying = "copy." + name
            template(registry, copying, {"i": role(unit, "input", kind=kind),
                                         "o": role(unit, "output", kind=kind)})
            adapters[copying] = ("identity", None)
    template(registry, identifier, {
        name: role(unit, "input" if name in values else "output", kind=kind)
        for name, (unit, kind) in dims.items()
    })
    snapshot, physical, dependencies = mk(registry)
    bindings = {}
    for name, (unit, kind) in dims.items():
        if name in values:
            leaf(dependencies, "leaf." + name, "q." + name, unit, kind)
            derived(dependencies, name, unit, kind)
            relation(dependencies, "copy." + name, "copy." + name, {"i": "leaf." + name, "o": name})
            bindings[name] = name
    for subject in ("selected", "neighbor"):
        own = {}
        for name in record["outputs"]:
            output = subject + "." + name
            derived(dependencies, output, *dims[name])
            own[name] = output
        relation(dependencies, subject, identifier, bindings | own)
    dependencies["required_outputs"]["normal"] = ["selected." + name for name in record["outputs"]]
    adapters[identifier] = (record["operator"], None)
    return bundle(snapshot, physical, dependencies, adapters)


class RepairedIntegration(unittest.TestCase):
    def test_six_adapters_and_independent_census_identity(self):
        original_sources = load(A / "sources.json")
        sources = {
            row["sha256"]: (Path(os.environ["EV2_MECH_A_CACHE"]) / row["file"]).read_bytes()
            for row in original_sources.values() if row["file"].endswith(".html")
        }
        tracks = load(B / "sources.json")["sources"]
        ev1 = tracks["ev1"]
        sources[ev1["sha256"]] = (EV2.parents[1] / ev1["path"]).read_bytes()
        for track in (A, B):
            for entry in load(track / "packs/dependency.json")["dependencies"]:
                pin = entry["pin"]
                with self.subTest(pin=pin):
                    catalog = reviewed({pin})
                    record = catalog.records["dependencies"][pin]
                    design = design_for(catalog, record)
                    expected_native = INPUTS[record["operator"]][1]
                    scoped = {"scope": "relation", "subject": "selected"}
                    bindings = design["dependency_graph"]["relations"]["selected"]["bindings"]
                    full = scoped | {"family": "mechanical.fixture", "scenario": "normal", "critical": True}
                    expected = {"version": "ev2.census@2", "rows": [
                        full | {"any_of": [[{"pin": pin, "bindings": bindings}]]}
                    ]}
                    for subject, expected_status in (("selected", "discharged"), ("neighbor", "open")):
                        current = scoped | {"subject": subject}
                        current_bindings = design["dependency_graph"]["relations"][subject]["bindings"]
                        raw = native(design)
                        self.assertEqual({k: raw["trace"]["values"]["selected." + k][0] for k in expected_native},
                                         expected_native)
                        values = {pin: current_bindings}
                        overlay = overlay_for(catalog, raw["trace"], current, values)
                        coverage = [full | current | {"state": "selected", "reason": "Scoped software fixture", "pins": [pin]}]
                        app = request_for(current, values, coverage)
                        kwargs = options(catalog, design, app, overlay, expected=expected)
                        output = run(catalog, design, application=app, catalog_artifacts=sources, **kwargs)
                        self.assertEqual(output["evaluations"][0]["outcome"], "PASS")
                        self.assertEqual(output["guided"]["semantic_coverage_status"], expected_status)
                        self.assertEqual(output["upstream"], raw)
                    if record["operator"] == "difference":
                        swapped = deepcopy(design)
                        spec = swapped["adapters"][record["definition"].split("@")[0]]
                        spec["roles"] = {"a": "b", "b": "a", "out": "out"}
                        raw = native(swapped)
                        self.assertEqual(raw["trace"]["values"]["selected.out"], ["-70", "-70"])
                        values = {pin: bindings}
                        overlay = overlay_for(catalog, raw["trace"], scoped, values)
                        app = request_for(scoped, values, [
                            full | {"state": "selected", "reason": "Swapped operand negative control", "pins": [pin]}
                        ])
                        kwargs = options(catalog, swapped, app, overlay, expected=expected)
                        output = run(catalog, swapped, application=app, catalog_artifacts=sources, **kwargs)
                        self.assertEqual(output["evaluations"][0]["reason"], "wrong_relation_operand_mapping")
                        self.assertEqual(output["guided"]["semantic_coverage_status"], "open")

    def test_projection_and_exact_variant_lane(self):
        catalog, _ = compile_inventory()
        self.assertTrue(required(catalog, catalog.records["rules"]["EOM-R-620001@1"]))
        self.assertTrue(required(catalog, catalog.records["rules"]["EOM-R-500066@1"]))
        self.assertFalse(required(catalog, catalog.records["rules"]["EOM-R-200001@1"]))
        with TemporaryDirectory() as temp:
            path = Path(temp) / "library.db"
            build(path, catalog)
            with closing(Library(path)) as library:
                for query, generic, family, rule in (
                    ("Pololu 4039 motor supply", "motor supply", "motor", "EOM-R-500048@1"),
                    ("DDR-30G-5 configured output voltage", "configured output voltage",
                     "conversion.regulator", "EOM-R-500003@1"),
                    ("Littelfuse MINI 297 interrupting capability", "interrupting capability",
                     "protection.fuse", "EOM-R-620001@1"),
                ):
                    for named in (False, True):
                        with self.subTest(query=query, named=named):
                            result = library.discover(query, named=named, families=(family,), per_family=1)
                            self.assertIn(rule, {card["pin"] for card in result["exact_variant_cards"]})
                            self.assertLessEqual(len(result["exact_variant_cards"]), 4)
                            self.assertNotIn("exact_variant_cards", library.discover(generic))
                self.assertNotIn("exact_variant_cards", library.discover("Pololu 40390"))
                self.assertNotIn("exact_variant_cards", library.discover("MINI 2970"))


if __name__ == "__main__":
    unittest.main()
