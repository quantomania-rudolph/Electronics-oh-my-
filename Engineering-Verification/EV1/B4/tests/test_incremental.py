"""Independent B4.2 numerical memo parity, not graph-incremental or hardware validation.

Literal expected bounds and statuses come from fixture arithmetic/logic, not memo.
Cold report equality is a second oracle covering every public semantic report field,
including provenance, graph identities, coverage and issues. The cache is in-process
and bounded; no study here measures wall-clock speedup.
"""
from fractions import Fraction as F
from random import Random
import unittest

from b4_fixtures import (
    graph, pv, reverse, convert, thermal, intersection, lever, abstract_module,
    source_chain, SOURCE_CHAIN_ADAPTERS, SOURCE_CHAIN_EXPECTED, EVM_ADAPTERS,
    EVM_EXPECTED, evm_module_pair, identity, cycle_and_independent,
    one_relation, base, mk, leaf, derived, relation, q, assumption,
    unresolved_estimate, unadmitted_condition, unresolved_admitted_context, role,
)
from b2_fixtures import rebind
from propagation import Interval, PropagationCache, propagate, standard_adapter, custom_adapter

ID = {"identity": ("identity", None)}
POWER = {"input_power": ("power_vi", None)}
REVERSE = {"demand_reverse": ("reverse_pv", None)}
CONVERTER = {"conversion": ("converter", None)}
INTERSECTION = {"constraint_intersection": ("intersection", {"a":"limit_a","b":"limit_b","out":"allowed"})}


def registered(g, specs):
    return {name: standard_adapter(g.registry, name, op, roles=roles)
            for name, (op, roles) in specs.items()}


def context_fixture(*, condition="temperature", pending=False, linked=False):
    """Fresh independent snapshot. Actual manufacturer rating unchanged;
    condition, independent estimate and review admissions are synthetic."""
    d = base(real=True)
    d["quantities"]["q."+condition] = q("K","250","320",key=condition)
    if pending:
        d["information_requests"]["req.temperature"] = dict(
            question="Need actual ambient range",owner="fixture.author",
            severity="critical",status="sent",quantity_ids=["q."+condition],
            blocked_ids=["motor"], dedupe_key="temperature.fixture",component_id="motor")
        d["quantities"]["q."+condition]["availability"] = dict(
            state="request_sent_pending", rationale="Fixture provisional estimate only",
            request_id="req.temperature")
    d["scenarios"]["normal"]["condition_ids"] = ["q."+condition]
    d["quantities"]["q.independent"] = q("V","12","14",key="independent")
    rebind(d)
    s,p,b = mk(d,real=True)
    leaf(b,"independent","q.independent")
    derived(b,"independent.out")
    relation(b,"r.independent","identity",{"i":"independent","o":"independent.out"})
    if not linked:
        leaf(b,"rating","q.motor.vm",component="motor")
    derived(b,"out",component="motor")
    relation(b,"r","identity",{"i":"independent" if linked else "rating","o":"out"},
             scope="motor",source={"kind":"fact","id":"motor.vm"} if linked else None)
    b["required_outputs"]["normal"] = ["out","independent.out"]
    return s,p,b


def model_fixture(name="model.a", pending=False):
    """Synthetic software artifact identity test, not an actual simulated result."""
    d=base()
    d["documents"][name] = dict(evidence_type="software_output",
        identity="Synthetic fixture model",revision="fixture.1",sha256="a"*64,
        origin="fixture-only; no file",language="en",limitations="Authored data, not measured",
        model_context=dict(software="fixture",version="1",input_sha256="b"*64,scenario_id="normal"))
    d["quantities"]["q.in"]=q("V","12","14",key="in",
        source=dict(type="model",id=name,rationale="Illustrative model output."))
    if pending:
        d["quantities"]["q.condition"]=q("K","250","320",key="condition")
        d["information_requests"]["req.condition"] = dict(
            question="Need actual ambient range",owner="fixture.author",severity="critical",
            status="sent",quantity_ids=["q.condition"],blocked_ids=["load"],
            dedupe_key="condition.fixture",component_id="load")
        d["quantities"]["q.condition"]["availability"]=dict(
            state="request_sent_pending",rationale="Fixture estimate",request_id="req.condition")
        d["scenarios"]["normal"]["condition_ids"]=["q.condition"]
    s,p,b=mk(d)
    leaf(b,"source","q.in"); derived(b,"load")
    relation(b,"copy","identity",{"i":"source","o":"load"})
    b["required_outputs"]["normal"]=["load"]
    return s,p,b


