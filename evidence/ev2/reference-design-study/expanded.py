"""Expanded-pin study scoring and exact-source conditional application."""
from contextlib import closing
from copy import deepcopy
import csv
from fractions import Fraction
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from study import Cli, DESIGNS, EV1, EV2, HERE, authored, repin, put, approve, locks_for
from guided import plan, export
from index import Catalog
from library import Library
from runtime import compare_bound_intervals, lineage_pin, record_receipt, run

LEGACY=HERE.parent/"agent-guided-verify"
sys.path.insert(0,str(LEGACY))
from discover import TERMS, assess

def ident(number):
    return f"EOM-R-{number}@1"

def score_legacy(cli, db):
    with (LEGACY/"RELEVANCE-FREEZE.tsv").open() as handle:
        labels={r["pin"]:r for r in csv.DictReader(handle,delimiter="\t")}
    book=json.loads((LEGACY/"families.json").read_text())
    with closing(Library(db)) as lib:
        named={name:sorted({n["id"] for f in doc["eligible"] for n in lib.browse(TERMS[f])["categories"]}|{"thermal"})
               for name,doc in book.items()}
    def families(card,name):
        pin=card["pin"]
        if pin==ident(500001) and name in {"stepper_stage","can_node","redundant_supply"}:
            return {"rail_current"}
        if pin==ident(500005) and name=="redundant_supply":
            return {"rail_voltage"}
        if pin in labels:
            row=labels[pin]
            return set(row["families"].split(",")) if name in row["designs"].split(",") else set()
        return {assess(card,name)}
    out={}
    for name,doc in book.items():
        rows={}
        for mode,options in (("text",[]),("named",["--named",*(a for f in named[name] for a in ("--family",f))])):
            response=cli.call(EV2/"library.py","discover",db,doc["query"],*options)
            eligible,critical=set(doc["eligible"]),set(doc["critical"])
            pins={c["pin"]:sorted(families(c,name)&eligible) for c in response["cards"]}
            found={family for values in pins.values() for family in values}
            rows[mode]=dict(cards=pins,missing=sorted(eligible-found),critical_missing=sorted(critical-found),
                            transport=cli.calls[-1])
        out[name]=rows
    return out

def reviewed(paths, pin):
    records=[]
    changed=[]
    for path in paths:
        payload=json.loads(path.read_bytes())
        for rule in payload.get("rules",[]):
            if rule["pin"]==pin:
                rule["review"]={"state":"reviewed","reviewer":"fixture-only","reason":"Software protocol control"}
                rule["review"]["receipt_sha256"]=record_receipt(rule)
                records.append(rule)
        changed.append(json.dumps(payload).encode())
    record,=records
    return Catalog(changed),record

