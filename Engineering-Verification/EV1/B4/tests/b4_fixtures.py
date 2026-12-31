"""Independent B4 numerical oracle inputs and expected values, not solver code.

Authentic source records are reused from B1/B2/B3: DRV8876PWPR SLVSDS7B
§6.3 p4 VM 4.5–37 V and peak current 0–3.5 A (conditional, not continuous);
TPS54302DDCR SLVSDG6C §5.3 p4 recommended 4.5–28 V versus §5.1
-0.3–30 V stress-only; ADS1115IDGSR SBAS444E §5.3 p4 supply 2–5.5 V.
B3 independently rechecked exact original PDF SHA-256 and rows. All loads,
batteries, efficiencies, fuses, branch wiring, control states and modeled
values below are authored synthetic inputs, not qualified working designs.

Expected bounds are written with exact Fraction literals. Endpoint oracle
for generated product/quotient uses independently enumerated corner points.
No propagation or interval implementation imports here.
"""
from fractions import Fraction as F
from copy import deepcopy
from b3_fixtures import base, mk, role, template, leaf, derived, relation, assumption, source_chain, identity, q, add_request
from dependency_graph import DependencyGraph

# Hand arithmetic for B3 source-backed example:
# 24*2=48, 24*.4=9.6, 9.6*.85=8.16, 9.6*.15=1.44,
# 2+.4=2.4, 12/24=.5. Rating upper/lower copied, not used as demand.
SOURCE_CHAIN_EXPECTED = {
    "driver.demand":("24","24"), "converter.demand":("24","24"),
    "driver.p":("48","48"), "converter.p":("9.6","9.6"),
    "converter.out.p":("8.16","8.16"), "converter.loss":("1.44","1.44"),
    "rail.i":("2.4","2.4"), "logic.demand":("3.3","3.3"), "reverse.i":("0.5","0.5"),
    "power.limit":("4.5","28"), "power.stress":("-0.3","30"),
    "motor.vm":("4.5","37"), "motor.peak":("0","3.5"),
    "embedded.vdd":("2","5.5"),
}
SOURCE_CHAIN_ADAPTERS = {
    "identity":("identity",None),
    "input_power":("power_vi",None),
    "conversion":("converter",None),
    "current_sum":("current_sum",{"a":"motor","b":"logic","total":"total"}),
    "demand_reverse":("reverse_pv",None),
    "stress_copy":("identity",None),
}
# Kahn with global stable lexicographic heap:
SOURCE_CHAIN_ORDER=("r.aggregate","r.alloc_converter","r.alloc_driver",
 "r.converter_input","r.convert","r.input_power","r.logic","r.recommended","r.reverse","r.stress")

def graph(fixture):
    return DependencyGraph.from_data(*fixture)

def one_relation(definition, values, outputs, bindings, *, revision=1, r_id="r", **kwargs):
    """values entries (id,unit,lo,hi,kind); outputs (id,unit,kind)."""
    d=base()
    if "definition_roles" in kwargs:
        template(d,definition,kwargs.pop("definition_roles"),revision=revision)
    for name,unit,lo,hi,kind in values:
        d["quantities"]["q."+name]=q(unit,str(lo),str(hi),kind=kind,key=name)
    s,p,b=mk(d)
    for name,unit,*_,kind in values:
        leaf(b,name,"q."+name,unit,kind)
    for name,unit,kind in outputs:
        derived(b,name,unit,kind)
    relation(b,r_id,definition,bindings,revision=revision,**kwargs)
    b["required_outputs"]["normal"]=[x[0] for x in outputs]
    return s,p,b

def pv(v=("12","15"), i=("2","3"), *, signed=False):
    kind="signed" if signed else "absolute"
    roles={"v":role("V","input",kind=kind),"i":role("A","input",kind=kind),"p":role("W","output",kind=kind)}
    return one_relation("input_power",[("v","V",*v,kind),("i","A",*i,kind)],
                         [("p","W",kind)],{"v":"v","i":"i","p":"p"},definition_roles=roles)

