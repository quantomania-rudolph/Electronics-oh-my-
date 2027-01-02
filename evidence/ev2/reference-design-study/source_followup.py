"""Exercise recovered source paths using temporary test-only receipts."""
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import os
from tempfile import TemporaryDirectory

from actuator import fixture
from expanded import reviewed, ident
from study import EV2, EV1, Cli, DESIGNS, authored, approve, locks_for, put, repin, source_files
from b3_fixtures import derived, leaf, relation
from fixtures import q
from guided import plan
from runtime import lineage_pin, run

SPECS = {
    500048: ("4039", "brushed", "V", [("24","PASS"),("49","FAIL"),(None,"UNKNOWN")]),
    500073: ("2312", "actuator", "N", [("200","PASS"),("485","PASS"),("520","FAIL"),(None,"UNKNOWN")]),
    500074: ("2312", "actuator", "m", [("0.25","PASS"),("0.31","FAIL"),(None,"UNKNOWN")]),
    500075: ("2312", "actuator", "1", [("0.25","PASS"),("0.3","FAIL"),(None,"UNKNOWN")]),
    500076: ("2312", "actuator", "s", [("61","FAIL"),("60","PASS"),(None,"UNKNOWN")]),
}

def normalize(design, owner, doc_id, variant, source):
    reg=design["registry"]
    item=reg["components"][owner]
    old=item["part"]
    design["component_graph"]["part_classes"].pop(old)
    design["component_graph"]["part_classes"][variant["part"]]=[owner]
    item.update(part=variant["part"],variant=variant["variant"])
    reg["documents"][doc_id].update(part=variant["part"],variant=variant["variant"],
        revision=source["revision"],sha256=source["sha256"],origin=source["uri"])
    design["source_pins"][doc_id]={k:source[k] for k in ("revision","sha256")}
    for key in item["states"]["normal"]["fact_ids"]:
        reg["facts"][key].update(part=item["part"],variant=item["variant"])
        approve(reg,key)
    item["locks"]=locks_for(reg,item["states"]["normal"]["fact_ids"])
    repin(design)

def identity(design, owner, unit, dimension, value):
    reg,dep=(design[k] for k in ("registry","dependency_graph"))
    reg["quantities"]["q.study-operand"]=q(unit,value,value,key="study-operand")
    reg["components"][owner]["states"]["normal"]["quantity_ids"].append("q.study-operand")
    reg["definitions"]["study-identity"]=dict(kind="relation",revision=1,author="fixture.author",
        description="Exact test-only authored scenario operand",relationships=[],invariants=[],
        roles={k:dict(dimension=dimension,kind="absolute",direction=direction,required=True)
               for k,direction in (("i","input"),("o","output"))})
    leaf(dep,"study-input","q.study-operand",unit,component=owner)
    derived(dep,"study-operand",unit,component=owner)
    relation(dep,"study-id","study-identity",{"i":"study-input","o":"study-operand"})
    dep["required_outputs"]["normal"].append("study-operand")
    design["adapters"]["study-identity"]=dict(kind="standard",version=1,operation="identity")

def case(cli, folder, number, sku, owner, unit, value, expected, catalog, record):
    slot=record["bindings"]["demand"]
    concept=catalog.records["concepts"][slot["concept"]]
    variant=catalog.records["variants"][record["selector"]["variants"][0]]
    source=record["sources"][0]
    blob=(Path(os.environ["EV2_EXPANSION_PDF_DIR"])/f"pololu-{sku}.html").read_bytes()
    assert sha256(blob).hexdigest()==source["sha256"]
    if sku=="4039":
        rails=deepcopy(DESIGNS["drive"])
        rails[0]=(rails[0][0],value or "24",rails[0][2])
        design,_,_,_,_=authored(cli,"drive",rails,folder)
        doc_id,operand="brushed.pdf","r0.l0.allocated"
    else:
        design,_=fixture(blob,"gold")
        doc_id="glideforce.html"
        if number==500073:
            load={None:"100","200":"100","485":"242.5","520":"260"}[value]
            design["registry"]["quantities"]["q.load"]=q("N",load,load,key="load")
            operand="actuator-force"
        else:
            identity(design,owner,unit,concept["dimension"],value or "0")
            operand="study-operand"
    normalize(design,owner,doc_id,variant,source)
    artifacts={doc_id:blob}
    path=put(folder/"exact.json",design)
    args=source_files(artifacts,folder)
    native=cli.call(EV1/"B6/cli.py","run",path,*args)
    if value:
        assert all(Fraction(n)==Fraction(value) for n in native["trace"]["values"][operand])
    overlay=dict(classifications=[dict(scope="component",subject=owner,conditions=slot["conditions"])],
        bindings=[dict(scope="component",subject=owner,concept=slot["concept"],role=slot["subject_role"],
           context=concept["context"],value=operand,origin="reviewed_derived",
           lineage_sha256=lineage_pin(native["trace"],operand))])
    row=dict(family="fixture-"+str(number),scope="component",subject=owner,scenario="normal",critical=True)
    req=dict(version="ev2.guided@1",open_requirements=["Fixture scope only; overall physical evidence remains open."],
         applications=[dict(pin=record["pin"],scope="component",subject=owner,scenario="normal",
                            bindings={"demand":operand if value else None})],
         coverage=[row|dict(state="selected",pins=[record["pin"]],reason="Test-only exact snapshot replay")])
    kw=dict(artifacts=artifacts,overlay=overlay,expected_census=dict(version="ev2.census@1",rows=[row]))
    kw["census_receipt"]=plan(catalog,design,req,**kw)["expected_census_subject"]
    p=plan(catalog,design,req,**kw)
    receipts={p["approval_subject"],p["overlay_review_subject"],record["review"]["receipt_sha256"]}
    report=run(catalog,design,application=req,trusted_receipts=receipts,**kw)
    got,=report["evaluations"]
    assert report["upstream"]==native and report["status"]=="blocked"
    assert got["outcome"]==expected,got
    return dict(outcome=got["outcome"],reason=got["reason"])

def main():
    paths=sorted((EV2/"pilot").glob("*/packs/*.json"))
    out={}
    cli=Cli()
    with TemporaryDirectory() as temp:
        for number,(sku,owner,unit,trials) in SPECS.items():
            catalog,record=reviewed(paths,ident(number))
            rows={}
            for i,(value,expected) in enumerate(trials):
                folder=Path(temp)/f"{number}-{i}"
                folder.mkdir()
                rows[str(value)]=case(cli,folder,number,sku,owner,unit,value,expected,catalog,record)
            out[str(number)]=rows
    print(json.dumps(out,indent=2,sort_keys=True))

if __name__=="__main__":
    main()
