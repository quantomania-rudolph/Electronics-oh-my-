"""Author distinct fixture JSON, then evaluate through the public command lines."""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import argparse
import json
from hashlib import sha256
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
EV2 = HERE.parents[2] / "Engineering-Verification/EV2"
sys.path.insert(0,str(EV2/"tests"))
from source_replay import build, derived, relation, EV1
from test_source_check import ROWS
from b6_fixtures import repin
from fixtures import approve, locks_for
# Authoring receipt helpers have no public CLI equivalent for record/lineage.
from runtime import lineage_pin, record_receipt

ROWS[14] = ("R-78E-0.5.pdf",1,"R-78E5.0-0.5 7-28 5 0.5 92 82 220",[(2,"7"),(3,"28")])
DESIGNS = {
    "logger":[("pack","12.8",[("buck","0.10")]),("buck","5",[("sensor","0.06"),("loggerload","0.04")])],
    "drive":[("bench","24",[("brushed","0.40"),("controller","0.10")])],
    "can":[("bench","24",[("din","0.10")]),("din","5",[("shield","0.05"),("logic","0.02")])],
}
DISCOVERY = {
    "logger":("battery logger storage charge regulated converter wiring",
              ["battery.storage","battery.charge","battery.thermal","conversion.regulator","power.rail","battery.wiring"]),
    "drive":("motor driver VREF current regulation power",
             ["motor","power.rail","thermal"]),
    "can":("CAN interface VCC VIO termination regulated converter",
           ["communications","communications.protocol","conversion.regulator","power.rail"]),
}

def put(path, payload):
    path.write_text(json.dumps(payload,sort_keys=True),encoding="utf-8")
    return str(path)

class Cli:
    def __init__(self):
        self.calls=[]
    def call(self, script, *args, expected=(0,1)):
        started=perf_counter_ns()
        proc=subprocess.run([sys.executable,"-B",str(script),*map(str,args)],capture_output=True)
        self.calls.append(dict(command=Path(script).name+":"+str(args[0]), status=proc.returncode,
                               bytes=len(proc.stdout), ms=round((perf_counter_ns()-started)/1e6,3)))
        assert proc.returncode in expected,(args[0],proc.stderr.decode())
        return json.loads(proc.stdout) if proc.stdout else None

def source_files(artifacts, path):
    options=[]
    for doc, blob in artifacts.items():
        file=path/doc
        file.write_bytes(blob)
        options.extend(("--source",f"{doc}={file}"))
    return options

def add_aggregate_power(name, design):
    rail=0 if name=="drive" else 1
    dep=design["dependency_graph"]
    derived(dep,"study.aggregate_power","W")
    relation(dep,"study.power","input_power",{"v":f"r{rail}.bus","i":f"r{rail}.total","p":"study.aggregate_power"})
    dep["required_outputs"]["normal"].append("study.aggregate_power")
    return rail

def module_evidence(name, design, artifacts):
    private = Path(os.environ["EV2_REFERENCE_HTML_DIR"])
    registry = design["registry"]
    if name == "drive":
        file, doc_id, owner = "pololu-4039.html", "brushed.pdf", "brushed"
        identity, variant = "Pololu 4039 carrier", "Pololu-4039"
        digest = "2b58f3cfeb94957e1434eadbea626acb06cc5848bd57dde1fc9f049686dd828c"
        uri = "https://www.pololu.com/product/4039/specs"
    elif name == "can":
        file, doc_id, owner = "seeed-can-v1.2.html", "shield.html", "shield"
        identity, variant = "Seeed CAN-BUS Shield V1.2", "Seeed-CAN-Shield-V1.2"
        digest = "9f33f2c4359f58b1845edca08f92757be788c1de09a2ec9949792d0f6e7dd4b2"
        uri = "https://wiki.seeedstudio.com/CAN-BUS_Shield_V1.2/"
    else:
        return
    blob = (private/file).read_bytes()
    assert sha256(blob).hexdigest()==digest
    artifacts[doc_id] = blob
    document = dict(evidence_type="manufacturer",identity=identity,revision="snapshot-"+digest[:12],
                    sha256=digest,origin=uri,language="en",part=variant,variant=variant,
                    limitations="Exact purchased module operating reference in synthetic integration study.")
    registry["documents"][doc_id] = document
    design["source_pins"][doc_id] = {k:document[k] for k in ("revision","sha256")}
    old_part=registry["components"][owner]["part"]
    registry["components"][owner].update(part=variant,variant=variant)
    classes=design["component_graph"]["part_classes"]
    classes[old_part].remove(owner)
    if not classes[old_part]:
        del classes[old_part]
    classes.setdefault(variant,[]).append(owner)
    if name == "drive":
        fact_id = owner+".rating"
        registry["facts"][fact_id].update(part=variant,variant=variant,
            original_text="Minimum operating voltage 4.5 V; maximum operating voltage 48 V.",
            locator="General specifications, operating voltage rows and note 2",
            conditions="Positive regulated DC bench input. Excludes 48 V battery operation.")
        approve(registry,fact_id)
        registry["components"][owner]["locks"] = locks_for(registry,[fact_id])
    repin(design)

