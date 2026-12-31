"""Independent authored dependency manifests, no dependency implementation imports.

Source-backed fixtures reuse the original DRV8876PWPR, TPS54302DDCR and
ADS1115IDGSR records. The PDFs were rechecked against B1 SHA-256 and extracted
§6.3/§5.3/§5.1 printed p4 rows. DRV8876 peak 3.5 A is conditional, not a
continuous current. TPS54302 -0.3..30 V is stress only; 4.5..28 V operating.
ADS1115 2..5.5 V is VDD to GND. DRV8876 4.5..37 V is bare chip VM.
All connections, operating demand, relation equations, model assumptions,
and approvals are illustrative fixture inputs, not vendor-approved designs.
"""
from copy import deepcopy
from fixtures import q, requirement, add_request, with_definitions
from b2_fixtures import source_backed, base_registry_data, mock_registry, header, inventory, port, rebind
from registry import RegistrySnapshot
from component_graph import ComponentGraph

DIMENSIONS = {"V":"voltage","A":"current","W":"power","K":"temperature",
              "1":"dimensionless","N":"force","Ohm":"resistance"}

def role(unit, direction, *, kind="absolute", required=True):
    return {"dimension":DIMENSIONS[unit],"kind":kind,"direction":direction,"required":required}

def template(d, name, roles, revision=1):
    d["definitions"][name] = dict(kind="relation", revision=revision, author="fixture.author",
        description="Externally authored structural relation only: "+name, roles=roles,
        relationships=[], invariants=[])

def templates(d):
    template(d,"identity",{"i": role("V","input"),"o":role("V","output")})
    template(d,"input_power",{"v":role("V","input"),"i":role("A","input"),"p":role("W","output")})
    template(d,"conversion",{"pin":role("W","input"),"eta":role("1","input"),
                               "pout":role("W","output"),"loss":role("W","output")})
    template(d,"current_sum",{"motor":role("A","input"),"logic":role("A","input"),"total":role("A","output")})
    template(d,"thermal_spread",{"ambient":role("K","input"),"driver":role("K","output"),"logic":role("K","output")})
    template(d,"thermal_delta",{"ambient":role("K","input"),"rise":role("K","input",kind="delta"),
                                  "hot":role("K","output")})
    template(d,"demand_reverse",{"p":role("W","input"),"v":role("V","input"),"i":role("A","output")})
    template(d,"fulcrum_custom",{"force":role("N","input"),"ratio":role("1","input"),"out":role("N","output")},revision=7)
    template(d,"constraint_intersection",{"limit_a":role("V","input"),"limit_b":role("V","input"),"allowed":role("V","output")})
    template(d,"optional_sensor",{"i":role("V","input"),"cal":role("V","input",required=False),"o":role("V","output")})
    template(d,"stress_copy",{"i":role("V","input",kind="signed"),"o":role("V","output",kind="signed")})
    template(d,"firmware_branch",{"i":role("V","input"),"o":role("V","output")},revision=2)

def base(*, modes=("normal",), components=("source","load","converter"), real=False):
    d=base_registry_data() if real else mock_registry(components, {sid:list(components) for sid in modes})
    templates(d)
    return d

def mk(d, *, real=False):
    if real:
        s, g = source_backed(d)
    else:
        s=RegistrySnapshot.from_data(d); g=header(s); inventory(g,s)
        # Explicit abstract optional signal interface; no claimed physical connections.
        g["ports"]={cid+".p":port(cid,"passive","signal",tuple(rec["states"]),required=False)
                    for cid,rec in d["components"].items()}
    graph=ComponentGraph.from_data(s,g)
    return s,graph,dict(schema_version=1,registry_digest=s.digest,component_graph_digest=graph.digest,
                         values={},relations={},required_outputs={sid:[] for sid in d["scenarios"]})

def leaf(data, value, quantity, unit="V", kind="absolute", scenarios=("normal",), component=None, semantic=None):
    v=dict(unit=unit,kind=kind,scenarios=list(scenarios),source={"kind":"quantity","id":quantity})
    if component is not None: v["component_id"]=component
    if semantic is not None: v["semantic"]=semantic
    data["values"][value]=v

