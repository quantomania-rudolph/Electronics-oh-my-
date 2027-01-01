"""Exact repair controls and representative guided activation of shipped rules."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from apply import (CASES, EV2, EV1, LOGGER, Catalog, PropagationCache, build, lineage_pin,
                   native_fixture, outcome, plan, record_receipt, request, run, run_ev1)
from runtime import compare_bound_intervals
from test_source_check import ROWS

CASES_NUMERIC = [
    ("7","45","24","46","7"),("5","28","12","29","28"),
    ("4.5","5.5","5","3.3","4.5"),("2.8","5.5","3.3","2.7","2.8"),
    ("0.95","1.05","1","1.06","0.95"),("30","30","24","31","30"),
    ("4","4.2","4.1","4.31","4.2"),("2.8","3.2","3","2.7","2.8"),
    ("4.2","4.2","4.19","4.21","4.2"),("273.15","333.15","298.15","334.15","333.15"),
    ("9","9","8","10","9"),("7","28","12","6.5","7"),
]

def numeric(catalog):
    for i,(lo,hi,*points) in enumerate(CASES_NUMERIC,400001):
        rule = catalog.records["rules"][f"EOM-R-{i}@1"]
        assert rule["review"]["state"]=="candidate"
        expr = rule["expression"]["limit"]
        if "lo" in expr:
            from fractions import Fraction
            assert tuple(map(Fraction,(expr["lo"],expr["hi"]))) == tuple(map(Fraction,(lo,hi)))
        for point,expected in zip((*points,None),("PASS","FAIL","PASS","UNKNOWN"),strict=True):
            got,_ = compare_bound_intervals(rule,(point,point) if point else None,
                                            (lo,hi))
            assert got==expected,(i,point,got,expected)
    return 48

def reviewed(catalog, pin):
    record = deepcopy(catalog.records["rules"][pin])
    record["review"] = dict(state="reviewed",reviewer="independent-fixture",
                            reason="Synthetic scenario receipt for exact narrow comparison only.")
    record["review"]["receipt_sha256"] = record_receipt(record)
    packs = [json.dumps(pack|{"rules":[record if r["pin"]==pin else r for r in pack["rules"]]}).encode()
             if "rules" in pack else json.dumps(pack).encode() for pack in catalog.packs.values()]
    return Catalog(packs), record

def fixed_rule(catalog, suffix, name, owner, rail, trials):
    pin = f"EOM-R-{suffix}@1"
    applied,record = reviewed(catalog,pin)
    if name=="battery_logger":
        # Overlay a corrected row in process for this new test. Frozen artifacts stay unchanged.
        ROWS[14] = ("R-78E-0.5.pdf",1,"R-78E5.0-0.5 7-28 5 0.5 92 82 220",[(2,"7"),(3,"28")])
    results = {}
    for label,value,expected in trials:
        rails = deepcopy(CASES.get(name,LOGGER))
        src,_,consumers = rails[rail]
        rails[rail] = src,value,consumers
        design, artifacts, _, _ = build(name,rails)
        chosen_catalog = catalog if label=="shipped" else applied
        upstream = run_ev1(design,artifacts=artifacts)
        operand = f"r{rail}.l0.allocated"
        slot = record["bindings"]["demand"]
        context = deepcopy(chosen_catalog.records["concepts"][slot["concept"]]["context"])
        conditions = context["conditions"]
        overlay = dict(classifications=[dict(scope="component",subject=owner,conditions=conditions)],
                       bindings=[dict(scope="component",subject=owner,role=slot["subject_role"],
                          concept=slot["concept"],origin="reviewed_derived",value=operand,
                          context=context,lineage_sha256=lineage_pin(upstream["trace"],operand))])
        if label=="wrong-variant":
            overlay["bindings"][0]["context"] = context|{"variant":"AUDIT-WRONG@1"}
        selection = request(pin,owner,None if label=="missing" else operand,None)
        del selection["applications"][0]["bindings"]["limit"]
        source_artifacts = {src["sha256"]:blob for src in record["sources"] for blob in artifacts.values()
                            if sha256(blob).hexdigest()==src["sha256"]}
        item, report, _ = outcome(chosen_catalog,design,artifacts,overlay,selection,
                                  {record["review"]["receipt_sha256"]},PropagationCache(),
                                  source_files=source_artifacts)
        assert item["outcome"]==expected,(suffix,label,item)
        results[label] = dict(outcome=item["outcome"],reason=item["reason"])
    return results

def coverage_and_export():
    catalog,design,artifacts,overlay,selection,trust = native_fixture("actuator",CASES["actuator"],None)
    selected = selection["applications"][0]
    def row(family,scope,subject,state,is_critical,pins=()):
        return dict(family=family,scope=scope,subject=subject,scenario="normal",state=state,
                    critical=is_critical,pins=list(pins),reason="Fixture disclosure: "+state)
    selection["coverage"] = [
        row("rail_voltage","component",selected["subject"],"selected",True,[selected["pin"]]),
        row("bms","design","actuator","unresolved",True),
        row("communications","design","actuator","excluded",False),
    ]
    args = dict(artifacts=artifacts,overlay=overlay)
    proof = plan(catalog,design,selection,**args)
    trust |= {proof["approval_subject"],proof["overlay_review_subject"]}
    report = run(catalog,design,application=selection,trusted_receipts=trust,**args)
    assert report["evaluations"][0]["outcome"]=="PASS"
    assert "bms" in json.dumps(report["guided"]["open_critical_families"])
    assert {r["state"] for r in report["guided"]["coverage_inventory"]} == {"selected","unresolved","excluded"}
    omitted = deepcopy(selection)
    omitted["coverage"] = [row for row in omitted["coverage"] if row["family"]!="bms"]
    changed = run(catalog,design,application=omitted,trusted_receipts=trust,**args)
    assert changed["guided"]["approval_verified"] is False
    fresh = plan(catalog,design,omitted,**args)["approval_subject"]
    fresh_result = run(catalog,design,application=omitted,trusted_receipts=trust|{fresh},**args)
    hidden = not fresh_result["guided"]["open_critical_families"]
    assert hidden
    with TemporaryDirectory() as temp:
        path=Path(temp)
        def put(name,value):
            out=path/name
            out.write_text(json.dumps(value))
            return str(out)
        pack_paths = [put(f"pack{i}",pack) for i,pack in enumerate(catalog.packs.values())]
        cli_catalog = Catalog(Path(p).read_bytes() for p in pack_paths)
        cli_plan = plan(cli_catalog,design,selection,**args)
        cli_trust = trust|{cli_plan["approval_subject"],cli_plan["overlay_review_subject"]}
        source_paths = {}
        for doc, blob in artifacts.items():
            p=path/doc
            p.write_bytes(blob)
            source_paths[doc]=p
        command=[sys.executable,"-B",str(EV2/"ev2.py"),"guided-export",put("design",design)]
        common=["--overlay",put("overlay",overlay),"--design-only",
                *(arg for item in pack_paths for arg in ("--pack",item))]
        checks={}
        for label in ("authentic","absent","altered","missing-receipt","stale-receipt","inventory-removed"):
            paths = source_paths.copy()
            chosen = cli_trust.copy()
            if label=="absent":
                del paths["brushed.pdf"]
            if label=="altered":
                bad=path/"corrupt.pdf"
                bad.write_bytes(artifacts["brushed.pdf"]+b"x")
                paths["brushed.pdf"]=bad
            if label in ("missing-receipt","stale-receipt"):
                chosen.discard(cli_plan["approval_subject"])
                chosen.discard(proof["approval_subject"])
                if label=="stale-receipt":
                    chosen.add("0"*64)
            sources=[arg for doc,p in paths.items() for arg in ("--source",f"{doc}={p}")]
            trial = subprocess.run([*command,put("application",omitted if label=="inventory-removed" else selection),
                                    *common,*sources,"--trust",put("trust",sorted(chosen))],capture_output=True)
            checks[label]=trial.returncode
            if label=="authentic":
                assert trial.returncode==0 and json.loads(trial.stdout)==design,trial.stderr
                out=path/"exported"
                out.write_bytes(trial.stdout)
                native=subprocess.run([sys.executable,"-B",str(EV1/"B6/cli.py"),"run",str(out),*sources],
                                      capture_output=True)
                assert json.loads(native.stdout)==report["upstream"]
            else:
                assert trial.returncode!=0 and not trial.stdout, (label,trial.stderr)
    return dict(export=checks,hidden_after_fresh_review=hidden,hidden_report_status=fresh_result["status"])

def main():
    catalog=Catalog(p.read_bytes() for p in sorted((EV2/"pilot").glob("*/packs/*.json")))
    print(json.dumps(dict(numeric=numeric(catalog),coverage=coverage_and_export(),
        st=fixed_rule(catalog,400001,"stepper_stage","stepper",0,
                      [("gold","24","PASS"),("poison","46","FAIL"),("missing","24","UNKNOWN")]),
        nxp=fixed_rule(catalog,400002,"motor_aux","bridge",0,
                       [("gold","12","PASS"),("poison","29","FAIL"),("missing","12","UNKNOWN")]),
        can=fixed_rule(catalog,400003,"can_node","can",1,
                       [("gold","5","PASS"),("poison","3.3","FAIL"),("missing","5","UNKNOWN")]),
        logger=fixed_rule(catalog,400012,"battery_logger","buck",0,
                          [("shipped","7","UNKNOWN"),("adverse","6.5","FAIL"),("lower","7","PASS"),
                           ("gold","12","PASS"),("upper","28","PASS"),("over","29","FAIL"),
                           ("wrong-variant","6.5","UNKNOWN"),("missing","12","UNKNOWN")])),indent=2))

if __name__=="__main__":
    main()
