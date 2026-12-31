"""Overseer checks of cross-node correlation and conservative fallbacks."""
from collections.abc import Mapping
from fractions import Fraction as F
from itertools import product
from random import Random
import unittest

from b4_fixtures import (base, mk, q, role, template, leaf, derived, relation, graph,
    evm_module_pair, EVM_ADAPTERS, unresolved_admitted_context, unresolved_estimate)
from component_graph import ComponentGraph
from registry import RegistrySnapshot
from propagation import AffineForm, Interval, PropagationCache, propagate, standard_adapter, custom_adapter


def thaw(obj):
    if isinstance(obj, Mapping):
        return {k: thaw(v) for k, v in obj.items()}
    if isinstance(obj, tuple):
        return [thaw(v) for v in obj]
    return obj


def difference_template(d, kind="absolute"):
    template(d, "audit.diff", {"a": role("V", "input", kind=kind),
        "b": role("V", "input", kind=kind), "out": role("V", "output", kind="signed")})


def pair(mode):
    d = base(components=("source","load"))
    d["quantities"]["q.x"] = q("V", "2", "5", key="x")
    for cid in ("source","load"):
        d["components"][cid]["states"]["normal"]["quantity_ids"] = ["q.x"]
    difference_template(d)
    s,p,b = mk(d)
    leaf(b,"a","q.x",component="source")
    leaf(b,"b","q.x",component="source" if mode != "component" else "load")
    if mode == "semantic":
        b["values"]["a"]["semantic"]="capacity"
        b["values"]["b"]["semantic"]="demand"
    derived(b,"out",kind="signed")
    relation(b,"r","audit.diff",{"a":"a","b":"b","out":"out"})
    b["required_outputs"]["normal"]=["out"]
    return graph((s,p,b))


