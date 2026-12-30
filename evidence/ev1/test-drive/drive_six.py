"""Six illustrative block-level models; synthetic admission ONLY for software tests.
No assembled hardware qualification; no component/PCB sourcing decision.
Uses existing EV1 contract helpers, not new runtime plumbing."""
from pathlib import Path
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
import sys, json, os
ROOT=Path(__file__).resolve().parent
EV=Path(os.environ.get("EV1_FRAMEWORK_DIR",ROOT.parents[2]/"Engineering-Verification/EV1"))
for stage in ("B1","B2","B3","B4","B5","B6"):
    sys.path[:0]=[str(EV/stage),str(EV/stage/"tests")]
from test_source_check import ROWS, MANIFEST, CACHE
from source_check import verify_registry_range
from b6_fixtures import bundle, repin
from b2_fixtures import mock_registry, header, inventory, port, net
from b3_fixtures import templates, leaf, derived, relation
from fixtures import q, approve, locks_for, state, requirement
from registry import RegistrySnapshot
from component_graph import ComponentGraph
from verification import run, _prepare
from propagation import propagate, PropagationCache
from checks import canonical_json

# Each rail: (source, voltage assumption, [(load, input current assumption), ...]).
# Deliberately authored abstract interfaces, not wiring instructions or physical validation.
CASES={
 "actuator": [("battery","24",[("efuse","2")]),("efuse","24",[("brushed","2")]),("brushed","18",[("motor","2")])],
 "stepper_stage": [("battery","24",[("stepper","1.5"),("din","0.4")]),("stepper","12",[("motor","2")]),("din","5",[("logic","1")])],
 "motor_aux": [("battery","12",[("bridge","1.5"),("buck","0.3")]),("bridge","9",[("motor","1.5")]),("buck","5",[("logic","0.4")])],
 "can_node": [("battery","24",[("din","0.3")]),("din","5",[("can","0.05"),("logic","0.3")])],
 "redundant_supply": [("supply_a","24",[("redundancy","0.7")]),("supply_b","24",[("redundancy","0")]),("redundancy","23.4",[("din","0.7")]),("din","5",[("logic","1")])],
 "protected_can": [("battery","12",[("efuse","0.3")]),("efuse","12",[("buck","0.3")]),("buck","5",[("can","0.05"),("logic","0.2")])],
}
# Rating rows independently transcribed from the pinned PDF. No carrier claim.
DEVICES={
 "brushed":(0,"DRV8256","DRV8256P","VM"),
 "stepper":(2,"STSPIN820","STSPIN820","VS"),
 "bridge":(4,"MC33926","MC33926","VPWR_SS"),
 "din":(6,"DDR-30","DDR-30G-5","VIN"),
 "efuse":(8,"TPS2660","TPS26600","VIN"),
 "can":(10,"TCAN1051","TCAN1051HGV","VCC"),
 "redundancy":(12,"DR-RDN20","DR-RDN20","VIN"),
 "buck":(14,"R-78E","R-78E5.0-0.5","VIN"),
}
def build(name,rails):
    components=sorted({item for src,v,loads in rails for item in [src]+[c for c,i in loads]})
    d=mock_registry(components); templates(d)
    d["scenarios"]["normal"]["label"]="Illustrative software benchmark, not rated hardware"
    artifacts={}; proofs={}
    for c in components:
        if c not in DEVICES: continue
        rowid,part,variant,prop=DEVICES[c]; row=ROWS[rowid]
        fname,page,quote,cells=row; doc=MANIFEST[fname]; did=c+".pdf"; fid=c+".rating"
        lo,hi=[v for i,v in cells]
        artifacts[did]=(CACHE/doc["archive_path"]).read_bytes()
        d["documents"][did]=dict(evidence_type="manufacturer",identity=part+" datasheet",revision=doc["revision"],
          sha256=doc["sha256"],origin=doc["source_url"],language="en",part=part,variant=variant,
          limitations=doc["applicability_limitations"])
        d["facts"][fid]=dict(revision=1,document_id=did,locator=f"PDF page {page}, {prop}",original_text=quote,
          property=prop,quantity_id="q."+fid,part=part,variant=variant,rating="recommended",
          conditions="Specified input rating only; model scope and operating conditions require independent review.",
          scenario_ids=["normal"],author="test-drive.author")
        d["quantities"]["q."+fid]=q("V",lo,hi,key=fid,source={"type":"fact","id":fid})
        proofs[fid]=verify_registry_range(CACHE/doc["archive_path"],doc["sha256"],page,d,fid,[i for i,v in cells])
        d["components"][c].update(part=part,variant=variant)
    for c in components:
        fid=c+".rating"
        if fid in d["facts"]:
            approve(d,fid)
            d["components"][c].update(locks=locks_for(d,[fid]),states={"normal":state([fid],["q."+fid])})
    for k,(src,v,loads) in enumerate(rails):
        bus=f"q.r{k}.v"
        d["quantities"][bus]=q("V",v,v,key=f"r{k}.bus")
        d["components"][src]["states"]["normal"]["quantity_ids"].append(bus)
        for j,(c,i) in enumerate(loads):
            key=f"r{k}.l{j}"
            d["quantities"]["q."+key+".i"]=q("A",i,i,key=key+".i")
            d["components"][c]["states"]["normal"]["quantity_ids"].extend([bus,"q."+key+".i"])
            if c in DEVICES:
                d["requirements"][key]=requirement(bus,{"level":"component","id":c})
    s=RegistrySnapshot.from_data(d); g=header(s); inventory(g,s); g["project_id"]=name
    for k,(src,v,loads) in enumerate(rails):
        key=f"r{k}"; pos=[src+"."+key+".out"]; neg=[src+"."+key+".ret"]
        g["ports"][pos[0]]=port(src,"source",return_port=neg[0]); g["ports"][neg[0]]=port(src,"return")
        for j,(c,i) in enumerate(loads):
            p=c+"."+key+".in"; n=c+"."+key+".ret"
            g["ports"][p]=port(c,"load",return_port=n); g["ports"][n]=port(c,"return")
            pos.append(p); neg.append(n)
        g["nets"][key+".supply"]=net(key+".supply",pos)
        g["nets"][key+".return"]=net(key+".return",neg)
    phys=ComponentGraph.from_data(s,g)
    b=dict(schema_version=1,registry_digest=s.digest,component_graph_digest=phys.digest,values={},relations={},required_outputs={"normal":[]})
    pack=dict(schema_version=1,rules={},checks={},coverage={}); expected={}
    for c in components:
        if c in DEVICES: leaf(b,c+".rating","q."+c+".rating",component=c)
    for k,(src,v,loads) in enumerate(rails):
        ids=[]
        leaf(b,f"r{k}.bus",f"q.r{k}.v",component=src)
        for j,(c,i) in enumerate(loads):
            key=f"r{k}.l{j}"
            leaf(b,key+".v",f"q.r{k}.v",component=c); leaf(b,key+".i","q."+key+".i","A",component=c)
            derived(b,key+".allocated",component=c); relation(b,key+".allocate","identity",{"i":f"r{k}.bus","o":key+".allocated"})
            expected[key+".allocated"]=Decimal(v)
            derived(b,key+".p","W"); relation(b,key+".power","input_power",{"v":key+".allocated","i":key+".i","p":key+".p"})
            expected[key+".p"]=Decimal(v)*Decimal(i); ids.append(key+".i")
            if c in DEVICES:
                rule=c+".within"
                pack["rules"][rule]=dict(revision=1,unit="V",kind="absolute",predicate="within",equality="inclusive",
                    overlap="unknown",rating="recommended",property=DEVICES[c][3],severity="material",
                    source="Synthetic test policy",rationale="Input rating only, not whole-system acceptance")
                pack["checks"][key]=dict(rule=rule,revision=1,scenario="normal",component=c,demand=key+".v",
                    limits=[c+".rating"],requirement=key)
                pack["coverage"][key]=dict(scenario="normal",kind="check",target=key,intent="expected",required=True,reason="Input envelope test")
        if len(ids)==2:
            total=f"r{k}.total"; derived(b,total,"A")
            relation(b,f"r{k}.sum","current_sum",{"motor":ids[0],"logic":ids[1],"total":total})
            expected[total]=sum(Decimal(i) for c,i in loads)
    b["required_outputs"]["normal"]=list(expected)
    design=bundle(s,phys,b,{"identity":("identity",None),"input_power":("power_vi",None),"current_sum":("current_sum",{"a":"motor","b":"logic","total":"total"})} if any(len(ld)==2 for _,_,ld in rails) else {"identity":("identity",None),"input_power":("power_vi",None)},pack)
    return design,artifacts,expected,proofs

