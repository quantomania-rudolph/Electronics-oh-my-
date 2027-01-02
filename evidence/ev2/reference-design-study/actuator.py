"""Purchased actuator supplement. Author native JSON and execute only public CLIs."""
import json
import os
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from study import Cli, EV1, EV2, build, repin, approve, locks_for, source_files, put
from b2_fixtures import net, port
from b3_fixtures import derived, leaf, relation
from fixtures import q, requirement

PIN = "baa930985544587eb9ce4287bbcc98ba32faf45eb621bd76ad746188b35b7b07"
URI = "https://www.pololu.com/product/2312/specs"

def fixture(blob, label):
    design,_,_,_=build("study-actuator",[("bench","12",[("actuator","3.2")])])
    registry, graph, dep = (design[k] for k in ("registry","component_graph","dependency_graph"))
    publication=registry["documents"]
    component=registry["components"]["actuator"]
    old_part=component["part"]
    variant="LACT12-12V-20"
    component.update(part=variant,variant=variant)
    del graph["part_classes"][old_part]
    graph["part_classes"][variant]=["actuator"]
    graph["ports"].update({"actuator.mount":port("actuator","passive","mechanical",required=False),
                           "actuator.rod":port("actuator","source","mechanical",required=False),
                           "bench.link":port("bench","load","mechanical",required=False)})
    graph["nets"]["rod-clevis"]=net("rod-clevis",["actuator.rod","bench.link"],"mechanical")
    publication["glideforce.html"]=dict(evidence_type="manufacturer",identity="Pololu module 2312",
        revision="snapshot-"+PIN[:12],sha256=PIN,origin=URI,language="en",part=variant,variant=variant,
        limitations="Supplier published exact module, axial dynamic load, no mounted system qualification.")
    design["source_pins"]["glideforce.html"]={"revision":publication["glideforce.html"]["revision"],"sha256":PIN}
    facts=[]
    limit=(("force","N",str(Decimal("110")*Decimal("4.4482216152605")),
                 "Max linear force at 12 V: 110 lb (dynamic).","Axial dynamic condition; exact lbf-to-N conversion."),
           ("travel","m","0.29972","11.8 in usable stroke","Shaft stroke only; converted from inches."),
           ("duty","1","0.25","25% duty cycle, one minute on in four.","Published duty; continuous on-time screened separately."))
    for prop,unit,bound,quote,condition in limit:
        fact="rating."+prop
        qid="q."+fact
        registry["facts"][fact]=dict(revision=1,document_id="glideforce.html",locator="General specifications: "+prop,
           original_text=quote,property=prop,quantity_id=qid,part=variant,variant=variant,
           rating="recommended",conditions=condition,scenario_ids=["normal"],author="fixture.author")
        registry["quantities"][qid]=q(unit,bound,bound,key=fact,source={"type":"fact","id":fact})
        leaf(dep,fact,qid,unit,component="actuator")
        approve(registry,fact)
        facts.append(fact)
        component["states"]["normal"]["quantity_ids"].append(qid)
    component["states"]["normal"]["fact_ids"].extend(facts)
    component["locks"]=locks_for(registry,facts)
    force="260" if label=="poison" else "100"
    inputs={"load":("N",force,force),"ratio":("1","2","2"),
            "travel":("m","0.31" if label=="poison" else "0.25","0.31" if label=="poison" else "0.25"),
            "duty":("1","0.2916","0.2917") if label=="poison" else ("1","0.1875","0.1875")}
    for key,(unit,lo,hi) in inputs.items():
        registry["quantities"]["q."+key]=q(unit,lo,hi,key=key)
        component["states"]["normal"]["quantity_ids"].append("q."+key)
        leaf(dep,key,"q."+key,unit,component="actuator")
    registry["definitions"]["force-ratio"]=dict(kind="relation",revision=1,author="fixture.author",
        description="Static declared perpendicular moment arms",relationships=[],invariants=[],
        roles={k:{"dimension":dim,"kind":"absolute","direction":direction,"required":True}
               for k,dim,direction in (("force","force","input"),("ratio","dimensionless","input"),("out","force","output"))})
    derived(dep,"actuator-force","N",component="actuator")
    relation(dep,"declared-lever","force-ratio",{"force":"load","ratio":"ratio","out":"actuator-force"})
    dep["required_outputs"]["normal"].append("actuator-force")
    design["adapters"]["force-ratio"]={"kind":"standard","version":1,"operation":"fulcrum"}
    pack=design["check_pack"]
    for name, unit, *_ in limit:
        check=dict(rule=name,revision=1,scenario="normal",component="actuator",
                   demand="actuator-force" if name=="force" else name,limits=["rating."+name])
        if name!="force":
            req=requirement("q."+name,{"level":"component","id":"actuator"})
            req["comparator"]="at_most"
            registry["requirements"][name]=req
            check["requirement"]=name
        pack["checks"][name]=check
        pack["rules"][name]=dict(revision=1,unit=unit,kind="absolute",predicate="at_most",equality="inclusive",
             overlap="conservative_fail",rating="recommended",property=name,severity="material",
             source=URI,rationale="One exact supplier limit in a synthetic mechanical integration case.")
        pack["coverage"][name]=dict(scenario="normal",kind="check",target=name,intent="expected",required=True,
                                    reason="Frozen mechanical/scope test")
    repin(design)
    return design,{"glideforce.html":blob}

def main():
    blob=(Path(os.environ["EV2_REFERENCE_HTML_DIR"])/"glideforce-2312.html").read_bytes()
    assert sha256(blob).hexdigest()==PIN
    cli=Cli()
    results={}
    with TemporaryDirectory() as temp:
        root=Path(temp)
        packs=sorted((EV2/"pilot").glob("*/packs/*.json"))
        db=root/"catalog.sqlite"
        cli.call(EV2/"library.py","build",db,*(a for f in packs for a in ("--pack",f)))
        shortlist=cli.call(EV2/"library.py","discover",db,"Glideforce axial force lever stroke duty actuator")
        results["cards"]=[c["pin"] for c in shortlist["cards"]]
        for label in ("gold","poison","missing"):
            design,artifacts=fixture(blob,label)
            options=source_files(artifacts if label!="missing" else {},root)
            path=put(root/"design.json",design)
            report=cli.call(EV1/"B6/cli.py","run",path,*options)
            assert report==cli.call(EV1/"B6/cli.py","run",path,*options)
            if label=="missing":
                assert report["trace"] is None and report["b5"] is None
                results[label]={"status":report["status"],"force":None,"checks":{}}
                continue
            bounds=report["trace"]["values"]["actuator-force"]
            assert all(Fraction(v)==(200 if label=="gold" else 520) for v in bounds)
            checks=report["b5"]["semantic"]["checks"]
            assert checks["force"]["status"]=="UNKNOWN",checks["force"]
            assert checks["force"]["exploratory_comparison"]==(
                "INCLUSION_PROVED" if label=="gold" else "VIOLATION_PROVED")
            for key in ("travel","duty"):
                assert checks[key]["status"]==("PASS" if label=="gold" else "FAIL"),checks[key]
            results[label]={"status":report["status"],"force":bounds,"checks":{
                key:{k:v for k,v in item.items() if k in ("status","diagnostic","exploratory_comparison")}
                       for key,item in checks.items()}}
        results["calls"]=cli.calls
    print(json.dumps(results,indent=2,sort_keys=True))

if __name__=="__main__":
    main()
