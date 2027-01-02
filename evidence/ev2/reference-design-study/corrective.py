"""Bounded independent duty and reviewed-derived force controls on the baseline."""
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from actuator import fixture, PIN, URI
from study import Cli, EV1, approve, locks_for, put, repin, source_files
from b3_fixtures import leaf
from fixtures import q, requirement
from guided import plan
from index import Catalog
from runtime import lineage_pin, record_receipt, run
from source_replay import pack

def native(cli, folder, design, artifacts):
    return cli.call(EV1/"B6/cli.py","run",put(folder/"design.json",design),
                    *source_files(artifacts,folder))

def duty(cli, folder, blob):
    cases = [
        (45,240,"PASS","PASS","PASS"),
        (61,244,"PASS","FAIL","FAIL"),
        (60,200,"FAIL","PASS","FAIL"),
        (60,240,"PASS","PASS","PASS"),
        (70,240,"FAIL","FAIL","FAIL"),
        (60,None,"UNKNOWN","PASS","UNKNOWN"),
    ]
    out={}
    for on,window,expected_ratio,expected_on,expected_combined in cases:
        design,artifacts=fixture(blob,"gold")
        reg,dep,checks=(design[k] for k in ("registry","dependency_graph","check_pack"))
        fact="rating.on-time"
        reg["facts"][fact]=deepcopy(reg["facts"]["rating.duty"])
        reg["facts"][fact].update(property="on-time",quantity_id="q."+fact,
            locator="General specifications, maximum duty cycle note 3",
            original_text="One minute of continuous operation in four minutes.",
            conditions="Continuous operation envelope; keep duty fraction as a separate check.")
        reg["quantities"]["q."+fact]=q("s","60","60",key=fact,source={"type":"fact","id":fact})
        approve(reg,fact)
        part=reg["components"]["actuator"]
        state=part["states"]["normal"]
        state["fact_ids"].append(fact)
        state["quantity_ids"]+=["q."+fact,"q.on-time"]
        part["locks"]=locks_for(reg,state["fact_ids"])
        reg["quantities"]["q.on-time"]=q("s",str(on),str(on),key="on-time")
        leaf(dep,fact,"q."+fact,"s",component="actuator")
        leaf(dep,"on-time","q.on-time","s",component="actuator")
        reg["requirements"]["on-time"]=requirement("q.on-time",{"level":"component","id":"actuator"})
        reg["requirements"]["on-time"]["comparator"]="at_most"
        checks["rules"]["on-time"]=checks["rules"]["duty"]|{"unit":"s","property":"on-time"}
        checks["checks"]["on-time"]=checks["checks"]["duty"]|{
            "rule":"on-time","demand":"on-time","limits":[fact],"requirement":"on-time"}
        checks["coverage"]["on-time"]=checks["coverage"]["duty"]|{"target":"on-time"}
        bounds={(45,240):("0.1875","0.1875"),(61,244):("0.25","0.25"),
                (60,200):("0.3","0.3"),(60,240):("0.25","0.25"),(70,240):("0.2916","0.2917")}
        if window is None:
            checks["checks"]["duty"]["demand"]=None
        else:
            lo,hi=bounds[on,window]
            assert Fraction(lo)<=Fraction(on,window)<=Fraction(hi)
            reg["quantities"]["q.duty"]=q("1",lo,hi,key="duty")
        repin(design)
        report=native(cli,folder,design,artifacts)
        rows=report["b5"]["semantic"]["checks"]
        ratio,continuous=(rows[key]["status"] for key in ("duty","on-time"))
        combined=("FAIL" if "FAIL" in (ratio,continuous) else
                  "PASS" if ratio==continuous=="PASS" else "UNKNOWN")
        assert (ratio,continuous,combined)==(expected_ratio,expected_on,expected_combined),rows
        out[f"{on}/{window}"]={"ratio":ratio,"continuous":continuous,"combined":combined}
    return out

def trial_catalog():
    source=dict(uri=URI,revision="snapshot-"+PIN[:12],sha256=PIN,locator="Dynamic force at 12 V",
                native_id="study.2312.dynamic-force",license="Supplier reference only",method="manual")
    variant="TEST-ACT-VARIANT@1"
    ctx=dict(kind="absolute",rating="model_derived",time_basis="steady_state",variant=variant,
             conditions={"geometry":"declared perpendicular moment arms, axial 12 V motion context"})
    row=dict(pin=variant,part="LACT12-12V-20",variant="LACT12-12V-20",
             manufacturer="Concentric",sources=[source|{"native_id":"study.variant"}])
    concepts=[dict(pin=f"TEST-ACT-{key}@1",label=key,dimension="force",unit="N",semantic_role=role,
                   context=context,aliases=[],sources=[source|{"native_id":"study."+key}])
              for key,role,context in (("DEMAND","axial_demand",ctx),
                ("LIMIT","dynamic_force_limit",ctx|{"rating":"recommended"}))]
    pin="TEST-ACT-DYNAMIC@1"
    limit="489.304377678655"
    rule=dict(pin=pin,title="Test-only purchased actuator dynamic force",
        sources=[source],rationale="Compare axial operating demand with the published force, not the separate design ceiling.",
        selector={"scope":"component","variants":[variant]},
        bindings={"demand":dict(concept=concepts[0]["pin"],scope="component",subject_role="axial_demand",
                                 origin="reviewed_derived",conditions=ctx["conditions"])},
        review=dict(state="reviewed",reviewer="synthetic-fixture-operator",reason="Test-only protocol control."),
        activation="automatic",severity="blocking",quantifier="each_matching_subject_scenario",missing="unknown",
        expression=dict(op="at_most",demand="demand",limit=dict(concept=concepts[1]["pin"],lo=limit,hi=limit),
                        equality="inclusive",overlap="unknown"),
        cases={k:["fixture:"+k] for k in ("gold","poison","boundary","missing")})
    rule["review"]["receipt_sha256"]=record_receipt(rule)
    return Catalog([pack("variant",variants=[row]),pack("vocabulary",concepts=concepts,terms=[]),
                    pack("component",rules=[rule],policies=[])]),rule,ctx