def authored(cli, name, rails, path, missing=False):
    design,artifacts,_,_=build(f"study-{name}",rails)
    module_evidence(name,design,artifacts)
    rail=add_aggregate_power(name,design)
    designpath=put(path/"design.json",design)
    sources=source_files(artifacts,path)
    if missing:
        sources=sources[:-2]
    native=cli.call(EV1/"B6/cli.py","run",designpath,*sources)
    return design,designpath,sources,native,rail

def checks(native):
    pack=native["b5"]
    return {k:v["status"] for k,v in (pack or {}).get("semantic",{}).get("checks",{}).items()}

def arithmetic_and_native(cli, root):
    outputs={}
    for name,rails in DESIGNS.items():
        summaries={}
        for label in ("gold","rail-poison","supply-poison","missing-pdf"):
            path=root/f"{name}-{label}"
            path.mkdir()
            altered=deepcopy(rails)
            if label=="rail-poison":
                i=0 if name=="drive" else 1
                owner,_=altered[i][2][1]
                altered[i][2][1]=(owner,{"drive":"1.10","logger":"1.00","can":"0.24"}[name])
            if label=="supply-poison":
                src,_,loads=altered[0]
                altered[0]=src,{"logger":"6.5","drive":"49","can":"37"}[name],loads
            _,_,_,native,rail=authored(cli,name,altered,path,label=="missing-pdf")
            vals=(native["trace"] or {}).get("values",{})
            summary=dict(upstream=native["status"], native_checks=checks(native),
                         current=vals.get(f"r{rail}.total"), power=vals.get("study.aggregate_power"))
            if label in ("gold","rail-poison"):
                expected = {"logger":("0.10","0.50","1.06","5.30"),"drive":("0.50","12","1.50","36"),
                            "can":("0.07","0.35","0.29","1.45")}[name]
                offset=2 if label=="rail-poison" else 0
                from fractions import Fraction
                assert all(Fraction(x)==Fraction(expected[offset]) for x in summary["current"])
                assert all(Fraction(x)==Fraction(expected[offset+1]) for x in summary["power"])
                ceiling=Decimal("0.25" if name=="can" else "1")
                summary["independent_budget"]=("within" if Decimal(expected[offset])<=ceiling else "over")
            if label=="gold":
                assert summary["native_checks"]["r0.l0"]=="PASS"
            if label=="supply-poison":
                assert summary["native_checks"]["r0.l0"]=="FAIL",summary
            if label=="missing-pdf":
                assert summary["current"] is None and not summary["native_checks"],summary
            summaries[label]=summary
        outputs[name]=summaries
    return outputs