def derived(data,value,unit="V",kind="absolute",scenarios=("normal",),component=None,semantic=None):
    v=dict(unit=unit,kind=kind,scenarios=list(scenarios),source={"kind":"derived"})
    if component is not None: v["component_id"]=component
    if semantic is not None: v["semantic"]=semantic
    data["values"][value]=v

def assumption(name):
    return dict(kind="assumption",id="fixture."+name,rationale="Authored relation; not physical proof.")

def relation(data,name,definition,bindings,*,scenarios=("normal",),guard=None,scope=None,revision=1,source=None):
    r=dict(definition={"id":definition,"revision":revision},scenarios=list(scenarios), bindings=dict(bindings),
           source=source or assumption(name))
    if guard is not None: r["guard"]={"by_scenario":dict(guard),"source":assumption(name+".guard")}
    if scope is not None: r["scope"]=scope
    data["relations"][name]=r

def identity(*, modes=("normal",), both=False):
    d=base(modes=modes); d["quantities"]["q.in"]=q("V","12","14",key="in")
    d["quantities"]["q.other"]=q("V","4","5",key="other")
    s,g,b=mk(d)
    leaf(b,"source","q.in",scenarios=modes); derived(b,"load",scenarios=modes)
    relation(b,"copy","identity",{"i":"source","o":"load"},scenarios=modes)
    for sid in modes: b["required_outputs"][sid]=["load"]
    if both:
        leaf(b,"backup","q.other",scenarios=modes)
    return s,g,b

def source_chain():
    # Independently drafted physical scenario: source+fuse shared rail to motor VM, converter VIN;
    # controller logic on separate supply. Relations are manually authored, not inferred from B2.
    # Recommended voltage/capacity and peak are separate sourced quantities from authored demands.
    d=base(real=True)
    for key,unit,num in (("bus","V","24"),("motor.i","A","2"),("logic.i","A","0.1"),("converter.i","A","0.4"),
                         ("eta","1","0.85"),("aux","V","3.3"),("required.p","W","12"),("hot.bus","V","29")):
        d["quantities"]["q.mock."+key]=q(unit,num,num,key="mock."+key)
    s,g,b=mk(d,real=True)
    for key,unit in (("bus","V"),("motor.i","A"),("logic.i","A"),("converter.i","A"),("eta","1"),
                     ("aux","V"),("required.p","W"),("hot.bus","V")):
        leaf(b,key,"q.mock."+key,unit)
    for name,comp,unit,kind in [("motor.vm","motor","V","absolute"),("motor.peak","motor","A","absolute"),
                               ("power.vin","power","V","absolute"),("power.abs","power","V","signed"),
                               ("embedded.vdd","embedded","V","absolute")]:
        leaf(b,name,"q."+name,unit,kind,component=comp)
    for name,unit,comp in [("driver.demand","V","motor"),("converter.demand","V","power"),
        ("driver.p","W","motor"),("converter.p","W","power"),("rail.i","A",None),("logic.demand","V","embedded"),
        ("converter.out.p","W","power"),("converter.loss","W","power"),("reverse.i","A","power"),
        ("power.limit","V","power"),("power.stress","V","power")]:
        derived(b,name,unit,kind="signed" if name=="power.stress" else "absolute",component=comp)
    # Literal oracle diagrams (inputs and outputs distinct):
    # bus->r.alloc_driver->driver.demand; bus->r.alloc_converter->converter.demand
    # driver.demand,motor.i->r.input_power->driver.p
    # converter.demand,converter.i->r.converter_input->converter.p
    # converter.p,eta->r.convert->converter.out.p,converter.loss
    # motor.i,converter.i->r.aggregate->rail.i; aux->r.logic->logic.demand
    # required.p,converter.demand->r.reverse->reverse.i
    # power.vin->r.recommended->power.limit; power.abs->r.stress->power.stress.
    # All operating quantities are fictitious; structural incidence only.
    relation(b,"r.alloc_driver","identity",{"i":"bus","o":"driver.demand"},scope="motor")
    relation(b,"r.alloc_converter","identity",{"i":"bus","o":"converter.demand"},scope="power")
    relation(b,"r.input_power","input_power",{"v":"driver.demand","i":"motor.i","p":"driver.p"})
    relation(b,"r.converter_input","input_power",{"v":"converter.demand","i":"converter.i","p":"converter.p"})
    relation(b,"r.convert","conversion",{"pin":"converter.p","eta":"eta","pout":"converter.out.p","loss":"converter.loss"})
    relation(b,"r.aggregate","current_sum",{"motor":"motor.i","logic":"converter.i","total":"rail.i"})
    relation(b,"r.logic","identity",{"i":"aux","o":"logic.demand"},scope="embedded")
    relation(b,"r.reverse","demand_reverse",{"p":"required.p","v":"converter.demand","i":"reverse.i"})
    relation(b,"r.recommended","identity",{"i":"power.vin","o":"power.limit"},scope="power")
    relation(b,"r.stress","stress_copy",{"i":"power.abs","o":"power.stress"},scope="power")
    b["required_outputs"]["normal"]=["driver.p","rail.i","converter.out.p","converter.loss",
        "logic.demand","reverse.i","power.limit","power.stress"]
    return s,g,b

