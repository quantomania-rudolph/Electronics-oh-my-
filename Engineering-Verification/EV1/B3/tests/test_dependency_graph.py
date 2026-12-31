"""Independent literal-oracle verification and bounded source-backed validation.

All tests construct valid B1/B2 objects BEFORE mutation of B3 documents.
Negative scope/digest tests build independently valid changed snapshots,
never rely on an upstream B1/B2 reject. Numerical claims are out of scope.
"""
from copy import deepcopy
from random import Random
import unittest
from registry import RegistrySnapshot
from component_graph import ComponentGraph, GraphError
from dependency_graph import DependencyGraph
from b3_fixtures import *

def compile_graph(t):
    return DependencyGraph.from_data(*t)

def inc(inputs,outputs):
    return {"inputs":inputs,"outputs":outputs}

class Gold(unittest.TestCase):
    def test_direct_identity(self):
        g=compile_graph(identity())
        self.assertEqual(g.relation_incidence("copy","normal"),inc({"i":"source"},{"o":"load"}))
        self.assertEqual(g.dependencies("normal"),{"copy":()})
        self.assertEqual(g.coverage("normal")["producers"]["load"],("copy",))
        self.assertEqual(g.coverage("normal")["consumers"]["source"],("copy",))
        self.assertEqual(g.coverage("normal")["qualification"],"not_evaluated")

    def test_source_chain_complete_literal_incidence(self):
        s,p,doc=source_chain(); g=compile_graph((s,p,doc))
        for rid,(ins,outs) in CHAIN_INCIDENCE.items():
            with self.subTest(relation=rid):
                self.assertEqual(g.relation_incidence(rid,"normal"),inc(ins,outs))
        self.assertEqual(g.dependencies("normal"),CHAIN_DEPENDENCIES)

    def test_source_chain_no_implicit_driver_converter_dependency(self):
        g=compile_graph(source_chain())
        self.assertEqual(g.dependencies("normal")["r.alloc_driver"],())
        self.assertEqual(g.dependencies("normal")["r.alloc_converter"],())
        self.assertEqual(g.dependencies("normal")["r.convert"],("r.converter_input",))

    def test_explicit_fan_in(self):
        g=compile_graph(source_chain())
        self.assertEqual(g.coverage("normal")["consumers"]["motor.i"],("r.aggregate","r.input_power"))
        self.assertEqual(g.coverage("normal")["producers"]["rail.i"],("r.aggregate",))

    def test_explicit_multioutput_fan_out(self):
        g=compile_graph(source_chain())
        self.assertEqual(g.relation_incidence("r.convert","normal"),
            inc({"pin":"converter.p","eta":"eta"},{"pout":"converter.out.p","loss":"converter.loss"}))
        self.assertEqual(g.coverage("normal")["producers"]["converter.out.p"],("r.convert",))
        self.assertEqual(g.coverage("normal")["producers"]["converter.loss"],("r.convert",))
        self.assertEqual(g.coverage("normal")["consumers"]["converter.loss"],())

    def test_forward_and_backward_are_distinct_authored_relationships(self):
        g=compile_graph(source_chain())
        self.assertEqual(g.relation_incidence("r.reverse","normal"),
                         inc({"p":"required.p","v":"converter.demand"},{"i":"reverse.i"}))
        self.assertEqual(g.dependencies("normal")["r.reverse"],("r.alloc_converter",))
        self.assertEqual(g.coverage("normal")["consumers"]["reverse.i"],())

    def test_physical_graph_no_relation_inference(self):
        s,p,d=source_chain(); d["relations"].clear()
        g=compile_graph((s,p,d))
        self.assertEqual(g.dependencies("normal"),{})
        self.assertEqual(set(g.coverage("normal")["missing_outputs"]),set(d["required_outputs"]["normal"]))

    def test_source_ratings_preserve_evidence_strength(self):
        g=compile_graph(source_chain()); c=g.coverage("normal")
        self.assertEqual(c["values"]["motor.vm"],"admitted_supplier_rating")
        self.assertEqual(c["values"]["motor.peak"],"admitted_supplier_rating")
        self.assertEqual(c["values"]["power.vin"],"admitted_supplier_rating")
        self.assertEqual(c["values"]["power.abs"],"admitted_limited_evidence")
        self.assertEqual(c["values"]["embedded.vdd"],"admitted_supplier_rating")
        self.assertEqual(c["qualification"],"not_evaluated")

    def test_source_evidence_original_bounds_unchanged(self):
        s,p,d=source_chain(); g=compile_graph((s,p,d))
        self.assertEqual(s.data["quantities"]["q.power.vin"]["upper"],"28")
        self.assertEqual(s.data["quantities"]["q.power.abs"]["upper"],"30")
        # 29 V is deliberately not a pass or fail here; B3 does not evaluate numerical semantics.
        self.assertEqual(s.data["quantities"]["q.mock.hot.bus"]["upper"],"29")
        self.assertEqual(g.data["values"]["power.vin"]["source"]["id"],"q.power.vin")
        self.assertEqual(g.data["values"]["power.abs"]["source"]["id"],"q.power.abs")

    def test_guard_modes_are_exclusive(self):
        modes=("normal","recovery"); s,p,d=identity(modes=modes,both=True)
        d["relations"]["copy"]["guard"]={"by_scenario":{"normal":True,"recovery":False},"source":assumption("g")}
        relation(d,"standby","identity",{"i":"backup","o":"load"},scenarios=modes,guard={"normal":False,"recovery":True})
        g=compile_graph((s,p,d))
        self.assertEqual(g.coverage("normal")["producers"]["load"],("copy",))
        self.assertEqual(g.coverage("recovery")["producers"]["load"],("standby",))
        self.assertEqual(g.relation_incidence("standby","normal"),inc({},{}))
        self.assertEqual(g.declared_incidence("standby"),inc({"i":"backup"},{"o":"load"}))

    def test_false_guard_preserves_relation_declaration(self):
        s,p,d=identity(); d["relations"]["copy"]["guard"]={"by_scenario":{"normal":False},"source":assumption("g")}
        g=compile_graph((s,p,d))
        self.assertEqual(g.coverage("normal")["relations"]["copy"],"inactive")
        self.assertEqual(g.coverage("normal")["missing_outputs"],("load",))
        self.assertEqual(g.declared_incidence("copy"),inc({"i":"source"},{"o":"load"}))

    def test_unknown_guard_blocks_output(self):
        s,p,d=identity(); d["relations"]["copy"]["guard"]={"by_scenario":{"normal":None},"source":assumption("g")}
        g=compile_graph((s,p,d)); c=g.coverage("normal")
        self.assertEqual(c["relations"]["copy"],"unknown_guard")
        self.assertEqual(c["values"]["load"],"blocked_guard")
        self.assertEqual(c["blocked_outputs"],("load",))
        self.assertEqual(c["possible_producers"]["load"],("copy",))
        self.assertEqual(g.relation_incidence("copy","normal"),inc({},{}))

    def test_unknown_guard_blocks_transitively(self):
        s,p,d=identity(); d["relations"]["copy"]["guard"]={"by_scenario":{"normal":None},"source":assumption("g")}
        derived(d,"downstream")
        relation(d,"consumer","identity",{"i":"load","o":"downstream"})
        d["required_outputs"]["normal"]=["downstream"]
        g=compile_graph((s,p,d))
        self.assertEqual(g.coverage("normal")["values"]["downstream"],"blocked_upstream")
        self.assertEqual(g.coverage("normal")["blocked_outputs"],("downstream",))

    def test_unknown_guard_alternative_cannot_be_silenced_by_known_writer(self):
        s,p,d=identity(both=True)
        relation(d,"alternate","identity",{"i":"backup","o":"load"},guard={"normal":None})
        g=compile_graph((s,p,d))
        self.assertEqual(g.coverage("normal")["blocked_outputs"],("load",))
        self.assertEqual(g.coverage("normal")["producers"]["load"],("copy",))
        self.assertEqual(g.coverage("normal")["possible_producers"]["load"],("alternate",))

    def test_declared_feedback_cycle_preserved_for_later_solver(self):
        d=base(); s,p,b=mk(d)
        derived(b,"a"); derived(b,"b")
        relation(b,"r1","identity",{"i":"a","o":"b"})
        relation(b,"r2","identity",{"i":"b","o":"a"})
        g=compile_graph((s,p,b))
        self.assertEqual(g.dependencies("normal"),{"r1":("r2",),"r2":("r1",)})
        self.assertEqual(g.coverage("normal")["qualification"],"not_evaluated")

    def test_intersection_explicit_separate_producers(self):
        s,p,d=identity(both=True)
        derived(d,"bound")
        relation(d,"combine","constraint_intersection",{"limit_a":"load","limit_b":"backup","allowed":"bound"})
        g=compile_graph((s,p,d))
        self.assertEqual(g.relation_incidence("combine","normal"),
                         inc({"limit_a":"load","limit_b":"backup"},{"allowed":"bound"}))
        self.assertEqual(g.dependencies("normal")["combine"],("copy",))

    def test_custom_extension_no_engine_rewrite(self):
        d=base()
        d["quantities"]["q.force"]=q("N","100","140",key="force")
        d["quantities"]["q.ratio"]=q("1","0.4","0.5",key="ratio")
        s,p,b=mk(d); leaf(b,"force","q.force","N"); leaf(b,"ratio","q.ratio","1"); derived(b,"out","N")
        relation(b,"lever","fulcrum_custom",{"force":"force","ratio":"ratio","out":"out"},revision=7)
        g=compile_graph((s,p,b))
        self.assertEqual(g.relation_incidence("lever","normal"),inc({"force":"force","ratio":"ratio"},{"out":"out"}))
        self.assertEqual(g.coverage("normal")["relations"]["lever"],"provisional")

    def test_temperature_kind_preserved(self):
        d=base(); d["quantities"]["q.ambient"]=q("K","293","303",key="ambient")
        d["quantities"]["q.rise"]=q("K","7","8",kind="delta",key="rise")
        s,p,b=mk(d); leaf(b,"ambient","q.ambient","K"); leaf(b,"rise","q.rise","K","delta")
        derived(b,"hot","K"); relation(b,"t","thermal_delta",{"ambient":"ambient","rise":"rise","hot":"hot"})
        g=compile_graph((s,p,b))
        self.assertEqual(g.relation_incidence("t","normal"),inc({"ambient":"ambient","rise":"rise"},{"hot":"hot"}))

    def test_temperature_fan_out(self):
        d=base(); d["quantities"]["q.t"]=q("K","293","303",key="t")
        s,p,b=mk(d); leaf(b,"ambient","q.t","K"); derived(b,"driver","K"); derived(b,"logic","K")
        relation(b,"weather","thermal_spread",{"ambient":"ambient","driver":"driver","logic":"logic"})
        g=compile_graph((s,p,b))
        self.assertEqual(g.relation_incidence("weather","normal"),inc({"ambient":"ambient"},{"driver":"driver","logic":"logic"}))

    def test_optional_role_omitted(self):
        s,p,d=identity(); d["relations"]["copy"]["definition"]["id"]="optional_sensor"
        g=compile_graph((s,p,d))
        self.assertEqual(g.relation_incidence("copy","normal"),inc({"i":"source"},{"o":"load"}))

    def test_optional_role_explicit(self):
        s,p,d=identity(both=True); d["relations"]["copy"]["definition"]["id"]="optional_sensor"
        d["relations"]["copy"]["bindings"]["cal"]="backup"
        g=compile_graph((s,p,d))
        self.assertEqual(g.relation_incidence("copy","normal"),inc({"i":"source","cal":"backup"},{"o":"load"}))

    def test_missing_derived_producer_retains_id_and_dependency(self):
        s,p,d=identity(); del d["relations"]["copy"]; derived(d,"further")
        relation(d,"use","identity",{"i":"load","o":"further"})
        d["required_outputs"]["normal"]=["load","further"]
        g=compile_graph((s,p,d)); c=g.coverage("normal")
        self.assertEqual(c["values"]["load"],"missing_producer")
        self.assertEqual(c["values"]["further"],"blocked_upstream")
        self.assertEqual(c["missing_outputs"],("load",))
        self.assertEqual(c["blocked_outputs"],("further","load"))
        self.assertEqual(c["consumers"]["load"],("use",))
        self.assertEqual(c["producers"]["load"],())

    def test_unknown_source_is_not_missing_reference(self):
        d=base(components=("motor",)); add_request(d)
        s,p,b=mk(d); leaf(b,"unknown","q.unknown"); derived(b,"out")
        relation(b,"read","identity",{"i":"unknown","o":"out"})
        b["required_outputs"]["normal"]=["out"]
        g=compile_graph((s,p,b)); c=g.coverage("normal")
        self.assertEqual(c["values"]["unknown"],"unknown")
        self.assertEqual(c["blocked_outputs"],("out",))

    def test_unconsumed_required_quantity_reported(self):
        d=base(components=("motor",)); d["quantities"]["q.demand"]=q("V","12","15",key="demand")
        d["requirements"]["demand"]=requirement()
        s,p,b=mk(d); g=compile_graph((s,p,b))
        self.assertIn("q.demand",g.coverage("normal")["unused_required_quantities"])
        self.assertTrue(g.coverage("normal")["incomplete"])

    def test_role_semantics_capacity_separate_from_demand(self):
        s,p,d=identity()
        d["role_semantics"]={"identity":{"i":"demand","o":"demand"}}
        d["values"]["source"]["semantic"]="demand"; d["values"]["load"]["semantic"]="demand"
        g=compile_graph((s,p,d))
        self.assertEqual(g.relation_incidence("copy","normal"),inc({"i":"source"},{"o":"load"}))

    def test_input_object_mutation_does_not_change_compiled_graph(self):
        s,p,d=identity(); g=compile_graph((s,p,d)); digest=g.digest
        d["relations"]["copy"]["bindings"]["i"]="load"; d["values"]["source"]["source"]["id"]="fake"
        self.assertEqual(g.digest,digest)
        self.assertEqual(g.relation_incidence("copy","normal"),inc({"i":"source"},{"o":"load"}))
        with self.assertRaises(TypeError): g.data["relations"]["copy"]["bindings"]["i"]="load"

    def test_set_reorder_invariant(self):
        s,p,d=identity(modes=("normal","recovery")); a=compile_graph((s,p,d))
        clone=deepcopy(d); clone["relations"]["copy"]["scenarios"].reverse()
        clone["values"]["source"]["scenarios"].reverse(); clone["values"]["load"]["scenarios"].reverse()
        clone["values"]=dict(reversed(list(clone["values"].items())))
        self.assertEqual(a.digest,compile_graph((s,p,clone)).digest)

    def test_role_swap_changes_identity_even_for_same_unit(self):
        s,p,d=identity(both=True); derived(d,"bound")
        relation(d,"combine","constraint_intersection",{"limit_a":"load","limit_b":"backup","allowed":"bound"})
        a=compile_graph((s,p,d)); d["relations"]["combine"]["bindings"].update(limit_a="backup",limit_b="load")
        b=compile_graph((s,p,d))
        self.assertNotEqual(a.digest,b.digest)
        self.assertEqual(b.relation_incidence("combine","normal"),inc({"limit_a":"backup","limit_b":"load"},{"allowed":"bound"}))

    def test_guard_selector_records_exogenous_read(self):
        d=base(); d["quantities"]["q.in"]=q("V","12","14",key="in")
        d["scenarios"]["normal"]["condition_ids"]=["q.in"]
        s,p,b=mk(d); leaf(b,"source","q.in"); derived(b,"load")
        relation(b,"copy","identity",{"i":"source","o":"load"},guard={"normal":True})
        b["relations"]["copy"]["guard"]["selectors"]=["source"]
        g=compile_graph((s,p,b))
        self.assertEqual(g.guard_reads("copy"),("source",))

    def test_guard_unknown_selector_blocks_declared_true(self):
        d=base(components=("motor",)); add_request(d); d["scenarios"]["normal"]["condition_ids"]=["q.unknown"]
        s,p,b=mk(d); leaf(b,"unknown","q.unknown"); derived(b,"out")
        relation(b,"r","identity",{"i":"unknown","o":"out"},guard={"normal":True})
        b["relations"]["r"]["guard"]["selectors"]=["unknown"]; b["required_outputs"]["normal"]=["out"]
        g=compile_graph((s,p,b))
        self.assertEqual(g.coverage("normal")["relations"]["r"],"unknown_guard")
        self.assertEqual(g.coverage("normal")["blocked_outputs"],("out",))

