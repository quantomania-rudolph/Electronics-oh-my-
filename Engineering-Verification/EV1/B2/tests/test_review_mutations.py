"""Independent checkpoint regressions isolating surviving single-rule mutations."""
import unittest

from b2_fixtures import (source_backed, switch_modes, base_registry_data, add_scenario,
                         rebind, two_terminals, assumption, RegistrySnapshot)
from fixtures import add_request
from component_graph import ComponentGraph, GraphError


class ReviewMutationRegressions(unittest.TestCase):
    def reject_code(self, s, g, expected):
        with self.assertRaises(GraphError) as caught:
            ComponentGraph.from_data(s, g)
        self.assertEqual(caught.exception.code, expected)

    def test_optional_port_cannot_exist_on_inactive_component(self):
        s, g = switch_modes()
        # No required open terminal or double incidence can mask this error.
        g["ports"]["left.p"].update(required=False, scenarios=["normal", "recovery"])
        self.reject_code(s, g, "PORT_SCENARIO")

    def test_net_cannot_connect_port_in_inactive_scenario(self):
        s, g = switch_modes()
        # left.p remains active only in normal, where it belongs to left_net.
        g["nets"]["right_net"]["endpoints"].append("left.p")
        self.reject_code(s, g, "NET_ENDPOINT_SCENARIO")

    def test_unadmitted_fact_diagnostic(self):
        d = base_registry_data()
        del d["facts"]["motor.vm"]["admission"]
        del d["components"]["motor"]["locks"]["drv8876"]["facts"]["motor.vm"]
        d["components"]["motor"]["states"]["normal"]["fact_ids"].remove("motor.vm")
        d["components"]["motor"]["states"]["normal"]["quantity_ids"].remove("q.motor.vm")
        s, g = source_backed(d)
        g["nets"]["drive_rail"]["source"] = {"kind": "fact", "id": "motor.vm"}
        self.reject_code(s, g, "FACT_ADMISSION")

    def test_unresolved_evidence_context(self):
        d = base_registry_data()
        add_request(d)
        d["scenarios"]["normal"]["condition_ids"] = ["q.unknown"]
        rebind(d)
        s, g = source_backed(d)
        g["nets"]["drive_rail"]["source"] = {"kind": "fact", "id": "motor.vm"}
        self.reject_code(s, g, "FACT_CONTEXT")

    def test_fact_scenario_scope_diagnostic(self):
        d = base_registry_data()
        add_scenario(d, "recovery", tuple(d["components"]))
        s, g = source_backed(d)
        for p in g["ports"].values():
            p["scenarios"].append("recovery")
        for n in g["nets"].values():
            n["scenarios"].append("recovery")
        g["nets"]["drive_rail"]["source"] = {"kind": "fact", "id": "motor.vm"}
        self.reject_code(s, g, "FACT_SCOPE")

    def test_inactive_and_unknown_incidence_query(self):
        s, g = switch_modes()
        m = ComponentGraph.from_data(s, g)
        self.assertEqual(m.incident_ports("left_net", "recovery"), ())
        with self.assertRaises(GraphError) as caught:
            m.incident_ports("left_net", "not_a_scenario")
        self.assertEqual(caught.exception.code, "REFERENCE")

    def test_source_model_only_keeps_coverage_incomplete(self):
        s, g = source_backed()
        # Identical intentionally partial topology to prior checkpoint case.
        for n, f in (("drive_rail", "motor.vm"), ("return", "motor.vm"),
                     ("logic_rail", "embedded.vdd"), ("enable", "motor.vm"),
                     ("clock", "embedded.vdd")):
            g["nets"][n]["source"] = {"kind": "fact", "id": f}
        del g["nets"]["unfused"]
        g["ports"]["battery.pos"]["required"] = False
        g["ports"]["fuse.a"]["required"] = False
        g["ports"]["motor.VM"]["role"] = "bidirectional"
        g["ports"]["power.VIN"]["role"] = "bidirectional"
        g["nets"]["drive_rail"]["source_model"] = {"kind": "fact", "id": "motor.vm"}
        c = ComponentGraph.from_data(s, g).coverage("normal")
        self.assertNotIn("provisional", c["nets"].values())
        self.assertEqual(c["source_models"]["drive_rail"], "provisional")
        self.assertTrue(c["incomplete"])

    def test_invalid_tail_role_without_head_role_violation(self):
        s, g = source_backed()
        g["ports"]["control.en"]["role"] = "load"
        self.reject_code(s, g, "DIRECTED_ROLE")

    def test_nested_graph_data_is_immutable(self):
        s, g = two_terminals()
        m = ComponentGraph.from_data(s, g)
        with self.assertRaises(TypeError):
            m.data["ports"]["source.p"]["role"] = "load"
        with self.assertRaises(TypeError):
            m.data["nets"]["rail"]["endpoints"][0] = "sink.n"
        self.assertEqual(m.port_net("source.p", "normal"), "rail")
