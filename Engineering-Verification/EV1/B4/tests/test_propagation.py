"""B4 independent numeric and scheduling oracles; no implementation-derived expected values."""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
from random import Random
import unittest
from b4_fixtures import *
from propagation import Interval, Adapter, standard_adapter, custom_adapter, propagate


def run(fixture, specs, scenario="normal"):
    g=graph(fixture)
    adapters={name:standard_adapter(g.registry,name,operation,roles=roles)
              for name,(operation,roles) in specs.items()}
    return propagate(g,scenario,adapters)

def single(fixture,definition,operation,roles=None):
    return run(fixture,{definition:(operation,roles)})

def custom(g,evaluate,definition="conversion",fingerprint="a"*64):
    return custom_adapter(g.registry,definition,source="Independent authored fixture; not validated physics",
                          domain="Fixture only",oracle="Hand-calculated interval endpoints",evaluate=evaluate,
                          implementation_fingerprint=fingerprint)

ID={"identity":("identity",None)}

class NumericalGold(unittest.TestCase):
    def bounds(self,result,value,lo,hi):
        self.assertIn(value,result["values"])
        x=result["values"][value]
        self.assertIsInstance(x.lo,F)
        self.assertIsInstance(x.hi,F)
        self.assertEqual((x.lo,x.hi),(F(lo),F(hi)))

    def test_source_chain_exact_rational_values(self):
        r=run(source_chain(),SOURCE_CHAIN_ADAPTERS)
        for value,(lo,hi) in SOURCE_CHAIN_EXPECTED.items():
            with self.subTest(value=value):
                self.bounds(r,value,lo,hi)
        self.assertTrue(all(status=="computed" for status in r["relations"].values()))
        self.assertEqual(r["qualification"],"not_evaluated")
        self.assertEqual(r["missing_outputs"],())

    def test_source_chain_kahn_order_independent_oracle(self):
        r=run(source_chain(),SOURCE_CHAIN_ADAPTERS)
        self.assertEqual(r["order"],SOURCE_CHAIN_ORDER)

    def test_identity_preserves_uncertainty_interval(self):
        r=run(identity(),ID)
        self.bounds(r,"load","12","14")
        self.assertEqual(r["relations"]["copy"],"computed")
        self.assertEqual(r["qualification"],"not_evaluated")

    def test_positive_power_product(self):
        r=single(pv(),"input_power","power_vi")
        self.bounds(r,"p","24","45") # 12*2, 15*3

    def test_signed_product_all_four_corners(self):
        # (-2)*(-4)=8, (-2)*5=-10, 3*(-4)=-12, 3*5=15.
        r=single(pv(v=("-2","3"),i=("-4","5"),signed=True),"input_power","power_vi")
        self.bounds(r,"p","-12","15")

    def test_signed_product_negative_only(self):
        r=single(pv(v=("-5","-2"),i=("3","4"),signed=True),"input_power","power_vi")
        self.bounds(r,"p","-20","-6")

    def test_forward_backward_not_same_endpoint_rounding(self):
        r=single(reverse(),"demand_reverse","reverse_pv")
        self.bounds(r,"i","4","9") # 12/3, 18/2 not pairwise 12/2..18/3.

    def test_exact_nonterminating_quotient(self):
        r=single(reverse(p=("1","1"),v=("3","3")),"demand_reverse","reverse_pv")
        self.bounds(r,"i",F(1,3),F(1,3))

    def test_signed_negative_denominator(self):
        # Corners: -3, -6, -4.5, -9: ordered range -9..-3.
        r=single(reverse(p=("12","18"),v=("-4","-2"),signed=True),"demand_reverse","reverse_pv")
        self.bounds(r,"i","-9","-3")

    def test_multioutput_converter_independent_loss_bounds(self):
        # Pout = Pin*eta = 8..18. Loss = Pin*(1-eta) = 1..4.
        # Subtracting independent Pout from Pin produces wide/negative false bounds.
        r=single(convert(),"conversion","converter")
        self.bounds(r,"pout","8","18")
        self.bounds(r,"loss","1","4")

    def test_ideal_converter_efficiency_endpoint(self):
        r=single(convert(pin=("2","3"),eta=("1","1")),"conversion","converter")
        self.bounds(r,"pout","2","3")
        self.bounds(r,"loss","0","0")

    def test_zero_efficiency_endpoint(self):
        r=single(convert(pin=("2","3"),eta=("0","0")),"conversion","converter")
        self.bounds(r,"pout","0","0")
        self.bounds(r,"loss","2","3")

    def test_intersection_recommended_limits(self):
        r=single(intersection(),"constraint_intersection","intersection",{"a":"limit_a","b":"limit_b","out":"allowed"})
        self.bounds(r,"out","4.5","28")

    def test_intersection_touching_endpoint_is_nonempty(self):
        r=single(intersection(("4.5","12"),("12","24")),"constraint_intersection","intersection",
                 {"a":"limit_a","b":"limit_b","out":"allowed"})
        self.bounds(r,"out","12","12")

    def test_temperature_absolute_plus_delta(self):
        r=single(thermal(),"thermal_delta","thermal_add")
        self.bounds(r,"hot","291","311")

    def test_external_lever_ratio_fixture(self):
        # The externally specified force ratio is model input, not a validated
        # actuator load or geometric lever solution. 100*.4..140*.5=40..70.
        r=single(lever(),"fulcrum_custom","fulcrum")
        self.bounds(r,"out","40","70")
        self.assertEqual(r["qualification"],"not_evaluated")

    def test_custom_adapter_versioned_outputs(self):
        g=graph(convert())
        # Deliberately simplified external fixture: exact quarter input allocated to
        # output, zero-load bypass ratio ignored by external model. No converter safety.
        def model(inp):
            return {"pout":Interval(inp["pin"].lo/4,inp["pin"].hi/4),
                    "loss":Interval(inp["pin"].lo*3/4,inp["pin"].hi*3/4)}
        r=propagate(g,"normal",{"conversion":custom(g,model)})
        self.bounds(r,"pout","2.5","5")
        self.bounds(r,"loss","7.5","15")
        self.assertEqual(r["qualification"],"not_evaluated")

    def test_repeated_snapshot_same_and_deterministic_order_under_reorder(self):
        s,p,b=source_chain(); a=run((s,p,b),SOURCE_CHAIN_ADAPTERS)
        clone=deepcopy(b)
        clone["relations"]=dict(reversed(list(clone["relations"].items())))
        clone["values"]=dict(reversed(list(clone["values"].items())))
        c=run((s,p,clone),SOURCE_CHAIN_ADAPTERS)
        self.assertEqual(a,c)
        self.assertEqual(a,run((s,p,b),SOURCE_CHAIN_ADAPTERS))

    def test_source_stress_not_a_validation_approval(self):
        r=run(source_chain(),SOURCE_CHAIN_ADAPTERS)
        self.bounds(r,"power.limit","4.5","28")
        self.bounds(r,"power.stress","-0.3","30")
        self.bounds(r,"hot.bus","29","29")
        # A 29 V input lies inside stress range and outside recommended range.
        # No electrical invariant is asserted in B4; no pass is issued.
        self.assertEqual(r["qualification"],"not_evaluated")