def reverse(p=("12","18"),v=("2","3"), *, signed=False):
    kind="signed" if signed else "absolute"
    roles={"p":role("W","input",kind=kind),"v":role("V","input",kind=kind),"i":role("A","output",kind=kind)}
    return one_relation("demand_reverse",[("pin","W",*p,kind),("v","V",*v,kind)],
                         [("i","A",kind)],{"p":"pin","v":"v","i":"i"},definition_roles=roles)

def convert(pin=("10","20"), eta=("0.8","0.9")):
    return one_relation("conversion",[("pin","W",*pin,"absolute"),("eta","1",*eta,"absolute")],
                        [("pout","W","absolute"),("loss","W","absolute")],
                        {"pin":"pin","eta":"eta","pout":"pout","loss":"loss"})

def thermal(ambient=("293","303"),rise=("-2","8")):
    return one_relation("thermal_delta",[("ambient","K",*ambient,"absolute"),("rise","K",*rise,"delta")],
                        [("hot","K","absolute")],{"ambient":"ambient","rise":"rise","hot":"hot"})

def intersection(a=("4.5","37"),b=("4.5","28")):
    return one_relation("constraint_intersection",[("a","V",*a,"absolute"),("b","V",*b,"absolute")],
                        [("out","V","absolute")],{"limit_a":"a","limit_b":"b","allowed":"out"})

def lever(force=("100","140"),ratio=("0.4","0.5")):
    return one_relation("fulcrum_custom",[("force","N",*force,"absolute"),("ratio","1",*ratio,"absolute")],
                        [("out","N","absolute")],{"force":"force","ratio":"ratio","out":"out"},revision=7)

def blocked_and_independent():
    # r.bad denominator includes zero, r.copy depends on it, r.independent has known source.
    # This is independent of electrical topology; domains are part of explicit relation semantics.
    # Build with own identity in amperes; define before pinning B1.
    d=base(); d["quantities"]["q.p"]=q("W","12","18",key="p")
    d["quantities"]["q.v"]=q("V","0","3",key="v"); d["quantities"]["q.ind"]=q("A","2","5",key="ind")
    template(d,"id_current",{"i":role("A","input"),"o":role("A","output")})
    s,p,b=mk(d)
    leaf(b,"p","q.p","W"); leaf(b,"v","q.v","V"); leaf(b,"ind","q.ind","A")
    for name in ("i","dependent","independent"): derived(b,name,"A")
    relation(b,"r.bad","demand_reverse",{"p":"p","v":"v","i":"i"})
    relation(b,"r.copy","id_current",{"i":"i","o":"dependent"})
    relation(b,"r.independent","id_current",{"i":"ind","o":"independent"})
    b["required_outputs"]["normal"]=["dependent","independent"]
    return s,p,b

def cycle_and_independent(*, self_cycle=False):
    s,p,b=identity()
    # A->B->A feedback plus downstream branch and unrelated independent branch.
    for name in ("a","b","downstream"): derived(b,name)
    if self_cycle:
        relation(b,"r.a","identity",{"i":"a","o":"a"})
        del b["values"]["b"]
    else:
        relation(b,"r.a","identity",{"i":"b","o":"a"})
        relation(b,"r.b","identity",{"i":"a","o":"b"})
    relation(b,"r.downstream","identity",{"i":"a","o":"downstream"})
    b["required_outputs"]["normal"]=["a","downstream","load"]
    return s,p,b

def unknown_and_independent():
    d=base(components=("motor",)); add_request(d)
    d["quantities"]["q.known"]=q("V","12","14",key="known")
    s,p,b=mk(d)
    leaf(b,"unknown","q.unknown"); leaf(b,"known","q.known")
    derived(b,"missing"); derived(b,"out")
    relation(b,"r.unknown","identity",{"i":"unknown","o":"missing"})
    relation(b,"r.known","identity",{"i":"known","o":"out"})
    b["required_outputs"]["normal"]=["missing","out"]
    return s,p,b