def identity_revision(revision):
    d=base(); d["definitions"]["identity"]["revision"]=revision
    d["quantities"]["q.in"]=q("V","12","14",key="in")
    s,p,b=mk(d)
    leaf(b,"source","q.in"); derived(b,"load")
    relation(b,"copy","identity",{"i":"source","o":"load"},revision=revision)
    b["required_outputs"]["normal"]=["load"]
    return s,p,b


class IncrementalParity(unittest.TestCase):
    def parity(self, fixture, specs, cache, scenario="normal"):
        g=graph(fixture); adapters=registered(g,specs)
        warm=propagate(g,scenario,adapters,cache=cache)
        cold=propagate(g,scenario,adapters)
        self.assertEqual(warm,cold)
        self.assertEqual(warm["qualification"],"not_evaluated")
        return warm

    def bounds(self,r,vid,lo,hi):
        v=r["values"][vid]
        self.assertEqual((v.lo,v.hi),(F(lo),F(hi)),vid)

    def counts(self,cache,*,hits,misses,entries,evictions=0):
        s=cache.stats()
        self.assertEqual({k:s[k] for k in ("hits","misses","entries","evictions")},
                         dict(hits=hits,misses=misses,entries=entries,evictions=evictions))

    def test_exact_repeat_standard_hit(self):
        c=PropagationCache(max_entries=8)
        self.bounds(self.parity(pv(),POWER,c),"p",24,45)
        self.counts(c,hits=0,misses=1,entries=1)
        self.bounds(self.parity(pv(),POWER,c),"p",24,45)
        self.counts(c,hits=1,misses=1,entries=1)

    def test_changed_numeric_inputs_and_return_to_old_snapshot(self):
        c=PropagationCache(max_entries=8)
        first=self.parity(pv(),POWER,c)
        second=self.parity(pv(("20","24")),POWER,c)
        self.assertNotEqual(first["registry_digest"],second["registry_digest"])
        self.bounds(first,"p",24,45)
        self.bounds(second,"p",40,72)
        self.counts(c,hits=0,misses=2,entries=2)
        self.assertEqual(self.parity(pv(),POWER,c),first)
        self.counts(c,hits=1,misses=2,entries=2)

    def test_actual_source_context_identity_change_and_pending(self):
        c=PropagationCache()
        one=self.parity(context_fixture(),ID,c)
        self.bounds(one,"out","4.5",37)
        self.assertEqual(one["provenance"]["rating"]["context_conditions"],("q.temperature",))
        two=self.parity(context_fixture(condition="ambient"),ID,c)
        self.bounds(two,"out","4.5",37)
        self.assertEqual(two["provenance"]["rating"]["context_conditions"],("q.ambient",))
        self.assertNotEqual(one["registry_digest"],two["registry_digest"])
        # Identical pure arithmetic may be reused, but unavailable condition blocks
        # rating and related output BEFORE lookup while independent path computes.
        before=c.stats()
        pending=self.parity(context_fixture(condition="ambient",pending=True),ID,c)
        self.assertNotIn("out",pending["values"]); self.assertNotIn("rating",pending["values"])
        self.assertEqual(pending["relations"]["r"],"blocked_upstream")
        self.assertEqual(pending["provenance"]["rating"]["blocking_context_conditions"],("q.ambient",))
        self.bounds(pending,"independent.out",12,14)
        self.assertEqual(c.stats()["hits"]-before["hits"],1)
        self.assertEqual(c.stats()["misses"],before["misses"])
        self.assertEqual(self.parity(context_fixture(condition="ambient"),ID,c),two)

    def test_fact_linked_relation_rechecks_context_even_when_numeric_values_identical(self):
        c=PropagationCache()
        good=self.parity(context_fixture(linked=True),ID,c)
        self.bounds(good,"out",12,14); self.bounds(good,"independent.out",12,14)
        before=c.stats()
        pending=self.parity(context_fixture(linked=True,pending=True),ID,c)
        self.assertNotIn("out",pending["values"])
        self.assertEqual(pending["relations"]["r"],"blocked_context")
        self.assertIn("q.temperature",pending["issues"]["relations"]["r"])
        self.bounds(pending,"independent.out",12,14)
        self.assertEqual(c.stats()["hits"]-before["hits"],1)
        self.assertEqual(c.stats()["misses"],before["misses"])

    def test_same_numeric_model_output_new_artifact_and_pending_condition(self):
        c=PropagationCache()
        one=self.parity(model_fixture("model.a"),ID,c)
        two=self.parity(model_fixture("model.b"),ID,c)
        self.bounds(one,"load",12,14); self.bounds(two,"load",12,14)
        self.assertNotEqual(one["registry_digest"],two["registry_digest"])
        self.assertEqual(one["provenance"]["source"]["source_reference"]["id"],"model.a")
        self.assertEqual(two["provenance"]["source"]["source_reference"]["id"],"model.b")
        self.counts(c,hits=1,misses=1,entries=1)
        pending=self.parity(model_fixture("model.b",pending=True),ID,c)
        self.assertNotIn("source",pending["values"]); self.assertNotIn("load",pending["values"])
        self.assertEqual(pending["relations"]["copy"],"blocked_upstream")
        self.assertEqual(pending["provenance"]["source"]["blocking_context_conditions"],("q.condition",))
        self.counts(c,hits=1,misses=1,entries=1)

    def test_guard_true_unknown_false_true_never_uses_stale_output(self):
        c=PropagationCache()
        for guard,status in ((True,"computed"),(None,"unknown_guard"),(False,"inactive"),(True,"computed")):
            s,p,b=identity()
            b["relations"]["copy"]["guard"]={"by_scenario":{"normal":guard},"source":assumption("selector")}
            result=self.parity((s,p,b),ID,c)
            self.assertEqual(result["relations"]["copy"],status)
            if guard is True: self.bounds(result,"load",12,14)
            else: self.assertNotIn("load",result["values"])
        self.counts(c,hits=1,misses=1,entries=1)

    def test_added_unknown_competitor_blocks_previous_cached_writer(self):
        c=PropagationCache()
        self.bounds(self.parity(identity(both=True),ID,c),"load",12,14)
        s,p,b=identity(both=True)
        relation(b,"alternate","identity",{"i":"backup","o":"load"},guard={"normal":None})
        r=self.parity((s,p,b),ID,c)
        self.assertEqual(r["relations"]["copy"],"ambiguous_writer")
        self.assertEqual(r["relations"]["alternate"],"unknown_guard")
        self.assertNotIn("load",r["values"])
        self.counts(c,hits=0,misses=1,entries=1)

    def test_removed_writer_and_new_applicable_writer(self):
        c=PropagationCache()
        self.bounds(self.parity(identity(both=True),ID,c),"load",12,14)
        s,p,b=identity(both=True); b["relations"].clear()
        r=self.parity((s,p,b),ID,c)
        self.assertIn("load",r["missing_outputs"]); self.assertNotIn("load",r["values"])
        self.counts(c,hits=0,misses=1,entries=1)
        relation(b,"alternate","identity",{"i":"backup","o":"load"},guard={"normal":True})
        r=self.parity((s,p,b),ID,c)
        self.bounds(r,"load",4,5)
        self.assertEqual(r["provenance"]["load"]["relation_id"],"alternate")
        self.counts(c,hits=0,misses=2,entries=2)

    def test_independent_branch_still_computes_after_cycle_change(self):
        c=PropagationCache()
        self.bounds(self.parity(identity(),ID,c),"load",12,14)
        r=self.parity(cycle_and_independent(),ID,c)
        self.assertEqual(r["cycles"],(("r.a","r.b"),))
        self.assertEqual(r["relations"]["r.downstream"],"blocked_upstream")
        self.bounds(r,"load",12,14)
        for name in ("a","b","downstream"): self.assertNotIn(name,r["values"])
        self.counts(c,hits=1,misses=1,entries=1)

    def test_stale_adapter_and_revision_changed_numeric_identity(self):
        c=PropagationCache()
        g1=graph(identity_revision(1)); a1=registered(g1,ID)
        self.bounds(self.parity(identity_revision(1),ID,c),"load",12,14)
        g2=graph(identity_revision(2))
        stale=propagate(g2,"normal",a1,cache=c)
        self.assertEqual(stale,propagate(g2,"normal",a1))
        self.assertEqual(stale["relations"]["copy"],"adapter_mismatch")
        self.assertNotIn("load",stale["values"])
        self.counts(c,hits=0,misses=1,entries=1)
        r=self.parity(identity_revision(2),ID,c)
        self.bounds(r,"load",12,14)
        self.assertEqual(r["adapter_records"]["copy"]["definition_revision"],2)
        self.counts(c,hits=0,misses=2,entries=2)

    def test_role_mapping_change_distinguishes_identical_inputs(self):
        c=PropagationCache(); normal=self.parity(convert(),CONVERTER,c)
        swapped={"conversion":("converter",{"pin":"pin","eta":"eta","pout":"loss","loss":"pout"})}
        altered=self.parity(convert(),swapped,c)
        self.bounds(normal,"pout",8,18); self.bounds(normal,"loss",1,4)
        self.bounds(altered,"pout",1,4); self.bounds(altered,"loss",8,18)
        self.assertNotEqual(normal["adapter_records"]["r"]["digest"],altered["adapter_records"]["r"]["digest"])
        self.counts(c,hits=0,misses=2,entries=2)
        self.assertEqual(self.parity(convert(),CONVERTER,c),normal)

    def test_custom_callable_never_cached_even_with_same_fingerprint(self):
        c=PropagationCache(); g=graph(convert()); calls=[]
        def evaluator(_):
            calls.append(1)
            return {"pout":Interval(2,3),"loss":Interval(4,5)}
        adapter=custom_adapter(g.registry,"conversion",source="fixture",domain="fixture",oracle="literal",
                               evaluate=evaluator,implementation_fingerprint="a"*64)
        for _ in range(2):
            r=propagate(g,"normal",{"conversion":adapter},cache=c)
            self.assertEqual(r,propagate(g,"normal",{"conversion":adapter}))
            self.bounds(r,"pout",2,3); self.bounds(r,"loss",4,5)
        self.assertEqual(len(calls),4)
        self.counts(c,hits=0,misses=0,entries=0)

    def test_standard_failure_never_cached_or_partial_multioutput(self):
        c=PropagationCache()
        good=self.parity(convert(),CONVERTER,c)
        self.bounds(good,"pout",8,18)
        for _ in range(2):
            bad=self.parity(convert(eta=("0.9","1.01")),CONVERTER,c)
            self.assertEqual(bad["relations"]["r"],"domain_error")
            self.assertNotIn("pout",bad["values"]); self.assertNotIn("loss",bad["values"])
        self.counts(c,hits=0,misses=3,entries=1)
        self.assertEqual(self.parity(convert(),CONVERTER,c),good)
        self.counts(c,hits=1,misses=3,entries=1)

    def test_custom_partial_transaction_never_cached(self):
        c=PropagationCache(); g=graph(convert()); calls=[]
        def partial(_):
            calls.append(1)
            return {"pout":Interval(2,3)}
        a=custom_adapter(g.registry,"conversion",source="fixture",domain="fixture",oracle="literal",
                         evaluate=partial,implementation_fingerprint="a"*64)
        for _ in range(2):
            r=propagate(g,"normal",{"conversion":a},cache=c)
            self.assertEqual(r,propagate(g,"normal",{"conversion":a}))
            self.assertEqual(r["relations"]["r"],"adapter_error")
            self.assertNotIn("pout",r["values"]); self.assertNotIn("loss",r["values"])
        self.assertEqual(len(calls),4)
        self.counts(c,hits=0,misses=0,entries=0)

    def test_eviction_bounded_lru_and_clear(self):
        c=PropagationCache(max_entries=2)
        a=pv(("1","1")); b=pv(("2","2")); d=pv(("3","3"))
        self.bounds(self.parity(a,POWER,c),"p",2,3)
        self.bounds(self.parity(b,POWER,c),"p",4,6)
        self.parity(a,POWER,c) # a newest, b oldest
        self.parity(d,POWER,c) # evict b
        self.counts(c,hits=1,misses=3,entries=2,evictions=1)
        self.parity(a,POWER,c) # a still resident
        self.parity(b,POWER,c) # b recomputed, d evicted
        self.counts(c,hits=2,misses=4,entries=2,evictions=2)
        self.assertEqual(c.stats()["max_entries"],2)
        c.clear()
        self.counts(c,hits=0,misses=0,entries=0)
        self.bounds(self.parity(a,POWER,c),"p",2,3)
        self.counts(c,hits=0,misses=1,entries=1)

    def test_report_mutations_do_not_poison_numerical_memo_or_fresh_provenance(self):
        c=PropagationCache()
        r=self.parity(convert(),CONVERTER,c)
        r["values"]["pout"]=Interval(999,999)
        r["provenance"]["loss"]["inputs"].clear()
        r["adapter_records"]["r"]["manifest"].clear()
        r["relations"]["r"]="inactive"
        fresh=self.parity(convert(),CONVERTER,c)
        self.bounds(fresh,"pout",8,18); self.bounds(fresh,"loss",1,4)
        self.assertEqual(fresh["provenance"]["loss"]["inputs"],{"pin":"pin","eta":"eta"})
        self.assertEqual(fresh["relations"]["r"],"computed")
        self.counts(c,hits=1,misses=1,entries=1)

    def test_source_backed_chain_and_module_pair_all_report_fields(self):
        c=PropagationCache(max_entries=64)
        for fixture,specs,expected in ((source_chain,SOURCE_CHAIN_ADAPTERS,SOURCE_CHAIN_EXPECTED),
                                      (evm_module_pair,EVM_ADAPTERS,EVM_EXPECTED)):
            r=self.parity(fixture(),specs,c)
            for value,(lo,hi) in expected.items(): self.bounds(r,value,lo,hi)
            before=c.stats()
            self.assertEqual(self.parity(fixture(),specs,c),r)
            self.assertGreater(c.stats()["hits"],before["hits"])
            self.assertEqual(c.stats()["misses"],before["misses"])

    def test_all_remaining_standard_presets_and_unavailable_paths(self):
        c=PropagationCache()
        cases=((reverse(),REVERSE,"i",4,9),
               (thermal(),{"thermal_delta":("thermal_add",None)},"hot",291,311),
               (intersection(),INTERSECTION,"out","4.5",28),
               (lever(),{"fulcrum_custom":("fulcrum",None)},"out",40,70),
               (abstract_module(),POWER,"module.p",30,65))
        for fixture,specs,out,lo,hi in cases:
            self.bounds(self.parity(fixture,specs,c),out,lo,hi)
            self.bounds(self.parity(fixture,specs,c),out,lo,hi)
        self.counts(c,hits=5,misses=5,entries=5)
        for fixture in (unresolved_estimate(),unadmitted_condition()):
            r=self.parity(fixture,ID,c)
            self.assertNotIn("out",r["values"])
        self.counts(c,hits=5,misses=5,entries=5)

    def test_admitted_fact_same_numeric_bounds_then_unadmitted(self):
        c=PropagationCache()
        d=base(real=True)
        d["scenarios"]["normal"]["condition_ids"]=["q.motor.vm"]
        rebind(d)
        s,p,b=mk(d,real=True)
        leaf(b,"candidate","q.motor.vm"); derived(b,"out")
        relation(b,"copy","identity",{"i":"candidate","o":"out"})
        b["required_outputs"]["normal"]=["out"]
        good=self.parity((s,p,b),ID,c)
        self.bounds(good,"out","4.5",37)
        self.assertEqual(good["provenance"]["candidate"]["evidence"],"admitted_supplier_rating")
        self.counts(c,hits=0,misses=1,entries=1)
        rejected=self.parity(unadmitted_condition(),ID,c)
        self.assertNotEqual(rejected["registry_digest"],good["registry_digest"])
        self.assertEqual(rejected["provenance"]["candidate"]["evidence"],"unadmitted")
        self.assertEqual(rejected["relations"]["copy"],"blocked_upstream")
        self.assertNotIn("candidate",rejected["values"]); self.assertNotIn("out",rejected["values"])
        self.counts(c,hits=0,misses=1,entries=1)
        self.assertEqual(self.parity((s,p,b),ID,c),good)

    def test_scenario_switch_rechecks_guard_and_report_identity(self):
        c=PropagationCache()
        s,p,b=identity(modes=("normal","standby"))
        b["relations"]["copy"]["guard"]={"by_scenario":{"normal":True,"standby":False},
                                           "source":assumption("mode.selector")}
        active=self.parity((s,p,b),ID,c)
        standby=self.parity((s,p,b),ID,c,scenario="standby")
        self.assertEqual(standby["scenario"],"standby")
        self.assertEqual(standby["relations"]["copy"],"inactive")
        self.assertNotIn("load",standby["values"])
        self.bounds(active,"load",12,14)
        self.counts(c,hits=0,misses=1,entries=1)
        self.assertEqual(self.parity((s,p,b),ID,c),active)

    def test_custom_replaces_warm_standard_and_restores_standard(self):
        c=PropagationCache()
        std=self.parity(convert(),CONVERTER,c)
        g=graph(convert())
        custom=custom_adapter(g.registry,"conversion",source="fixture",domain="fixture",oracle="literal",
            evaluate=lambda _:{"pout":Interval(2,3),"loss":Interval(4,5)},implementation_fingerprint="a"*64)
        warm=propagate(g,"normal",{"conversion":custom},cache=c)
        self.assertEqual(warm,propagate(g,"normal",{"conversion":custom}))
        self.bounds(warm,"pout",2,3); self.bounds(warm,"loss",4,5)
        self.counts(c,hits=0,misses=1,entries=1)
        self.assertEqual(self.parity(convert(),CONVERTER,c),std)
        self.counts(c,hits=1,misses=1,entries=1)

    def test_role_count_ceiling_cold_fallback_not_failure(self):
        c=PropagationCache()
        for count in (127,128):
            names=["i"+str(n) for n in range(count)]
            roles={name:role("A","input") for name in names}
            roles["total"]=role("A","output")
            vals=[(name,"A","1","2","absolute") for name in names]
            bindings={name:name for name in (*names,"total")}
            fixture=one_relation("many",vals,[("total","A","absolute")],bindings,definition_roles=roles)
            adapter={"many":("current_sum",{name:name for name in (*names,"total")})}
            for _ in range(2):
                r=self.parity(fixture,adapter,c)
                self.bounds(r,"total",count,2*count)
        # 127 inputs + 1 output exactly fits. 128 + 1 runs cold, no lookup.
        self.counts(c,hits=1,misses=1,entries=1)

    def test_invalid_cache_bound_and_wrong_cache_handle_rejected(self):
        for value in (0,-1,4097,True,1.5,None):
            with self.subTest(bound=value):
                with self.assertRaises((TypeError,ValueError)): PropagationCache(max_entries=value)
        g=graph(pv())
        with self.assertRaises((TypeError,ValueError)):
            propagate(g,"normal",registered(g,POWER),cache={})

    def test_generated_signed_product_parity_with_independent_corner_oracle(self):
        c=PropagationCache(max_entries=12)
        rng=Random(8723)
        for n in range(32):
            v=sorted(rng.sample(range(-10,11),2)); i=sorted(rng.sample(range(-10,11),2))
            corners=[F(x*y) for x in v for y in i]
            for _ in range(2):
                with self.subTest(case=n,v=v,i=i):
                    self.bounds(self.parity(pv(v,i,signed=True),POWER,c),"p",min(corners),max(corners))
            self.assertLessEqual(c.stats()["entries"],12)
        self.assertGreaterEqual(c.stats()["hits"],32)


if __name__ == "__main__":
    unittest.main()