class Poison(unittest.TestCase):
    def reject(self,t,mutator,code=None):
        s,p,d=t; mutator(d)
        with self.assertRaises(GraphError) as caught:
            compile_graph((s,p,d))
        if code: self.assertEqual(caught.exception.code,code)
        self.assertTrue(caught.exception.at)

    def test_missing_required_input(self):
        self.reject(identity(),lambda d:d["relations"]["copy"]["bindings"].pop("i"),"ROLE_BINDINGS")

    def test_missing_second_input(self):
        self.reject(source_chain(),lambda d:d["relations"]["r.input_power"]["bindings"].pop("i"),"ROLE_BINDINGS")

    def test_missing_second_output(self):
        self.reject(source_chain(),lambda d:d["relations"]["r.convert"]["bindings"].pop("loss"),"ROLE_BINDINGS")

    def test_undeclared_role(self):
        self.reject(identity(),lambda d:d["relations"]["copy"]["bindings"].update(invented="source"),"ROLE_BINDINGS")

    def test_input_wrong_dimension(self):
        self.reject(source_chain(),lambda d:d["relations"]["r.input_power"]["bindings"].update(v="motor.i"),"ROLE_TYPE")

    def test_output_wrong_dimension(self):
        self.reject(source_chain(),lambda d:d["relations"]["r.convert"]["bindings"].update(loss="rail.i"),"ROLE_TYPE")

    def test_same_dimension_wrong_kind(self):
        self.reject(source_chain(),lambda d:d["relations"]["r.recommended"]["bindings"].update(i="power.abs"),"ROLE_TYPE")

    def test_capacity_wrong_semantic(self):
        s,p,d=identity(); d["role_semantics"]={"identity":{"i":"demand","o":"demand"}}
        d["values"]["source"]["semantic"]="capacity"; d["values"]["load"]["semantic"]="demand"
        self.reject((s,p,d),lambda d:None,"ROLE_SEMANTIC")

    def test_missing_semantic(self):
        s,p,d=identity(); d["role_semantics"]={"identity":{"i":"demand","o":"demand"}}
        d["values"]["source"]["semantic"]="demand"
        self.reject((s,p,d),lambda d:None,"ROLE_SEMANTIC")

    def test_unknown_semantic_role(self):
        self.reject(identity(),lambda d:d.update(role_semantics={"identity":{"fake":"capacity"}}))

    def test_role_semantics_unregistered_template(self):
        self.reject(identity(),lambda d:d.update(role_semantics={"fake":{"i":"capacity"}}))

    def test_source_quantity_dimension_mismatch(self):
        self.reject(identity(),lambda d:d["values"]["source"].update(unit="A"),"SOURCE_QUANTITY_TYPE")

    def test_source_quantity_kind_mismatch(self):
        self.reject(identity(),lambda d:d["values"]["source"].update(kind="delta"),"SOURCE_QUANTITY_TYPE")

    def test_source_quantity_wrong_component(self):
        self.reject(source_chain(),lambda d:d["values"]["power.vin"].update(component_id="motor"),"SOURCE_QUANTITY_SCOPE")

    def test_fact_without_scope_cannot_be_global(self):
        self.reject(source_chain(),lambda d:d["values"]["power.vin"].pop("component_id"),"SOURCE_QUANTITY_SCOPE")

    def test_original_fact_not_computational_output(self):
        self.reject(identity(),lambda d:d["relations"]["copy"]["bindings"].update(o="source"),"SOURCE_WRITE")

    def test_unknown_quantity_reference_not_unknown_data(self):
        self.reject(identity(),lambda d:d["values"]["source"]["source"].update(id="q.absent"))

    def test_unknown_input_value(self):
        self.reject(identity(),lambda d:d["relations"]["copy"]["bindings"].update(i="absent"))

    def test_unknown_output_value(self):
        self.reject(identity(),lambda d:d["relations"]["copy"]["bindings"].update(o="absent"))

    def test_unknown_template(self):
        self.reject(identity(),lambda d:d["relations"]["copy"]["definition"].update(id="invented"))

    def test_stale_template_revision(self):
        self.reject(identity(),lambda d:d["relations"]["copy"]["definition"].update(revision=2),"STALE_DEFINITION")

    def test_unknown_component_scope(self):
        self.reject(identity(),lambda d:d["relations"]["copy"].update(scope="absent"),"REFERENCE")

    def test_component_value_not_active_in_relation_scenario(self):
        s,p,d=identity(modes=("normal","recovery"))
        self.reject((s,p,d),lambda d:d["values"]["load"].update(scenarios=["normal"]),"VALUE_SCENARIO")

    def test_unknown_scenario_reference(self):
        self.reject(identity(),lambda d:d["relations"]["copy"].update(scenarios=["fictional"]))

    def test_unknown_required_output(self):
        self.reject(identity(),lambda d:d["required_outputs"]["normal"].append("absent"))

    def test_required_output_wrong_scenario(self):
        s,p,d=identity(modes=("normal","recovery"))
        d["relations"]["copy"]["scenarios"]=["normal"]; d["values"]["load"]["scenarios"]=["normal"]
        self.reject((s,p,d),lambda d:None)

    def test_two_definite_active_writers(self):
        s,p,d=identity(both=True)
        relation(d,"second","identity",{"i":"backup","o":"load"})
        self.reject((s,p,d),lambda d:None,"MULTIPLE_WRITERS")

    def test_guard_overlap_active_writers_same_scenario(self):
        s,p,d=identity(modes=("normal","recovery"),both=True)
        relation(d,"second","identity",{"i":"backup","o":"load"},scenarios=("normal","recovery"),
                 guard={"normal":True,"recovery":False})
        self.reject((s,p,d),lambda d:None,"MULTIPLE_WRITERS")

    def test_missing_guard_mode(self):
        s,p,d=identity(modes=("normal","recovery"))
        self.reject((s,p,d),lambda d:d["relations"]["copy"].update(guard={"by_scenario":{"normal":True},"source":assumption("guard")}),"GUARD_STATES")

    def test_guard_non_boolean(self):
        self.reject(identity(),lambda d:d["relations"]["copy"].update(guard={"by_scenario":{"normal":"false"},"source":assumption("guard")}),"GUARD_VALUE")

    def test_guard_numeric_one_not_boolean(self):
        self.reject(identity(),lambda d:d["relations"]["copy"].update(guard={"by_scenario":{"normal":1},"source":assumption("guard")}),"GUARD_VALUE")

    def test_guard_derived_feedback_without_protocol(self):
        self.reject(identity(),lambda d:d["relations"]["copy"].update(guard={"by_scenario":{"normal":True},"source":assumption("guard"),"selectors":["load"]}),"GUARD_SELECTOR")

    def test_guard_unregistered_exogenous_condition(self):
        self.reject(identity(),lambda d:d["relations"]["copy"].update(guard={"by_scenario":{"normal":True},"source":assumption("guard"),"selectors":["source"]}),"GUARD_SELECTOR")

    def test_arbitrary_expression_rejected(self):
        self.reject(identity(),lambda d:d["relations"]["copy"].update(executable="__import__('os').system('false')"))

    def test_unreviewed_extension_field_rejected(self):
        self.reject(identity(),lambda d:d["relations"]["copy"].update(adapter_code="lambda x:x"))

    def test_missing_source_rationale(self):
        self.reject(identity(),lambda d:d["relations"]["copy"]["source"].pop("rationale"))

    def test_unknown_relation_fact_reference(self):
        self.reject(identity(),lambda d:d["relations"]["copy"].update(source={"kind":"fact","id":"absent"}))

    def test_stale_registry_digest(self):
        self.reject(identity(),lambda d:d.update(registry_digest="0"*64))

    def test_stale_component_graph_digest(self):
        self.reject(identity(),lambda d:d.update(component_graph_digest="0"*64),"COMPONENT_GRAPH_DIGEST")

    def test_unsupported_schema_version(self):
        self.reject(identity(),lambda d:d.update(schema_version=2))

    def test_duplicate_scenario_ids(self):
        self.reject(identity(),lambda d:d["values"]["source"]["scenarios"].append("normal"))

    def test_duplicate_required_output_ids(self):
        self.reject(identity(),lambda d:d["required_outputs"]["normal"].append("load"))

    def test_derived_value_cannot_claim_source_quantity(self):
        self.reject(identity(),lambda d:d["values"]["load"]["source"].update(id="q.in"))

    def test_reordered_roles_not_silently_used_as_position(self):
        self.reject(source_chain(),lambda d:d["relations"]["r.input_power"]["bindings"].update(v="motor.i",i="driver.demand"),"ROLE_TYPE")

    def test_actual_changed_source_pin_stale(self):
        d0=base(); d0["quantities"]["q.in"]=q("V","12","14",key="in")
        s,p,d=mk(d0)
        # Only the authored numeric value changes, not topology or PDF.
        changed=deepcopy(d0); changed["quantities"]["q.in"]=q("V","13","14",key="in")
        ss,pp,_=mk(changed)
        with self.assertRaises(GraphError) as caught:
            compile_graph((ss,pp,d))
        self.assertTrue(caught.exception.at)

    def test_actual_changed_topology_pin_stale(self):
        d=base(real=True); s,orig=source_backed(d)
        p=ComponentGraph.from_data(s,orig)
        doc=dict(schema_version=1,registry_digest=s.digest,component_graph_digest=p.digest,
                 values={},relations={},required_outputs={"normal":[]})
        changed=deepcopy(orig); changed["nets"]["drive_rail"]["source"]["rationale"]="Different authored plan"
        pp=ComponentGraph.from_data(s,changed)
        self.assertNotEqual(pp.digest,p.digest)
        with self.assertRaises(GraphError) as caught:
            compile_graph((s,pp,doc))
        self.assertEqual(caught.exception.code,"COMPONENT_GRAPH_DIGEST")