class NumericPoison(unittest.TestCase):
    def assert_blocked(self,result,output,relation_id,status):
        self.assertNotIn(output,result["values"])
        self.assertEqual(result["relations"][relation_id],status)
        self.assertEqual(result["qualification"],"not_evaluated")
        self.assertIn(output,result["missing_outputs"])
        self.assertTrue(result["issues"])

    def test_divide_through_zero_loud_domain_error(self):
        r=single(reverse(v=("-1","2"),signed=True),"demand_reverse","reverse_pv")
        self.assert_blocked(r,"i","r","domain_error")

    def test_divide_touching_zero_loud_domain_error(self):
        r=single(reverse(v=("0","2")),"demand_reverse","reverse_pv")
        self.assert_blocked(r,"i","r","domain_error")

    def test_divide_exact_zero_loud_domain_error(self):
        r=single(reverse(v=("0","0")),"demand_reverse","reverse_pv")
        self.assert_blocked(r,"i","r","domain_error")

    def test_converter_efficiency_above_one_no_partial_publish(self):
        r=single(convert(eta=("0.9","1.01")),"conversion","converter")
        self.assert_blocked(r,"pout","r","domain_error")
        self.assertNotIn("loss",r["values"])

    def test_converter_efficiency_below_zero_no_partial_publish(self):
        r=single(convert(eta=("-0.01","0.5")),"conversion","converter")
        self.assert_blocked(r,"loss","r","domain_error")
        self.assertNotIn("pout",r["values"])

    def test_empty_interval_intersection_loud_failure(self):
        r=single(intersection(("1","2"),("3","4")),"constraint_intersection","intersection",
                 {"a":"limit_a","b":"limit_b","out":"allowed"})
        self.assert_blocked(r,"out","r","domain_error")

    def test_domain_failure_blocks_dependent_not_independent(self):
        r=run(blocked_and_independent(),{"demand_reverse":("reverse_pv",None),"id_current":("identity",None)})
        self.assertEqual(r["relations"]["r.bad"],"domain_error")
        self.assertEqual(r["relations"]["r.copy"],"blocked_upstream")
        self.assertEqual(r["relations"]["r.independent"],"computed")
        self.assertNotIn("i",r["values"]); self.assertNotIn("dependent",r["values"])
        self.assertEqual((r["values"]["independent"].lo,r["values"]["independent"].hi),(F(2),F(5)))

    def test_adapter_missing_loud_unsupported_no_output(self):
        r=run(identity(),{})
        self.assert_blocked(r,"load","copy","unsupported_adapter")

    def test_adapter_metadata_version_mismatch(self):
        s,p,b=identity()
        # Different B1 definition exact same shape, changed metadata / revision.
        d=base(); d["definitions"]["identity"]["revision"]=2
        ss,pp,_=mk(d)
        stale=standard_adapter(ss,"identity","identity")
        r=propagate(graph((s,p,b)),"normal",{"identity":stale})
        self.assert_blocked(r,"load","copy","adapter_mismatch")

    def test_adapter_metadata_same_revision_different_source_description(self):
        s,p,b=identity(); d=base()
        d["definitions"]["identity"]["description"]="Changed semantics at same revision"
        ss,pp,_=mk(d)
        stale=standard_adapter(ss,"identity","identity")
        r=propagate(graph((s,p,b)),"normal",{"identity":stale})
        self.assert_blocked(r,"load","copy","adapter_mismatch")

    def test_unknown_source_does_not_default_to_zero(self):
        r=run(unknown_and_independent(),ID)
        self.assertNotIn("unknown",r["values"])
        self.assert_blocked(r,"missing","r.unknown","blocked_upstream")
        self.assertEqual(r["relations"]["r.known"],"computed")
        self.assertEqual((r["values"]["out"].lo,r["values"]["out"].hi),(F(12),F(14)))

    def test_unknown_guard_not_executed(self):
        s,p,b=identity()
        b["relations"]["copy"]["guard"]={"by_scenario":{"normal":None},"source":assumption("g")}
        r=run((s,p,b),ID)
        self.assert_blocked(r,"load","copy","unknown_guard")
        self.assertNotIn("copy",r["order"])

    def test_definite_writer_with_unknown_competitor_not_committed(self):
        s,p,b=identity(both=True)
        relation(b,"alternate","identity",{"i":"backup","o":"load"},guard={"normal":None})
        r=run((s,p,b),ID)
        self.assert_blocked(r,"load","copy","ambiguous_writer")
        self.assertEqual(r["relations"]["alternate"],"unknown_guard")

    def test_inactive_guard_not_executed(self):
        s,p,b=identity()
        b["relations"]["copy"]["guard"]={"by_scenario":{"normal":False},"source":assumption("g")}
        r=run((s,p,b),ID)
        self.assertNotIn("load",r["values"]); self.assertEqual(r["relations"]["copy"],"inactive")
        self.assertNotIn("copy",r["order"])

    def test_cycle_classified_distinct_from_dependent(self):
        r=run(cycle_and_independent(),ID)
        self.assertEqual(r["relations"]["r.a"],"cycle")
        self.assertEqual(r["relations"]["r.b"],"cycle")
        self.assertEqual(r["cycles"],(("r.a","r.b"),))
        self.assertEqual(r["relations"]["r.downstream"],"blocked_upstream")
        self.assertEqual(r["relations"]["copy"],"computed")
        self.assertNotIn("a",r["values"]); self.assertNotIn("b",r["values"]); self.assertNotIn("downstream",r["values"])
        self.assertIn("load",r["values"])
        self.assertTrue(r["issues"])

    def test_self_cycle_distinguished(self):
        r=run(cycle_and_independent(self_cycle=True),ID)
        self.assertEqual(r["relations"]["r.a"],"cycle")
        self.assertEqual(r["relations"]["r.downstream"],"blocked_upstream")

    def test_custom_partial_output_never_committed(self):
        g=graph(convert())
        r=propagate(g,"normal",{"conversion":custom(g,lambda inp:{"pout":Interval(1,2)})})
        self.assert_blocked(r,"pout","r","adapter_error")
        self.assertNotIn("loss",r["values"])

    def test_custom_extra_output_never_committed(self):
        g=graph(convert())
        r=propagate(g,"normal",{"conversion":custom(g,lambda inp:{
            "pout":Interval(1,2),"loss":Interval(1,2),"extra":Interval(0,0)})})
        self.assert_blocked(r,"pout","r","adapter_error")
        self.assertNotIn("loss",r["values"]); self.assertNotIn("extra",r["values"])

    def test_custom_wrong_output_type_never_committed(self):
        g=graph(convert())
        r=propagate(g,"normal",{"conversion":custom(g,lambda inp:{
            "pout":Interval(1,2),"loss":(1,2)})})
        self.assert_blocked(r,"pout","r","adapter_error")
        self.assertNotIn("loss",r["values"])

    def test_custom_exception_never_committed(self):
        g=graph(convert())
        def explode(_):
            raise RuntimeError("fixture failure")
        r=propagate(g,"normal",{"conversion":custom(g,explode)})
        self.assert_blocked(r,"pout","r","adapter_error")
        self.assertNotIn("loss",r["values"])

    def test_missing_producer_remains_loud(self):
        s,p,b=identity(); b["relations"].clear()
        r=run((s,p,b),ID)
        self.assertNotIn("load",r["values"])
        self.assertIn("load",r["missing_outputs"])
        self.assertTrue(r["issues"])

