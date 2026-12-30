"""Midpoint defects: incomplete class default allocation and false model confidence."""
import unittest
from b2_fixtures import (mock_registry, header, inventory, port, net, source_backed,
                         q, requirement, RegistrySnapshot)
from component_graph import ComponentGraph, GraphError

class CheckpointRegressions(unittest.TestCase):
    def test_class_default_cannot_drop_matching_instance(self):
        d=mock_registry(("a","b"))
        d["components"]["a"]["part"]="shared"
        d["components"]["b"]["part"]="shared"
        d["quantities"]["q.req"]=q(key="req")
        d["requirements"]["r"]=requirement("q.req",{"level":"part_class","id":"shared"})
        s=RegistrySnapshot.from_data(d)
        g=header(s); inventory(g,s)
        g["ports"]={"a.p":port("a","passive","signal"),"b.p":port("b","passive","signal")}
        g["nets"]={"link":net("link",["a.p","b.p"],"signal")}
        self.assertEqual(ComponentGraph.from_data(s,g).coverage("normal")["qualification"],"not_evaluated")
        g["part_classes"]["shared"]=["a"]
        with self.assertRaises(GraphError) as raised:
            ComponentGraph.from_data(s,g)
        self.assertEqual(raised.exception.code,"PART_CLASS")

    def test_voltage_fact_is_not_source_coordination_model(self):
        s,g=source_backed()
        g["ports"]["motor.VM"]["role"]="bidirectional"
        g["ports"]["power.VIN"]["role"]="source"
        g["nets"]["drive_rail"]["source_model"]={"kind":"fact","id":"motor.vm"}
        coverage=ComponentGraph.from_data(s,g).coverage("normal")
        self.assertEqual(coverage["source_models"]["drive_rail"],"provisional")
        self.assertTrue(coverage["incomplete"])
        self.assertEqual(coverage["qualification"],"not_evaluated")

    def test_all_fact_links_never_prove_topology(self):
        s,g=source_backed()
        # Minimal collection of two incident components with reviewed rating
        # references; membership is independently declared, not supplier proof.
        for n, f in (("drive_rail","motor.vm"),("return","motor.vm"),
                     ("logic_rail","embedded.vdd"),("enable","motor.vm"),("clock","embedded.vdd")):
            g["nets"][n]["source"]={"kind":"fact","id":f}
        # The unfused rail lacks any real fact, so remove it and make its two
        # remaining terminals optional NC: this is not a complete circuit.
        del g["nets"]["unfused"]
        g["ports"]["battery.pos"]["required"]=False
        g["ports"]["fuse.a"]["required"]=False
        c=ComponentGraph.from_data(s,g).coverage("normal")
        self.assertFalse(c["incomplete"])
        self.assertEqual(c["qualification"],"not_evaluated")