class GeneratedIndependentIncidence(unittest.TestCase):
    def test_100_deterministic_random_graphs_and_poisons(self):
        """External matrix oracle: each relation given independent integer edges.

        100 valid shape variants, 100 duplicate writer poisons, 100 order comparisons;
        one unittest method, not 300 independent designs or electrical validations.
        """
        rng=Random(923157)
        d=base(); d["quantities"]["q.seed"]=q("V","10","10",key="seed"); s,p,blank=mk(d)
        for n in range(100):
            with self.subTest(case=n):
                b=deepcopy(blank); count=rng.randrange(3,25)
                leaf(b,"seed","q.seed")
                # Acyclic construction chosen solely for independent expected matrix:
                # one writer per vertex, seeds may be used many times, arbitrary fanout.
                parents=[rng.randrange(0,i) for i in range(1,count+1)]
                expected={}
                for i,parent in enumerate(parents,1):
                    output=f"v{i}"; rid=f"r{i}"; derived(b,output)
                    in_id=f"v{parent}" if parent else "seed"
                    relation(b,rid,"identity",{"i":in_id,"o":output})
                    expected[rid]=(f"r{parent}",) if parent else ()
                g=compile_graph((s,p,b))
                self.assertEqual(g.dependencies("normal"),expected)
                for i,parent in enumerate(parents,1):
                    self.assertEqual(g.relation_incidence(f"r{i}","normal"),
                                     inc({"i":f"v{parent}" if parent else "seed"},{"o":f"v{i}"}))
                shuffled=deepcopy(b)
                shuffled["relations"]=dict(reversed(list(shuffled["relations"].items())))
                shuffled["values"]=dict(reversed(list(shuffled["values"].items())))
                self.assertEqual(g.digest,compile_graph((s,p,shuffled)).digest)
                relation(b,"bad","identity",{"i":"seed","o":"v1"})
                with self.assertRaises(GraphError) as caught:
                    compile_graph((s,p,b))
                self.assertEqual(caught.exception.code,"MULTIPLE_WRITERS")

