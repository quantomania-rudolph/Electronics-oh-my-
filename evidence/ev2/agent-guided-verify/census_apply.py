"""Retest expected census through real guided planning/run and exact sources."""
from copy import deepcopy
import json

from apply import CASES, EV2, Catalog, native_fixture, plan, run, run_ev1
from guided import export
from runtime import compare_bound_intervals

def census_trials():
    catalog, design, artifacts, overlay, base, receipts = native_fixture("actuator",CASES["actuator"],None)
    selected=base["applications"][0]
    def row(family,scope,subject,critical):
        return dict(family=family,scope=scope,subject=subject,scenario="normal",critical=critical)
    supply=row("rail_voltage","component",selected["subject"],True)
    bms=row("bms","design","actuator",True)
    exclusion=row("communications","design","actuator",False)
    expected=dict(version="ev2.census@1",rows=[supply,bms,exclusion|{
        "exclusion_reason":"The frozen actuator architecture has no communications bus."}])
    supply=supply|dict(state="selected",pins=[selected["pin"]],reason="Exact selected VM check")
    bms=bms|dict(state="unresolved",pins=[],reason="Installed BMS and exact limits unknown")
    exclusion=exclusion|dict(state="excluded",pins=[],reason=expected["rows"][2]["exclusion_reason"])
    base["coverage"]=[supply,bms,exclusion]
    args=dict(artifacts=artifacts,overlay=overlay,expected_census=expected)
    pin=plan(catalog,design,base,**args)["expected_census_subject"]
    native=run_ev1(design,artifacts=artifacts)
    def execution(submitted, options, current_catalog=catalog, current_design=design):
        checked=plan(current_catalog,current_design,submitted,**options)
        trust=receipts|{checked["approval_subject"],checked["overlay_review_subject"]}
        report=run(current_catalog,current_design,application=submitted,trusted_receipts=trust,**options)
        return report, trust
    verified=args|dict(census_receipt=pin)
    mutations={
        "intact": (base["coverage"],set()),
        "delete": ([supply,exclusion],{"missing"}),
        "demote": ([supply,bms|{"critical":False},exclusion],{"criticality_mismatch"}),
        "relabel": ([supply,bms|{"family":"other"},exclusion],{"missing","unexpected"}),
        "unauthorized-exclusion": ([supply,bms|{"state":"excluded"},exclusion],{"exclusion_unreviewed"}),
    }
    results={}
    for label,(rows,diagnostics) in mutations.items():
        submitted=base|{"coverage":rows}
        report, trust=execution(submitted,verified)
        guided=report["guided"]
        assert guided["approval_verified"] and guided["census_verified"]
        assert {k for k,v in guided["census_diagnostics"].items() if v}==diagnostics
        assert any(r["family"]=="bms" for r in guided["open_critical_families"])
        assert report["upstream"]==native and report["status"]=="blocked"
        assert report["evaluations"][0]["outcome"]=="PASS"
        if label=="intact":
            assert guided["coverage_status"]=="reconciled_census_scope"
            released=export(catalog,design,submitted,trusted_receipts=trust,**verified)
            assert released["design"]==design
            assert run_ev1(released["design"],artifacts=artifacts)==native
        else:
            assert guided["coverage_status"]=="mismatch"
        results[label]=dict(status=guided["coverage_status"],diagnostics=sorted(diagnostics),
                            outcome=report["evaluations"][0]["outcome"])
    reversed_expected=expected|{"rows":list(reversed(expected["rows"]))}
    order, _=execution(base|{"coverage":list(reversed(base["coverage"]))},
                       verified|{"expected_census":reversed_expected})
    original, _=execution(base,verified)
    assert order==original
    results["ordering"]="equivalent"
    absent,_=execution(base,args)
    assert absent["guided"]["coverage_status"]=="unassessed" and absent["status"]=="blocked"
    results["absent-receipt"]="unassessed"
    other_packs=Catalog([*(json.dumps(p).encode() for p in catalog.packs.values()),
                         *(p.read_bytes() for p in sorted((EV2/"pilot/manufacturer/packs").glob("*.json")))])
    modified=deepcopy(CASES["actuator"])
    source,_,loads=modified[0]
    modified[0]=source,"23",loads
    _,different_graph,_,_,_,_=native_fixture("actuator",modified,None)
    invalid={
        "duplicate-expected": (base,verified|{"expected_census":expected|{"rows":[*expected["rows"],expected["rows"][0]]}},catalog,design),
        "duplicate-submitted": (base|{"coverage":[supply,bms,bms,exclusion]},verified,catalog,design),
        "invalid-expected-subject": (base,verified|{"expected_census":expected|{"rows":[expected["rows"][1]|{"subject":"absent"}]}},catalog,design),
        "invalid-expected-scenario": (base,verified|{"expected_census":expected|{"rows":[expected["rows"][1]|{"scenario":"absent"}]}},catalog,design),
        "invalid-submitted-subject": (base|{"coverage":[supply,bms|{"subject":"absent"},exclusion]},verified,catalog,design),
        "invalid-submitted-scenario": (base|{"coverage":[supply,bms|{"scenario":"absent"},exclusion]},verified,catalog,design),
        "wrong-graph-lock": (base,verified,catalog,different_graph),
        "wrong-catalog-pin": (base,verified,other_packs,design),
        "stale-receipt": (base,verified|{"census_receipt":"0"*64},catalog,design),
    }
    for label,(submission,options,selected_catalog,selected_design) in invalid.items():
        try:
            execution(submission,options,selected_catalog,selected_design)
        except ValueError as exc:
            results[label]=str(exc)
        else:
            raise AssertionError(label)
    return results

def source_trials():
    catalog=Catalog(p.read_bytes() for p in sorted((EV2/"pilot").glob("*/packs/*.json")))
    assert len(catalog.records["rules"])==42
    grouped=[pin for group in catalog.duplicate_groups.values() for pin in group]
    new = {f"EOM-R-{n}@1" for n in range(400013,400017)}
    assert all(any(set(group)=={pin} for group in catalog.duplicate_groups.values()) for pin in new)
    assert set(grouped)==set(catalog.records["rules"])
    ranges=(("31536000","31536000","2592000","31622400","31536000"),
            ("14","14.4","14.2","14.41","14"),
            ("278.15","323.15","298.15","277.15","323.15"),
            ("3.3","3.3","2.0","3.31","3.3"))
    out={}
    for n,(lo,hi,*points) in enumerate(ranges,400013):
        pin=f"EOM-R-{n}@1"
        rule=catalog.records["rules"][pin]
        assert rule["review"]["state"]=="candidate"
        assert (rule["expression"]["limit"]["lo"],rule["expression"]["limit"]["hi"])==(lo,hi)
        got=[compare_bound_intervals(rule,(point,point) if point else None,(lo,hi))[0] for point in [*points,None]]
        assert got==["PASS","FAIL","PASS","UNKNOWN"],(n,got)
        out[pin]=got
    return out

if __name__=="__main__":
    print(json.dumps(dict(census=census_trials(),numeric=source_trials()),indent=2,sort_keys=True))
