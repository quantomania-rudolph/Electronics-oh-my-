"""Scoped Track A provenance, catalog and existing B4 entry-point checks."""
from copy import deepcopy
from contextlib import closing
from fractions import Fraction
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main

from compile_pack import ROOT, generate, merge_taxonomy, read, render, verify_projections

EV2 = ROOT.parents[1]
EV1 = EV2.parent / "EV1"
sys.path.insert(0, str(EV2))
for stage in ("B1", "B2", "B3", "B4"):
    sys.path[:0] = [str(EV1 / stage), str(EV1 / stage / "tests")]

from b3_fixtures import base, derived, leaf, mk, relation, role, template
from b4_fixtures import graph
from fixtures import add_request, q
from index import Catalog
from library import Library, build
from propagation import propagate, standard_adapter


def fixture(row, case, *, missing=False, wrong_dimension=False):
    definition = row["definition"].split("@")[0]
    bindings, outputs = row["bindings"], row["outputs"]
    specs = dict(bindings, **outputs)
    units = {"force": "N", "dimensionless": "1", "length": "m"}
    declaration = {}
    for key, spec in specs.items():
        unit = units[spec["dimension"]]
        if key in bindings and key == next(iter(bindings)) and wrong_dimension:
            unit = "V"
        declaration[key] = (unit, spec["context"]["kind"])
    registry = base(components=("motor",))
    template(registry, definition, {key: role(unit, "input" if key in bindings else "output", kind=kind)
                                     for key, (unit, kind) in declaration.items()})
    for index, key in enumerate(bindings):
        unit, kind = declaration[key]
        if missing and index == 0:
            add_request(registry)
            registry["quantities"]["q.unknown"].update(unit=unit, kind=kind)
        else:
            registry["quantities"]["q." + key] = q(unit, *case[index], kind=kind, key=key)
    snapshot, ports, data = mk(registry)
    for index, key in enumerate(bindings):
        leaf(data, key, "q.unknown" if missing and index == 0 else "q." + key, *declaration[key])
    for key in outputs:
        derived(data, key, *declaration[key])
    relation(data, "r", definition, {key: key for key in specs})
    data["required_outputs"]["normal"] = list(outputs)
    return graph((snapshot, ports, data)), definition


class TrackA(TestCase):
    def test_exact_rebuild_and_numeric_poison(self):
        cache = Path(os.environ["EV2_MECH_A_CACHE"])
        thomson = Path(os.environ["EV2_EXPANSION_PDF_DIR"])
        facts = read("part-facts.json")
        verify_projections(cache, thomson, facts)
        for key, field, poison in (
            ("thomson", "dynamic_axial_force_N", "17000"),
            ("nsk", "dynamic_radial_rating_N", "6600"),
            ("nsk", "width_m", "0.14"),
        ):
            changed = deepcopy(facts)
            changed[key][field] = poison
            with self.assertRaisesRegex(ValueError, "numeric projection mismatch"):
                verify_projections(cache, thomson, changed)
        packs, tax = generate(cache)
        self.assertEqual(packs, {p.name: p.read_bytes() for p in (ROOT / "packs").glob("*.json")})
        self.assertEqual(tax, (ROOT / "taxonomy-extension.json").read_bytes())
        with TemporaryDirectory() as temp:
            staged = Path(temp)
            for source in read("sources.json").values():
                (staged / source["file"]).symlink_to(cache / source["file"])
            target = staged / next(iter(read("sources.json").values()))["file"]
            target.unlink()
            target.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "source pin mismatch"):
                generate(staged)

    def test_runtime_from_catalog_roles(self):
        all_files = sorted(EV2.glob("pilot/*/packs/*.json"))
        catalog = Catalog([path.read_bytes() for path in all_files])
        self.assertEqual(len(catalog.records["rules"]), 118)
        for index, spec in enumerate(read("relations.json"), 1):
            if "operator" not in spec:
                continue
            candidate = catalog.records["dependencies"][f"EOM-D-{520000 + index}@1"]
            self.assertEqual(candidate["review"]["state"], "candidate")
            row = dict(candidate)
            for group in ("bindings", "outputs"):
                row[group] = {key: catalog.records["concepts"][bind["concept"]]
                              for key, bind in candidate[group].items()}
            for label, case in spec["oracle"].items():
                with self.subTest(pin=candidate["pin"], label=label):
                    g, name = fixture(row, case)
                    adapter = standard_adapter(g.registry, name, candidate["operator"])
                    result = propagate(g, "normal", {name: adapter})
                    if case[2] is None:
                        self.assertEqual(result["relations"]["r"], "domain_error")
                        self.assertNotIn("out", result["values"])
                    else:
                        out = result["values"]["out"]
                        self.assertEqual((out.lo, out.hi), tuple(map(Fraction, case[2])))
            g, name = fixture(row, spec["oracle"]["good"], missing=True)
            result = propagate(g, "normal", {name: standard_adapter(g.registry, name, candidate["operator"])})
            self.assertEqual(result["relations"]["r"], "blocked_upstream")
            self.assertNotIn("out", result["values"])
            g, name = fixture(row, spec["oracle"]["good"], wrong_dimension=True)
            with self.assertRaisesRegex(ValueError, "type mismatch"):
                standard_adapter(g.registry, name, candidate["operator"])

    def test_classification_and_retrieval(self):
        files = sorted(EV2.glob("pilot/*/packs/*.json"))
        blobs = [path.read_bytes() for path in files]
        taxonomy = merge_taxonomy(json.loads((EV2 / "taxonomy.json").read_bytes()),
                                  read("taxonomy-extension.json"))
        with TemporaryDirectory() as temp:
            target = Path(temp)
            config = target / "taxonomy.json"
            config.write_bytes(render(taxonomy))
            snaps = [target / name for name in ("one.sqlite", "two.sqlite")]
            first = build(snaps[0], Catalog(blobs), config)
            self.assertEqual(first, build(snaps[1], Catalog(list(reversed(blobs))), config))
            with closing(Library(snaps[0])) as library:
                for family in ("statics", "joints", "mounts", "dynamics"):
                    hits = library.find(category="mechanical.a." + family, view="reference")
                    self.assertTrue(hits["items"])
                self.assertEqual(len(library.find(category="mechanical.a.joints", view="dependency")["items"]), 1)
                self.assertEqual(len(library.find(text="bearing seating")["items"]), 1)


if __name__ == "__main__":
    main()
