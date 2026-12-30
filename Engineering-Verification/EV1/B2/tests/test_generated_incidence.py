"""Independent generated incidence oracle; synthetic topology, not circuit physics."""
from copy import deepcopy
import random
import unittest

from registry import RegistrySnapshot, REGISTRY_SECTIONS
from component_graph import ComponentGraph


def registry():
    r = {"schema_version": 1, **{s: {} for s in REGISTRY_SECTIONS}}
    names = ["A", "B", "C"]
    r["scenarios"]["run"] = dict(label="generated", mode="run", condition_ids=[], component_ids=names)
    for name in names:
        r["components"][name] = dict(label=name, part="fixture", variant="v1",
            definition=None, locks={}, states={"run":dict(fact_ids=[],quantity_ids=[],
                bindings={},obligations={"relationships":{},"invariants":{}})})
    return RegistrySnapshot.from_data(r)


def generated(rng, snapshot):
    # Construct independent list-of-sets partition oracle before generating input.
    groups = []
    start = 0
    for i in range(rng.randint(1,12)):
        length = rng.randint(3,7)
        groups.append([f"p{j}" for j in range(start,start+length)])
        start += length
    graph = dict(schema_version=1,registry_digest=snapshot.digest,project_id="project",
                 subsystems={},part_classes={},
                 port_inventory={c:dict(status="declared",rationale="synthetic terminal declaration") for c in ("A","B","C")},
                 ports={},nets={})
    for i, members in enumerate(groups):
        for p in members:
            number = int(p[1:])
            graph["ports"][p] = dict(component=("A","B","C")[number%3],domain="signal",
                                    role="passive",scenarios=["run"],required=True)
        members_shuffled = members.copy()
        rng.shuffle(members_shuffled)
        graph["nets"][f"n{i}"] = dict(domain="signal",orientation="undirected",
                endpoints=members_shuffled,scenarios=["run"],
                source={"kind":"assumption","id":"topology","rationale":"synthetic partition"})
    oracle = {f"n{i}":set(members) for i,members in enumerate(groups)}
    return graph,oracle


class GeneratedIncidence(unittest.TestCase):
    def test_seeded_partition_gold_poison_and_order(self):
        rng = random.Random(20261228)
        snapshot = registry()
        for i in range(200):
            graph,oracle = generated(rng,snapshot)
            with self.subTest(case=i,label="gold"):
                result=ComponentGraph.from_data(snapshot,graph)
                for net, members in oracle.items():
                    self.assertEqual(set(result.incident_ports(net,"run")),members)
                    for port in members:
                        self.assertEqual(result.port_net(port,"run"),net)
                altered=deepcopy(graph)
                altered["ports"] = dict(reversed(list(altered["ports"].items())))
                for net in altered["nets"].values():
                    net["endpoints"].reverse()
                self.assertEqual(ComponentGraph.from_data(snapshot,altered).digest,result.digest)
            with self.subTest(case=i,label="poison"):
                mutated=deepcopy(graph)
                # One duplicate incidence in a net, nothing else invalid.
                net=mutated["nets"][rng.choice(list(mutated["nets"]))]
                net["endpoints"].append(net["endpoints"][0])
                with self.assertRaises(ValueError):
                    ComponentGraph.from_data(snapshot,mutated)