def abstract_module():
    """Synthetic battery + fuse + purchased integrated actuator module.

    Only external terminals are modeled. No PCB, internal bridge, geartrain,
    motor internals, commutation, or current-flow inference. A human-authored
    loaded terminal voltage/current estimate is separate from source-backed
    supplier rating tests. 20*1.5=30 W, 26*2.5=65 W.
    """
    from b2_fixtures import header, inventory, port, net
    from registry import RegistrySnapshot
    from component_graph import ComponentGraph
    d=base(components=("battery","fuse","actuator_module"))
    d["quantities"]["q.module_v"]=q("V","20","26",key="module_v")
    d["quantities"]["q.module_i"]=q("A","1.5","2.5",key="module_i")
    d["components"]["actuator_module"]["states"]["normal"]["quantity_ids"]=["q.module_v","q.module_i"]
    s=RegistrySnapshot.from_data(d); p=header(s); inventory(p,s)
    p["ports"]={
       "bat.pos":port("battery","source",return_port="bat.neg"),
       "bat.neg":port("battery","return"),
       "fuse.a":port("fuse","passive"),
       "fuse.b":port("fuse","passive"),
       "act.in":port("actuator_module","load",return_port="act.return"),
       "act.return":port("actuator_module","return"),
       "act.control":port("actuator_module","load","signal",required=False),
    }
    p["nets"]={"feed":net("feed",["bat.pos","fuse.a"]),
               "protected":net("protected",["fuse.b","act.in"]),
               "return":net("return",["bat.neg","act.return"])}
    p=ComponentGraph.from_data(s,p)
    b=dict(schema_version=1,registry_digest=s.digest,component_graph_digest=p.digest,
           values={},relations={},required_outputs={"normal":["module.p"]})
    leaf(b,"terminal.v","q.module_v",component="actuator_module")
    leaf(b,"terminal.i","q.module_i","A",component="actuator_module")
    derived(b,"module.p","W",component="actuator_module")
    relation(b,"module.power","input_power",{"v":"terminal.v","i":"terminal.i","p":"module.p"},
             scope="actuator_module")
    return s,p,b

def unresolved_estimate():
    """Registered broad estimate but request explicitly outstanding; not a substitute for actual data."""
    d=base(components=("load",))
    d["quantities"]["q.estimate"]=q("V","1","100",key="estimate")
    d["information_requests"]["req.estimate"]=dict(question="Need actual input limit",owner="fixture.author",
        severity="critical",status="sent",quantity_ids=["q.estimate"],blocked_ids=["load"],
        dedupe_key="estimate.fixture",component_id="load")
    d["quantities"]["q.estimate"]["availability"]={"state":"request_sent_pending","rationale":"Estimate only",
                                                      "request_id":"req.estimate"}
    s,p,b=mk(d); leaf(b,"estimate","q.estimate"); derived(b,"out")
    relation(b,"copy","identity",{"i":"estimate","o":"out"})
    b["required_outputs"]["normal"]=["out"]
    return s,p,b

def unadmitted_condition():
    """Actual source row exists but its hypothetically rejected review must not feed numeric propagation."""
    from b2_fixtures import rebind
    d=base(real=True)
    d["scenarios"]["normal"]["condition_ids"]=["q.motor.vm"]
    rebind(d)
    d["facts"]["motor.vm"].pop("admission")
    motor=d["components"]["motor"]
    motor["locks"]["drv8876"]["facts"].pop("motor.vm")
    motor["states"]["normal"]["fact_ids"].remove("motor.vm")
    motor["states"]["normal"]["quantity_ids"].remove("q.motor.vm")
    s,p,b=mk(d,real=True)
    leaf(b,"candidate","q.motor.vm")
    derived(b,"out")
    relation(b,"copy","identity",{"i":"candidate","o":"out"})
    b["required_outputs"]["normal"]=["out"]
    return s,p,b