class GeneratedCornerOracle(unittest.TestCase):
    def test_50_signed_products_and_50_quotients_independent_corner_oracle(self):
        """100 fixed-seed range variations, not 100 independently designed circuits."""
        rng=Random(3721)
        for _ in range(50):
            a=sorted(rng.sample(range(-13,14),2)); b=sorted(rng.sample(range(-13,14),2))
            corners=[F(x)*F(y) for x in a for y in b]
            with self.subTest(operation="product",a=a,b=b):
                r=single(pv(a,b,signed=True),"input_power","power_vi")
                self.assertEqual((r["values"]["p"].lo,r["values"]["p"].hi),(min(corners),max(corners)))
            den=sorted(rng.sample(range(1,14),2))
            if rng.choice([False,True]): den=sorted([-x for x in den])
            ratios=[F(x,y) for x in a for y in den]
            with self.subTest(operation="quotient",a=a,b=den):
                r=single(reverse(a,den,signed=True),"demand_reverse","reverse_pv")
                self.assertEqual((r["values"]["i"].lo,r["values"]["i"].hi),(min(ratios),max(ratios)))

class ProvenanceAndAdapterContract(unittest.TestCase):
    def test_source_provenance_distinction_and_qualification(self):
        r=run(source_chain(),SOURCE_CHAIN_ADAPTERS); p=r["provenance"]
        self.assertEqual(p["power.vin"]["source"],"quantity")
        self.assertEqual(p["power.vin"]["quantity_id"],"q.power.vin")
        self.assertEqual(p["power.vin"]["evidence"],"admitted_supplier_rating")
        self.assertEqual(p["power.abs"]["evidence"],"admitted_limited_evidence")
        self.assertEqual(p["power.limit"]["source"],"derived")
        self.assertEqual(p["power.limit"]["relation_id"],"r.recommended")
        self.assertEqual(p["power.limit"]["evidence"],"exploratory")
        self.assertEqual(p["driver.p"]["inputs"],{"v":"driver.demand","i":"motor.i"})
        self.assertEqual(p["driver.p"]["unit"],"W")
        self.assertEqual(p["driver.p"]["kind"],"absolute")
        self.assertEqual(r["qualification"],"not_evaluated")

    def test_wrong_definition_dimensions_rejected_at_registration(self):
        g=graph(identity())
        with self.assertRaises((ValueError,TypeError)):
            standard_adapter(g.registry,"identity","power_vi")

    def test_wrong_kind_for_thermal_delta_rejected_at_registration(self):
        d=base()
        template(d,"bad_temp",{"ambient":role("K","input"),"rise":role("K","input"),"hot":role("K","output")})
        s,_,_=mk(d)
        with self.assertRaises((ValueError,TypeError)):
            standard_adapter(s,"bad_temp","thermal_add")

    def test_wrong_kind_for_signed_output_rejected_at_registration(self):
        d=base()
        template(d,"bad_power",{"v":role("V","input",kind="signed"),"i":role("A","input",kind="signed"),"p":role("W","output")})
        s,_,_=mk(d)
        with self.assertRaises((ValueError,TypeError)):
            standard_adapter(s,"bad_power","power_vi")

    def test_absolute_magnitude_power_rejects_negative_domain(self):
        r=single(pv(v=("-2","3"),i=("1","5")),"input_power","power_vi")
        self.assertEqual(r["relations"]["r"],"domain_error")
        self.assertNotIn("p",r["values"])

    def test_invalid_absolute_temperature_output_not_published(self):
        r=single(thermal(ambient=("1","2"),rise=("-5","-3")),"thermal_delta","thermal_add")
        self.assertEqual(r["relations"]["r"],"domain_error")
        self.assertNotIn("hot",r["values"])

    def test_zero_fulcrum_ratio_rejected(self):
        r=single(lever(ratio=("0","0.5")),"fulcrum_custom","fulcrum")
        self.assertEqual(r["relations"]["r"],"domain_error")
        self.assertNotIn("out",r["values"])

    def test_intervals_exact_constructor_rejects_float_and_inverted(self):
        with self.assertRaises((ValueError,TypeError)):
            Interval(0.1,0.2)
        with self.assertRaises((ValueError,TypeError)):
            Interval(F(2),F(1))

    def test_black_box_off_the_shelf_module_without_pcb_model(self):
        fixture=abstract_module()
        # Confirm external interface-only and absence of inferred internal relations.
        self.assertEqual(set(fixture[1].data["ports"]),{"bat.pos","bat.neg","fuse.a","fuse.b",
                           "act.in","act.return","act.control"})
        self.assertEqual(set(fixture[2]["relations"]),{"module.power"})
        r=single(fixture,"input_power","power_vi")
        self.assertEqual((r["values"]["module.p"].lo,r["values"]["module.p"].hi),(F(30),F(65)))
        self.assertEqual(r["qualification"],"not_evaluated")
        self.assertEqual(r["order"],("module.power",))

    def test_registered_unresolved_estimate_does_not_publish_numeric_output(self):
        r=run(unresolved_estimate(),ID)
        self.assertNotIn("out",r["values"])
        self.assertEqual(r["relations"]["copy"],"blocked_upstream")
        self.assertIn("out",r["missing_outputs"])
        self.assertTrue(r["issues"])

    def test_unadmitted_source_with_numeric_bounds_does_not_publish(self):
        r=run(unadmitted_condition(),ID)
        self.assertNotIn("out",r["values"])
        self.assertNotIn("candidate",r["values"])
        self.assertEqual(r["relations"]["copy"],"blocked_upstream")
        self.assertIn("out",r["missing_outputs"])

    def test_factory_adapter_manifest_cannot_be_replaced(self):
        g=graph(identity())
        a=standard_adapter(g.registry,"identity","identity")
        with self.assertRaises(TypeError):
            replace(a,evaluate=lambda inputs:{"o":Interval(999,999)},source="",version=-1,domain="",oracle="")
        with self.assertRaises(TypeError):
            Adapter()
        r=propagate(g,"normal",{"identity":a})
        self.assertEqual((r["values"]["load"].lo,r["values"]["load"].hi),(F(12),F(14)))

    def test_custom_reviewed_artifact_pin_distinguishes_same_metadata(self):
        g=graph(convert())
        def model(_):
            return {"pout":Interval(1,2),"loss":Interval(3,4)}
        a=custom(g,model,fingerprint="a"*64)
        b=custom(g,model,fingerprint="b"*64)
        self.assertNotEqual(a.digest,b.digest)
        r1=propagate(g,"normal",{"conversion":a})
        r2=propagate(g,"normal",{"conversion":b})
        self.assertEqual(r1["values"],r2["values"])
        self.assertNotEqual(r1["provenance"]["pout"]["adapter_digest"],
                            r2["provenance"]["pout"]["adapter_digest"])
        self.assertEqual(r1["adapter_records"]["r"]["implementation_fingerprint"],"a"*64)
        self.assertEqual(r2["adapter_records"]["r"]["implementation_fingerprint"],"b"*64)

    def test_missing_explicit_artifact_pin_rejected(self):
        g=graph(convert())
        with self.assertRaises((TypeError,ValueError)):
            custom_adapter(g.registry,"conversion",source="fixture",domain="fixture",oracle="fixture",evaluate=lambda _:{})

    def test_invalid_explicit_artifact_pin_rejected(self):
        g=graph(convert())
        for wrong in ("", "a"*63, "z"*64,"A"*64,None):
            with self.subTest(pin=wrong):
                with self.assertRaises((TypeError,ValueError)):
                    custom(g,lambda _: {},fingerprint=wrong)

    def test_authentic_evaluation_module_external_supply_pair(self):
        fixture=evm_module_pair(); r=run(fixture,EVM_ADAPTERS)
        for value,(lo,hi) in EVM_EXPECTED.items():
            x=r["values"][value]
            self.assertEqual((x.lo,x.hi),(F(lo),F(hi)),value)
        # 1.7A continues/3.5A peak are source output ratings, not supplied loads.
        self.assertEqual(r["provenance"]["driver.continuous"]["quantity_id"],"q.drv.continuous")
        self.assertEqual(r["provenance"]["driver.peak"]["quantity_id"],"q.drv.peak")
        self.assertEqual(r["provenance"]["common.limit"]["inputs"],
                         {"limit_a":"driver.limit","limit_b":"buck.limit"})
        self.assertEqual(r["qualification"],"not_evaluated")
        self.assertEqual(r["missing_outputs"],())

    def test_admitted_source_with_unresolved_context_cannot_be_emitted(self):
        r=run(unresolved_admitted_context(),ID)
        self.assertNotIn("rating",r["values"])
        self.assertNotIn("out",r["values"])
        self.assertEqual(r["relations"]["r"],"blocked_upstream")
        self.assertIn("out",r["missing_outputs"])
        self.assertEqual(r["relations"]["r.independent"],"computed")
        self.assertEqual((r["values"]["independent.out"].lo,r["values"]["independent.out"].hi),(F(12),F(14)))
        self.assertIn("q.temperature",str(r["issues"]))
        self.assertEqual(r["provenance"]["rating"]["blocking_context_conditions"],("q.temperature",))

    def test_fact_linked_relation_context_blocks_even_if_numeric_inputs_present(self):
        s,p,b=unresolved_admitted_context()
        b["relations"]["r"]["bindings"]["i"]="independent"
        b["relations"]["r"]["source"]={"kind":"fact","id":"motor.vm"}
        del b["values"]["rating"]  # No unavailable leaf; missing evidence is relation-specific.
        r=run((s,p,b),ID)
        self.assertNotIn("out",r["values"])
        self.assertEqual(r["relations"]["r"],"blocked_context")
        self.assertIn("q.temperature",r["issues"]["relations"]["r"])
        self.assertEqual(r["relations"]["r.independent"],"computed")
        self.assertEqual((r["values"]["independent.out"].lo,r["values"]["independent.out"].hi),(F(12),F(14)))