class Overseer(unittest.TestCase):
    def test_source_scope_same_or_independent(self):
        # One registry record, but separate component applications or
        # demand/capacity semantics do not prove shared realization.
        for mode, expected in [("same",(0,0)),("component",(-3,3)),("semantic",(-3,3))]:
            with self.subTest(mode=mode):
                g=pair(mode)
                a={"audit.diff":standard_adapter(g.registry,"audit.diff","difference")}
                self.assertEqual(propagate(g,"normal",a,uncertainty="affine")["values"]["out"],Interval(*expected))

    def test_authentic_module_shared_bus_differential_through_distinct_relations(self):
        s,p,b=evm_module_pair()
        d=thaw(s.data); difference_template(d)
        s2=RegistrySnapshot.from_data(d)
        pc=thaw(p.data); pc["registry_digest"]=s2.digest
        p2=ComponentGraph.from_data(s2,pc)
        b["registry_digest"]=s2.digest; b["component_graph_digest"]=p2.digest
        derived(b,"audit.differential",kind="signed")
        relation(b,"audit.diff","audit.diff",{"a":"driver.input.v","b":"buck.input.v","out":"audit.differential"})
        b["required_outputs"]["normal"].append("audit.differential")
        g=graph((s2,p2,b))
        a={k:standard_adapter(g.registry,k,op,roles) for k,(op,roles) in EVM_ADAPTERS.items()}
        a["audit.diff"]=standard_adapter(g.registry,"audit.diff","difference")
        cold=propagate(g,"normal",a)
        affine=propagate(g,"normal",a,uncertainty="affine")
        self.assertEqual(cold["values"]["audit.differential"],Interval(-6,6))
        self.assertEqual(affine["values"]["audit.differential"],Interval(0,0))
        self.assertEqual(affine["values"]["common.limit"],Interval(8,28))
        self.assertEqual(affine["qualification"],"not_evaluated")
        self.assertEqual(affine,propagate(g,"normal",dict(reversed(list(a.items()))),uncertainty="affine",cache=PropagationCache()))

    def test_affine_evidence_blocking_same_as_interval(self):
        for fixture, absent in [(unresolved_estimate(),"estimate"),(unresolved_admitted_context(),"rating")]:
            g=graph(fixture)
            a={"identity":standard_adapter(g.registry,"identity","identity")}
            cold=propagate(g,"normal",a)
            affine=propagate(g,"normal",a,uncertainty="affine")
            self.assertNotIn(absent,affine["values"])
            for field in ("issues","relations","missing_outputs","provenance"):
                self.assertEqual(cold[field],affine[field])

    def test_symbol_budget_fallback_encloses_independent_sum(self):
        # 33 independent variables range over [0,2].
        forms=[AffineForm._build(Interval(0,2),F(1),{("symbol",str(i)):F(1)},F(0)) for i in range(33)]
        total=AffineForm(Interval(0,0))
        for item in forms: total=total+item
        self.assertEqual(total.interval,Interval(0,66))
        self.assertEqual(total._terms,())
        # No identity may be manufactured from equal numeric fallback intervals.
        self.assertEqual((total-AffineForm(Interval(0,66))).interval,Interval(-66,66))

    def test_independent_polynomial_rational_grid_falsification(self):
        # 256 nested polynomials, exact values at 25 joint points each.
        # Falsification, not proof of enclosure over the continuous domain.
        rng=Random(4202)
        for n in range(256):
            xl=rng.randint(-6,2); xh=xl+rng.randint(1,7)
            yl=rng.randint(-6,2); yh=yl+rng.randint(1,7)
            a,b,c=[rng.randint(-4,4) for _ in range(3)]
            x=AffineForm._build(Interval(xl,xh),F(xl+xh,2),{("x",):F(xh-xl,2)},F(0))
            y=AffineForm._build(Interval(yl,yh),F(yl+yh,2),{("y",):F(yh-yl,2)},F(0))
            point=lambda v: Interval(v,v)
            actual=(x*y+point(a)*x)*(x-y+point(b))+point(c)*y
            for i,j in product(range(5),repeat=2):
                xv=F(xl)+F(xh-xl,4)*i; yv=F(yl)+F(yh-yl,4)*j
                truth=(xv*yv+a*xv)*(xv-yv+b)+c*yv
                self.assertLessEqual(actual.lo,truth,(n,i,j))
                self.assertGreaterEqual(actual.hi,truth,(n,i,j))

    def test_legacy_custom_adapter_cannot_invent_correlation(self):
        g=pair("same")
        adapter=custom_adapter(g.registry,"audit.diff",source="fixture",domain="fixture",oracle="independent difference",
            evaluate=lambda inputs: {"out":inputs["a"]-inputs["b"]},implementation_fingerprint="e"*64)
        self.assertEqual(propagate(g,"normal",{"audit.diff":adapter},uncertainty="affine")["values"]["out"],Interval(-3,3))

    def test_guard_transition_rechecks_after_warm_interval(self):
        d=base(); d["quantities"]["q.x"]=q("V","2","5",key="x"); difference_template(d)
        s,p,b=mk(d); leaf(b,"x","q.x"); derived(b,"out",kind="signed")
        relation(b,"r","audit.diff",{"a":"x","b":"x","out":"out"})
        b["required_outputs"]["normal"]=["out"]
        cache=PropagationCache()
        for guard in (True,None,False,True):
            relation(b,"r","audit.diff",{"a":"x","b":"x","out":"out"},guard={"normal":guard})
            g=graph((s,p,b))
            a={"audit.diff":standard_adapter(g.registry,"audit.diff","difference")}
            propagate(g,"normal",a,cache=cache)
            result=propagate(g,"normal",a,cache=cache,uncertainty="affine")
            self.assertEqual(result,propagate(g,"normal",a,uncertainty="affine"))
            if guard is True: self.assertEqual(result["values"]["out"],Interval(0,0))
            else: self.assertNotIn("out",result["values"])


if __name__=="__main__":
    unittest.main()