def guided(cli, root, paths, located, name, pin, owner, rail, variants):
    assert pin in located
    packs=[json.loads(f.read_bytes()) for f in paths]
    base_rule=next(r for p in packs for r in p.get("rules",[]) if r["pin"]==pin)
    slot=base_rule["bindings"]["demand"]
    concept=next(c for p in packs for c in p.get("concepts",[]) if c["pin"]==slot["concept"])
    receipt_record=deepcopy(base_rule)
    receipt_record["review"]=dict(state="reviewed",reviewer="synthetic-fixture-operator",
                                   reason="Mechanism test only, no independent authorization.")
    receipt_record["review"]["receipt_sha256"]=record_receipt(receipt_record)
    options=[arg for f in paths for arg in ("--pack",str(f))]
    reviewed_paths=[]
    for i,p in enumerate(packs):
        if any(r["pin"]==pin for r in p.get("rules",[])):
            reviewed_paths.append(put(root/f"review-{name}-{i}.json",p|{"rules":[
                receipt_record if r["pin"]==pin else r for r in p["rules"]]}))
        else:
            reviewed_paths.append(str(paths[i]))
    reviewed=[arg for f in reviewed_paths for arg in ("--pack",f)]
    outcomes={}
    for label, voltage, expected in variants:
        folder=root/f"guided-{name}-{label}"
        folder.mkdir()
        rails=deepcopy(DESIGNS[name])
        source,_,loads=rails[rail]
        rails[rail]=(source,voltage,loads)
        design,designpath,sources,native,_=authored(cli,name,rails,folder)
        ops=options if label=="shipped" else reviewed
        context=concept["context"]
        value=f"r{rail}.l0.allocated"
        overlay=dict(classifications=[dict(scope="component",subject=owner,conditions=context["conditions"])],
                     bindings=[dict(scope="component",subject=owner,role=slot["subject_role"],concept=slot["concept"],
                                    value=value,origin="reviewed_derived",context=context,
                                    lineage_sha256=lineage_pin(native["trace"],value))])
        if label=="stale-lineage":
            overlay["bindings"][0]["lineage_sha256"]="0"*64
        selected=dict(pin=pin,scope="component",subject=owner,scenario="normal",
                      bindings={"demand":None if label=="missing" else value})
        family="conversion" if name=="logger" else "can_vcc"
        inventory=[dict(family=family,scope="component",subject=owner,scenario="normal",critical=True)]
        other="wiring" if name=="logger" else "termination"
        inventory.append(dict(family=other,scope="design",subject=design["component_graph"]["project_id"],
                              scenario="normal",critical=True))
        request=dict(version="ev2.guided@1",applications=[selected],open_requirements=[],
                     coverage=[inventory[0]|dict(state="selected",reason="Narrow fixture window",pins=[pin]),
                               inventory[1]|dict(state="unresolved",reason="No exact installed evidence",pins=[])])
        arguments=[designpath,put(folder/"application.json",request),*ops,*sources,
                   "--overlay",put(folder/"overlay.json",overlay),
                   "--census",put(folder/"census.json",dict(version="ev2.census@1",rows=inventory))]
        stage=cli.call(EV2/"ev2.py","guided-plan",*arguments)
        arguments+=["--census-receipt",stage["expected_census_subject"]]
        stage=cli.call(EV2/"ev2.py","guided-plan",*arguments)
        trust=[stage["approval_subject"],stage["overlay_review_subject"],receipt_record["review"]["receipt_sha256"]]
        arguments+=["--trust",put(folder/"TEST-ONLY-trust.json",trust)]
        source_sha=base_rule["sources"][0]["sha256"]
        evidence=folder/(owner+".pdf")
        runargs=arguments+["--catalog-source",f"{source_sha}={evidence}"]
        report=cli.call(EV2/"ev2.py","guided-run",*runargs)
        assert report==cli.call(EV2/"ev2.py","guided-run",*runargs)
        actual,=report["evaluations"]
        assert actual["outcome"]==expected,(label,actual)
        assert report["upstream"]==native and report["status"]=="blocked"
        if label=="gold":
            exported=cli.call(EV2/"ev2.py","guided-export",*arguments,"--design-only")
            assert exported==design
            assert cli.call(EV1/"B6/cli.py","run",put(folder/"exported.json",exported),*sources)==native
            altered_artifact=folder/"corrupt-catalog-source.pdf"
            altered_artifact.write_bytes(evidence.read_bytes()+b"x")
            rejected=cli.call(EV2/"ev2.py","guided-run",*arguments,
                              "--catalog-source",f"{source_sha}={altered_artifact}")
            assert rejected["upstream"]==native
            outcomes["tampered-catalog-copy-with-authentic-B6-copy"]={
                "outcome":rejected["evaluations"][0]["outcome"],
                "reason":rejected["evaluations"][0]["reason"]}
            both=[f"{owner}.pdf={altered_artifact}" if a.startswith(f"{owner}.pdf=") else a
                  for a in arguments]
            changed=cli.call(EV2/"ev2.py","guided-run",*both,
                             "--catalog-source",f"{source_sha}={altered_artifact}")
            assert changed["evaluations"][0]["outcome"]=="UNKNOWN"
            assert changed["upstream"]["status"]=="blocked"
            stale=list(arguments)
            stale[stale.index("--census-receipt")+1]="0"*64
            assert cli.call(EV2/"ev2.py","guided-run",*stale,expected=(2,)) is None
            outcomes["tampered-source"]={"outcome":"UNKNOWN",
                                        "reason":changed["evaluations"][0]["reason"]}
            outcomes["stale-census-receipt"]={"outcome":"REJECTED","exit":2}
        outcomes[label]=dict(outcome=actual["outcome"],reason=actual["reason"],
                             bound_state=actual["bindings"].get("demand",{}).get("state"))
    return outcomes

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--discovery-only",action="store_true")
    args=parser.parse_args()
    paths=sorted((EV2/"pilot").glob("*/packs/*.json"))
    command=EV2/"library.py"
    cli=Cli()
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        db=root/"catalog.sqlite"
        cli.call(command,"build",db,*(a for p in paths for a in ("--pack",str(p))))
        discovery={}
        for name,(query,families) in DISCOVERY.items():
            text=cli.call(command,"discover",db,query)
            named=cli.call(command,"discover",db,query,"--named",
                           *(a for f in families for a in ("--family",f)))
            discovery[name]=dict(text=[c["pin"] for c in text["cards"]],
                                 named={c["pin"]:c["title"] for c in named["cards"]})
        result=dict(discovery=discovery)
        if not args.discovery_only:
            result["native"]=arithmetic_and_native(cli,root)
            result["guided"]={
              "logger":guided(cli,root,paths,discovery["logger"]["named"],"logger","EOM-R-400012@1","buck",0,
                [("shipped","12.8","UNKNOWN"),("gold","12.8","PASS"),("poison","6.5","FAIL"),
                 ("missing","12.8","UNKNOWN"),("stale-lineage","12.8","UNKNOWN")]),

            }
        print(json.dumps(result|{"calls":cli.calls},indent=2,sort_keys=True))

if __name__=="__main__":
    main()