def ddr_current(cli, root, paths):
    pin=ident(500001)
    catalog,record=reviewed(paths,pin)
    result={}
    for label, branch, expected in (("gold","0.02","PASS"),("poison","5.96","FAIL"),
                                     ("missing","0.02","UNKNOWN"),("wrong-source","0.02","UNKNOWN")):
        folder=root/label
        folder.mkdir()
        rails=deepcopy(DESIGNS["can"])
        rails[1][2][1]=("logic",branch)
        design,_,sources,_,_=authored(cli,"can",rails,folder)
        docs=design["registry"]["documents"]
        component=design["registry"]["components"]["din"]
        fact=design["registry"]["facts"]["din.rating"]
        # Preserve approved source bytes while aligning this exact variant identity.
        assert docs["din.pdf"]["variant"]=="DDR-30G-5" and component["variant"]=="DDR-30G-5"
        docs["din.pdf"]["part"]=component["part"]=fact["part"]="DDR-30G-5"
        classes=design["component_graph"]["part_classes"]
        classes["DDR-30G-5"]=classes.pop("DDR-30")
        approve(design["registry"],"din.rating")
        component["locks"]=locks_for(design["registry"],["din.rating"])
        value="r1.total"
        design["dependency_graph"]["values"][value]["component_id"]="din"
        repin(design)
        staged=put(folder/"normalized.json",design)
        artifact={arg.split("=",1)[0]:Path(arg.split("=",1)[1]).read_bytes() for arg in sources if "=" in arg}
        native=cli.call(EV1/"B6/cli.py","run",staged,*sources)
        trace=native["trace"]
        assert all(Fraction(x)==Fraction("6.01" if label=="poison" else "0.07") for x in trace["values"][value])
        slot=record["bindings"]["demand"]
        context=catalog.records["concepts"][slot["concept"]]["context"]
        overlay={"classifications":[dict(scope="component",subject="din",conditions=slot["conditions"])],
                 "bindings":[dict(scope="component",subject="din",value=value,role=slot["subject_role"],
                    context=context,concept=slot["concept"],origin="reviewed_derived",
                    lineage_sha256=lineage_pin(trace,value))]}
        row=dict(family="converter-output",scope="component",subject="din",scenario="normal",critical=True)
        req=dict(version="ev2.guided@1",open_requirements=["Module thermal and line derating remain unverified physically."],
                 applications=[dict(pin=pin,scope="component",subject="din",scenario="normal",
                                    bindings={"demand":None if label=="missing" else value})],
                 coverage=[row|dict(state="selected",pins=[pin],reason="Synthetic exact module current control")])
        opts=dict(artifacts=artifact,overlay=overlay,expected_census=dict(version="ev2.census@1",rows=[row]))
        p=plan(catalog,design,req,**opts)
        opts["census_receipt"]=p["expected_census_subject"]
        p=plan(catalog,design,req,**opts)
        receipts={p["approval_subject"],p["overlay_review_subject"],record["review"]["receipt_sha256"]}
        if label=="wrong-source":
            opts["artifacts"]=artifact|{"din.pdf":artifact["din.pdf"]+b"x"}
        report=run(catalog,design,application=req,trusted_receipts=receipts,**opts)
        got,=report["evaluations"]
        assert got["outcome"]==expected,(label,got)
        assert report["status"]=="blocked"
        if label=="gold":
            released=export(catalog,design,req,trusted_receipts=receipts,**opts)["design"]
            result_path=put(folder/"replay.json",released)
            assert cli.call(EV1/"B6/cli.py","run",result_path,*sources)==report["upstream"]==native
        result[label]=dict(outcome=got["outcome"],reason=got["reason"],bounds=trace["values"][value])
    return result

def numeric(catalog):
    cases={500073:[("200","PASS"),("485","PASS"),("520","FAIL")],
           500074:[("0.25","PASS"),("0.31","FAIL")],
           500075:[("61/244","PASS"),("60/200","FAIL"),("60/240","PASS")],
           500076:[("61","FAIL"),("60","PASS")]}
    out={}
    for number, rows in cases.items():
        rule=catalog.records["rules"][ident(number)]
        assert rule["review"]["state"]=="candidate"
        limit=rule["expression"]["limit"]
        for value,wanted in [*rows,(None,"UNKNOWN")]:
            actual,_=compare_bound_intervals(rule,(value,value) if value else None,(limit["lo"],limit["hi"]))
            assert actual==wanted,(number,value,actual,wanted)
            out.setdefault(ident(number),{})[str(value)]=actual
    return out

def main():
    paths=sorted((EV2/"pilot").glob("*/packs/*.json"))
    catalog=Catalog(p.read_bytes() for p in paths)
    cli=Cli()
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        db=root/"index.sqlite"
        cli.call(EV2/"library.py","build",db,*(a for f in paths for a in ("--pack",f)))
        original=score_legacy(cli,db)
        actuator={}
        for label,opts in (("text",[]),("named",["--named","--family","study.retrospective",
                                                     "--family","mechanical.geometry","--family","mechanical.strength"])):
            result=cli.call(EV2/"library.py","discover",db,"Glideforce axial force lever stroke duty actuator",*opts)
            actuator[label]=[c["pin"] for c in result["cards"]]
        out=dict(original=original,actuator=actuator,numeric=numeric(catalog),
                 inventory={"rules":len(catalog.records["rules"]),"distinct":len(catalog.duplicate_groups)},
                 application=ddr_current(cli,root,paths),calls=cli.calls)
        print(json.dumps(out,indent=2,sort_keys=True))

if __name__=="__main__":
    main()