# Manufacturer original PDF hashes independently recomputed in staged artifacts.
EVM_GUIDES={
 "drv.evm":("DRV8876EVM","SLVUBG7C",
            "a51d0e2b9375c7cdbc41fc628c1086a8709e9a63ca5929afb5a33dd7424be0ef",
            "https://www.ti.com/lit/ug/slvubg7c/slvubg7c.pdf"),
 "buck.evm":("TPS54302EVM-716","SLVUAP9B",
             "6b899344dda01d5cc4ddc729b98d11525e66b849a8dd6a6c50e2544a547ce18e",
             "https://www.ti.com/lit/ug/slvuap9b/slvuap9b.pdf"),
}
EVM_SOURCE_ROWS={
 "drv.vm":("drv.evm","VM","4.5","37","V","recommended","§3 p3 Power Connectors",
           "EVM power supply VM connector, not device chip only; user-guide supply limits."),
 "drv.continuous":("drv.evm","channel_continuous_max","1.7","1.7","A","recommended","p1 Caution",
                   "Maximum continuous current per channel for extended operation at ambient 25°C; not supply input current."),
 "drv.peak":("drv.evm","peak_max","3.5","3.5","A","recommended","p1 Caution",
             "Peak output-current maximum; not continuous or power-input rating."),
 "buck.vin":("buck.evm","VIN","8","28","V","recommended","§1.1 p2 Table 1-1 Input Voltage and Output Current Summary",
             "EVM PWR716-003 rated input; §1.2 measurements at 25°C unless noted, nominal 24 V in and 5 V out."),
}
EVM_EXPECTED={
 "driver.input.v":("18","24"),"buck.input.v":("18","24"),
 "driver.input.p":("18","36"),"buck.input.p":("3.6","12"),
 "rail.i":("1.2","2"),"common.limit":("8","28"),
 "driver.continuous":("1.7","1.7"),"driver.peak":("3.5","3.5")
}
EVM_ADAPTERS={"identity":("identity",None),"input_power":("power_vi",None),
              "current_sum":("current_sum",{"a":"motor","b":"logic","total":"total"}),
              "constraint_intersection":("intersection",{"a":"limit_a","b":"limit_b","out":"allowed"})}