if __name__=="__main__":
    root=Path(os.environ.get("EV1_TEST_DRIVE_OUTPUT",Path.home()/".cache/electronics-oh-my/ev1-test-drive")); root.mkdir(parents=True,exist_ok=True)
    for name,rails in CASES.items():
        d,a,expected,proofs=build(name,rails)
        result=run(d,artifacts=a)
        (root/(name+".json")).write_text(json.dumps(d,indent=2))
        (root/(name+".report.json")).write_text(json.dumps(result,indent=2))
        (root/(name+".literal-proofs.json")).write_text(json.dumps(proofs,indent=2))
        assert all(tuple(map(Fraction,result["trace"]["values"][k]))==(Fraction(v),Fraction(v)) for k,v in expected.items())
        assert all(x["status"]=="PASS" for x in result["b5"]["semantic"]["checks"].values())
        assert result["status"]=="blocked" and result["qualification"]=="not_evaluated"
        # First rail deliberately outside each test component's input rating.
        bad=deepcopy(rails); src,v,loads=bad[0]; bad[0]=(src,"100",loads)
        d2,a2,e2,_=build(name,bad); r2=run(d2,artifacts=a2)
        assert all(tuple(map(Fraction,r2["trace"]["values"][k]))==(Fraction(v),Fraction(v)) for k,v in e2.items())
        assert r2["b5"]["semantic"]["checks"]["r0.l0"]["status"]=="FAIL"
        missing=dict(a); missing.pop(next(iter(missing)))
        r3=run(d,artifacts=missing); assert r3["status"]=="blocked" and r3["b5"] is None
        invalid=deepcopy(d); first=next(iter(invalid["dependency_graph"]["relations"].values()))
        first["bindings"][next(iter(first["bindings"]))]="does.not.exist"
        try: run(invalid,artifacts=a)
        except ValueError: pass
        else: raise AssertionError("missing dependency not rejected")
        # Remove a required physical connection but preserve valid digests.
        disconnected=deepcopy(d); disconnected["component_graph"]["nets"].pop("r0.supply")
        try: repin(disconnected)
        except ValueError as exc: assert "PORT_UNCONNECTED" in str(exc)
        else: raise AssertionError("missing required connection not rejected")
        cache=PropagationCache()
        for design,art in [(d,a),(d2,a2)]:
            _,g,ad,_=_prepare(design,art,{})
            assert propagate(g,"normal",ad,cache=cache)==propagate(g,"normal",ad)
        stats=cache.stats(); assert stats["hits"]>0
        print(name,"nominal outputs",len(expected),"PASS checks",len(result["b5"]["semantic"]["checks"]),"poison voltage/missing source/missing dep/disconnection detected; warm/cold parity; cache",stats["hits"],"hits",flush=True)