# Fixed independent exact role-oriented manifests. Never derive these from compiler output.
CHAIN_INCIDENCE={
 "r.alloc_driver":({"i":"bus"},{"o":"driver.demand"}),
 "r.alloc_converter":({"i":"bus"},{"o":"converter.demand"}),
 "r.input_power":({"v":"driver.demand","i":"motor.i"},{"p":"driver.p"}),
 "r.converter_input":({"v":"converter.demand","i":"converter.i"},{"p":"converter.p"}),
 "r.convert":({"pin":"converter.p","eta":"eta"},{"pout":"converter.out.p","loss":"converter.loss"}),
 "r.aggregate":({"motor":"motor.i","logic":"converter.i"},{"total":"rail.i"}),
 "r.logic":({"i":"aux"},{"o":"logic.demand"}),
 "r.reverse":({"p":"required.p","v":"converter.demand"},{"i":"reverse.i"}),
 "r.recommended":({"i":"power.vin"},{"o":"power.limit"}),
 "r.stress":({"i":"power.abs"},{"o":"power.stress"}),
}
CHAIN_DEPENDENCIES={"r.alloc_driver":(),"r.alloc_converter":(),"r.input_power":("r.alloc_driver",),
 "r.converter_input":("r.alloc_converter",),"r.convert":("r.converter_input",),"r.aggregate":(),"r.logic":(),"r.reverse":("r.alloc_converter",),
 "r.recommended":(),"r.stress":()}

def component_obligation():
    d=base(real=True)
    donor=with_definitions()
    d["definitions"].update(donor["definitions"])
    d["components"]["motor"]=deepcopy(donor["components"]["motor"])
    rebind(d)
    s,g,b=mk(d,real=True)
    leaf(b,"supply","q.motor.vm",component="motor")
    derived(b,"out",component="motor")
    relation(b,"relation.motor","rel.identity",{"supply":"supply","output":"out"},scope="motor")
    return s,g,b

def scoped_requirement(*, level="component"):
    d=base(components=("motor","reserve")); d["quantities"]["q.demand"]=q("V","12","14",key="demand")
    d["requirements"]["demand"]=requirement(scope={"level":level,"id":"motor",
                                                    **({"port":"motor.p"} if level=="port" else {})})
    d["components"]["motor"]["states"]["normal"]["quantity_ids"].append("q.demand")
    s,g,b=mk(d); leaf(b,"demand","q.demand",component="motor")
    derived(b,"out",component="motor")
    relation(b,"bind","identity",{"i":"demand","o":"out"},scope="motor")
    return s,g,b