def evm_module_pair():
    """Two authentic reference evaluation assemblies, not full integrated actuator systems.

    Review of original guide p3 §3 and p2 §1.1 / Table 1-1 confirms the board-side
    input ranges differ (4.5..37V and 8..28V). Driver p1 caution peak and continuous
    output limits are separate facts and never used as input current demand.
    Bus voltage, loads, fuse, connections and assumptions are entirely synthetic.
    No actual board operation, firmware safety or supplier-approved system validated.
    """
    from fixtures import approve, locks_for, state
    from b2_fixtures import header, inventory, port, net
    from registry import RegistrySnapshot
    from component_graph import ComponentGraph
    d=base(components=("battery","fuse","driver","buck"))
    for did,(part,rev,digest,url) in EVM_GUIDES.items():
        d["documents"][did]=dict(evidence_type="manufacturer",identity=part+" evaluation module user guide",
            revision=rev,sha256=digest,origin=url,language="en",limitations="Fixture-selected module limits only.",
            part=part,variant=part)
    for fid,(did,prop,lo,hi,unit,rating,locator,conditions) in EVM_SOURCE_ROWS.items():
        part,rev,digest,url=EVM_GUIDES[did]; qid="q."+fid
        d["quantities"][qid]=q(unit,lo,hi,key=fid,source={"type":"fact","id":fid})
        d["facts"][fid]=dict(revision=1,document_id=did,locator=locator,
            original_text={
                "drv.vm":"minimum recommended VM voltage for the EVM is 4.5 V and the maximum is 37 V",
                "drv.continuous":"continuous current of both channels be limited to 1.7 ADC (each)",
                "drv.peak":"peak output currents up to a maximum of 3.5 ADC",
                "buck.vin":"VIN = 8 V to 28 V",
            }[fid],property=prop,quantity_id=qid,
            part=part,variant=part,rating=rating,conditions=conditions,scenario_ids=["normal"],author="fixture.author")
        approve(d,fid)
    for cid,did,fids in (("driver","drv.evm",["drv.vm","drv.continuous","drv.peak"]),("buck","buck.evm",["buck.vin"])):
        c=d["components"][cid]; part=EVM_GUIDES[did][0]; c["part"]=c["variant"]=part
        c["locks"]=locks_for(d,fids); c["states"]["normal"]=state(fids,["q."+x for x in fids])
    for qid,unit,lo,hi in (("bus","V","18","24"),("driver.i","A","1","1.5"),("buck.i","A","0.2","0.5")):
        d["quantities"]["q."+qid]=q(unit,lo,hi,key=qid)
    s=RegistrySnapshot.from_data(d); p=header(s); inventory(p,s)
    p["ports"]={
       "bat.pos":port("battery","source",return_port="bat.neg"),"bat.neg":port("battery","return"),
       "fuse.a":port("fuse","passive"),"fuse.b":port("fuse","passive"),
       # selected external supply header pins only; no internal board nets
       "drv.VM":port("driver","load",return_port="drv.GND"),"drv.GND":port("driver","return"),
       "buck.J1.VIN":port("buck","load",return_port="buck.J1.GND"),"buck.J1.GND":port("buck","return"),
    }
    p["nets"]={"feed":net("feed",["bat.pos","fuse.a"]),
               "rail":net("rail",["fuse.b","drv.VM","buck.J1.VIN"]),
               "return":net("return",["bat.neg","drv.GND","buck.J1.GND"])}
    p=ComponentGraph.from_data(s,p)
    b=dict(schema_version=1,registry_digest=s.digest,component_graph_digest=p.digest,
           values={},relations={},required_outputs={"normal":["driver.input.p","buck.input.p","rail.i","common.limit"]})
    leaf(b,"bus","q.bus")
    leaf(b,"driver.input.i","q.driver.i","A")
    leaf(b,"buck.input.i","q.buck.i","A")
    leaf(b,"driver.limit","q.drv.vm",component="driver")
    leaf(b,"buck.limit","q.buck.vin",component="buck")
    leaf(b,"driver.continuous","q.drv.continuous","A",component="driver")
    leaf(b,"driver.peak","q.drv.peak","A",component="driver")
    for cid in ("driver","buck"):
        derived(b,cid+".input.v",component=cid)
        derived(b,cid+".input.p","W",component=cid)
        relation(b,cid+".allocate","identity",{"i":"bus","o":cid+".input.v"},scope=cid)
        relation(b,cid+".power","input_power",{"v":cid+".input.v","i":cid+".input.i","p":cid+".input.p"},scope=cid)
    derived(b,"rail.i","A"); derived(b,"common.limit")
    relation(b,"rail.sum","current_sum",{"motor":"driver.input.i","logic":"buck.input.i","total":"rail.i"})
    relation(b,"rail.allowed","constraint_intersection",{"limit_a":"driver.limit","limit_b":"buck.limit","allowed":"common.limit"})
    return s,p,b

def unresolved_admitted_context():
    """Source is admitted, but its scenario includes unavailable broad temperature estimate."""
    from b2_fixtures import rebind
    d=base(real=True)
    d["quantities"]["q.temperature"]=q("K","250","320",key="temperature")
    d["information_requests"]["req.temperature"]=dict(question="Need actual ambient range",owner="fixture.author",
        severity="critical",status="sent",quantity_ids=["q.temperature"],blocked_ids=["motor"],
        dedupe_key="temperature.fixture",component_id="motor")
    d["quantities"]["q.temperature"]["availability"]=dict(state="request_sent_pending",
        rationale="Estimate only",request_id="req.temperature")
    d["scenarios"]["normal"]["condition_ids"]=["q.temperature"]
    d["quantities"]["q.independent"]=q("V","12","14",key="independent")
    rebind(d)
    s,p,b=mk(d,real=True)
    leaf(b,"rating","q.motor.vm",component="motor"); derived(b,"out",component="motor")
    relation(b,"r","identity",{"i":"rating","o":"out"},scope="motor")
    leaf(b,"independent","q.independent"); derived(b,"independent.out")
    relation(b,"r.independent","identity",{"i":"independent","o":"independent.out"})
    b["required_outputs"]["normal"]=["out","independent.out"]
    return s,p,b