def force(cli, folder, blob):
    catalog,rule,context=trial_catalog()
    cases = [
        ("gold","100","2","200","PASS","PASS"),
        ("split","242.5","2","485","PASS","FAIL"),
        ("poison","260","2","520","FAIL","FAIL"),
        ("absent-overlay-trust","100","2","200","UNKNOWN","PASS"),
        ("wrong-role","100","2","200","UNKNOWN","PASS"),
        ("wrong-linkage","100","2","200","UNKNOWN","PASS"),
        ("stale-lineage","100","3","300","UNKNOWN","PASS"),
        ("no-source","100","2",None,"UNKNOWN","UNKNOWN"),
    ]
    out={}
    original_lineage=None
    for label,load,gain,bound,supplier,design_label in cases:
        design,artifacts=fixture(blob,"gold")
        for key,value in (("load",load),("ratio",gain)):
            design["registry"]["quantities"]["q."+key]=q("N" if key=="load" else "1",value,value,key=key)
        repin(design)
        if label=="no-source":
            artifacts={}
        raw=native(cli,folder,design,artifacts)
        trace=raw["trace"]
        assert (None if trace is None else trace["values"]["actuator-force"][0])==bound
        if bound is not None:
            assert raw["b5"]["semantic"]["checks"]["force"]["status"]=="UNKNOWN"
        if label=="gold":
            original_lineage=lineage_pin(trace,"actuator-force")
        value="actuator-force"
        overlay=dict(classifications=[dict(scope="component",subject="actuator",conditions=context["conditions"])],
            bindings=[dict(scope="component",subject="actuator",value=value,concept="TEST-ACT-DEMAND@1",
              role="wrong_role" if label=="wrong-role" else "axial_demand",context=context,origin="reviewed_derived",
              lineage_sha256=original_lineage if label=="stale-lineage" or trace is None else lineage_pin(trace,value))])
        row=dict(family="axial-force",scope="component",subject="actuator",scenario="normal",critical=True)
        selection=dict(pin=rule["pin"],scope="component",subject="actuator",scenario="normal",bindings={"demand":"load" if label=="wrong-linkage" else value})
        req=dict(version="ev2.guided@1",applications=[selection],open_requirements=[],
            coverage=[row|dict(state="selected",pins=[rule["pin"]],reason="Scoped test-only dynamic force")])
        kwargs=dict(artifacts=artifacts,overlay=overlay,expected_census=dict(version="ev2.census@1",rows=[row]))
        prepared=plan(catalog,design,req,**kwargs)
        kwargs["census_receipt"]=prepared["expected_census_subject"]
        prepared=plan(catalog,design,req,**kwargs)
        trust={prepared["approval_subject"],rule["review"]["receipt_sha256"]}
        if label!="absent-overlay-trust":
            trust.add(prepared["overlay_review_subject"])
        actual=run(catalog,design,application=req,trusted_receipts=trust,**kwargs)
        assert actual["upstream"]==raw and actual["status"]=="blocked"
        verdict,=actual["evaluations"]
        separate="UNKNOWN" if bound is None else "PASS" if Fraction(bound)<=480 else "FAIL"
        assert (verdict["outcome"],separate)==(supplier,design_label),(label,verdict)
        out[label]=dict(force=bound,supplier=verdict["outcome"],design_ceiling_arithmetic={"PASS":"within","FAIL":"over","UNKNOWN":"unavailable"}[separate],
                        reason=verdict["reason"],native_force="UNKNOWN" if trace else "unavailable")
    return out

def main():
    blob=(Path(os.environ["EV2_REFERENCE_HTML_DIR"])/"glideforce-2312.html").read_bytes()
    assert sha256(blob).hexdigest()==PIN
    cli=Cli()
    with TemporaryDirectory() as temp:
        result=dict(duty=duty(cli,Path(temp),blob),force=force(cli,Path(temp),blob))
    print(json.dumps(result|{"native_cli_calls":len(cli.calls)},indent=2,sort_keys=True))

if __name__=="__main__":
    main()