class AdditionalCoverage(unittest.TestCase):
    def test_component_bound_obligation_resolves_exact_relation(self):
        g=compile_graph(component_obligation())
        self.assertEqual(g.coverage("normal")["obligations"][("component","motor","rel.identity")],"bound")
        self.assertNotIn("q.motor.vm",g.coverage("normal")["unused_required_quantities"])

    def test_component_obligation_inactive_guard_not_bound(self):
        s,p,d=component_obligation()
        d["relations"]["relation.motor"]["guard"]={"by_scenario":{"normal":False},"source":assumption("inactive")}
        g=compile_graph((s,p,d))
        self.assertEqual(g.coverage("normal")["obligations"][("component","motor","rel.identity")],"inactive")
        self.assertTrue(g.coverage("normal")["incomplete"])

    def test_component_obligation_missing_exact_instance(self):
        s,p,d=component_obligation(); d["relations"]["other"]=d["relations"].pop("relation.motor")
        with self.assertRaises(GraphError) as caught:
            compile_graph((s,p,d))
        self.assertEqual(caught.exception.code,"REFERENCE")
        self.assertIn("obligations",caught.exception.at)

    def test_component_obligation_wrong_scope_rejected(self):
        s,p,d=component_obligation(); d["relations"]["relation.motor"].pop("scope")
        with self.assertRaises(GraphError) as caught:
            compile_graph((s,p,d))
        self.assertEqual(caught.exception.code,"OBLIGATION_SCOPE")

    def test_component_requirement_explicit_consumption(self):
        g=compile_graph(scoped_requirement())
        self.assertNotIn("q.demand",g.coverage("normal")["unused_required_quantities"])

    def test_component_requirement_unscoped_alias_cannot_consume(self):
        s,p,d=scoped_requirement()
        d["values"]["demand"].pop("component_id")
        with self.assertRaises(GraphError) as caught:
            compile_graph((s,p,d))
        self.assertEqual(caught.exception.code,"SOURCE_QUANTITY_SCOPE")

    def test_port_requirement_owner_alone_does_not_consume(self):
        s,p,d=scoped_requirement(level="port")
        g=compile_graph((s,p,d))
        self.assertIn("q.demand",g.coverage("normal")["unused_required_quantities"])

    def test_port_requirement_exact_port_consumption(self):
        s,p,d=scoped_requirement(level="port")
        d["values"]["demand"]["port_id"]="motor.p"
        g=compile_graph((s,p,d))
        self.assertNotIn("q.demand",g.coverage("normal")["unused_required_quantities"])

    def test_port_wrong_owner_rejected(self):
        s,p,d=scoped_requirement(level="port")
        d["values"]["demand"]["port_id"]="reserve.p"
        with self.assertRaises(GraphError) as caught:
            compile_graph((s,p,d))
        self.assertTrue(caught.exception.at.startswith("values.demand"))

    def test_port_missing_component_rejected(self):
        s,p,d=scoped_requirement(level="port")
        d["values"]["demand"]["port_id"]="motor.p"; d["values"]["demand"].pop("component_id")
        with self.assertRaises(GraphError) as caught:
            compile_graph((s,p,d))
        self.assertTrue(caught.exception.at.startswith("values.demand"))

    def test_obligation_dotted_identifiers_do_not_alias(self):
        # Independently authored adversarial composite-key collision: both records
        # are individually valid and their canonical registry digest is order-invariant.
        d=base(components=("a.b","a"))
        d["quantities"]["q.shared"]=q("V","12","14",key="shared")
        d["information_requests"]["req.blocked"]=dict(question="Missing dependency",owner="fixture.author",
            severity="critical",status="open",quantity_ids=[],blocked_ids=["a.b"],
            dedupe_key="blocked.test",component_id="a.b")
        d["definitions"]["inv.test"]=dict(kind="invariant",revision=1,author="fixture.author",
            description="Fixture invariant",roles={"v":role("V","input")},relationships=[],invariants=[])
        for cid,rid,status,target in [("a.b","c","blocked","req.blocked"),("a","b.c","bound","r.good")]:
            template(d,rid,{"i":role("V","input"),"o":role("V","output")})
            typ="type."+cid
            d["definitions"][typ]=dict(kind="component_type",revision=1,author="fixture.author",
                description="Collision",roles={"v":role("V","input")},relationships=[rid],invariants=["inv.test"])
            d["components"][cid]["definition"]={"id":typ,"revision":1}
            st=d["components"][cid]["states"]["normal"]
            st["quantity_ids"]=["q.shared"]; st["bindings"]={"v":"q.shared"}
            st["obligations"]["relationships"]={rid:dict(revision=1,status=status,target_id=target)}
            st["obligations"]["invariants"]={"inv.test":dict(revision=1,status="bound",target_id="fixture.inv")}
        def authored(reg):
            s,p,b=mk(reg)
            leaf(b,"v1","q.shared",component="a")
            leaf(b,"v2","q.shared",component="a.b")
            derived(b,"out",component="a")
            relation(b,"r.good","b.c",{"i":"v1","o":"out"},scope="a")
            return compile_graph((s,p,b))
        x=authored(d)
        d["components"]=dict(reversed(list(d["components"].items())))
        y=authored(d)
        expected={("component","a.b","c"):"blocked_request",("component","a","b.c"):"bound"}
        self.assertEqual(x.digest,y.digest)
        self.assertEqual(x.coverage("normal")["obligations"],expected)
        self.assertEqual(y.coverage("normal")["obligations"],expected)
        self.assertTrue(x.coverage("normal")["incomplete"])

    def test_false_guard_read_retained_separately(self):
        d=base(); d["quantities"]["q.in"]=q("V","12","14",key="in")
        d["scenarios"]["normal"]["condition_ids"]=["q.in"]
        s,p,b=mk(d); leaf(b,"source","q.in"); derived(b,"load")
        relation(b,"copy","identity",{"i":"source","o":"load"},guard={"normal":False})
        b["relations"]["copy"]["guard"]["selectors"]=["source"]
        g=compile_graph((s,p,b)); c=g.coverage("normal")
        self.assertEqual(c["guard_consumers"]["source"],("copy",))
        self.assertEqual(c["consumers"]["source"],())
        self.assertEqual(c["relations"]["copy"],"inactive")
        self.assertEqual(g.guard_reads("copy"),("source",))
        self.assertNotIn("q.in",c["unused_required_quantities"])

    def test_part_class_default_requires_each_active_member(self):
        d=base(components=("motor","reserve"))
        for cid in d["components"]:
            d["components"][cid]["part"]="mock.shared"
        d["quantities"]["q.demand"]=q("V","12","14",key="demand")
        d["requirements"]["demand"]=requirement(scope={"level":"part_class","id":"mock.shared"})
        s,p,b=mk(d); leaf(b,"first","q.demand",component="motor"); derived(b,"first.out",component="motor")
        relation(b,"r.one","identity",{"i":"first","o":"first.out"},scope="motor")
        c=compile_graph((s,p,b)).coverage("normal")
        self.assertEqual(c["requirement_consumption"]["demand"],
                         {"scope":"part_class","status":"unconsumed","missing_targets":(("q.demand","reserve"),)})
        leaf(b,"second","q.demand",component="reserve"); derived(b,"second.out",component="reserve")
        relation(b,"r.two","identity",{"i":"second","o":"second.out"},scope="reserve")
        c=compile_graph((s,p,b)).coverage("normal")
        self.assertEqual(c["requirement_consumption"]["demand"],
                         {"scope":"part_class","status":"consumed_not_qualified","missing_targets":()})
        self.assertNotIn("q.demand",c["unused_required_quantities"])
