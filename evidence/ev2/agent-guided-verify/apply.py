"""Independent explicit application trials with private PDFs and test-only receipts."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "Engineering-Verification/EV2/tests"))
from source_replay import (CASES, DEMAND, EV1, EV2, LIMIT, Catalog, PropagationCache,
                           build, lineage_pin, observation, observation_pin,
                           overlay_receipt, record_receipt, run, run_ev1)
from b3_fixtures import derived, leaf, relation
from b6_fixtures import repin
from fixtures import q
from guided import plan

# Index, exact fixture subject, EV1 PDF row id, part, variant, lo, hi, cell indices.
ROWS = {
    "actuator": (1,"brushed",0,"DRV8256","DRV8256P","4.5","48",[0,1]),
    "stepper_stage": (0,"stepper",2,"STSPIN820","STSPIN820","7","45",[0,1]),
    "motor_aux": (0,"bridge",4,"MC33926","MC33926","5","28",[0,1]),
    "can_node": (0,"din",6,"DDR-30","DDR-30G-5","9","36",[0,1]),
    "redundant_supply": (0,"redundancy",12,"DR-RDN20","DR-RDN20","21","28",[0,1]),
    "protected_can": (0,"efuse",8,"TPS2660","TPS26600","4.2","60",[0,1]),
    "battery_logger": (0,"buck",14,"R-78E","R-78E5.0-0.5","6","28",[1,3]),
}
LOGGER = [("battery","12",[("buck","0.08"),("charger","0")]),
          ("buck","5",[("sensor","0.02"),("logger","0.06")])]
GAPS = ["Exact pack chemistry, charger limits, BMS, storage and thermal evidence remain open."]
BATTERY_PIN = "EOM-R-200009@1"

def request(pin, subject, demand, limit, gaps=()):
    return {"version":"ev2.guided@1", "open_requirements":list(gaps), "applications":[
        {"pin":pin,"scope":"component","subject":subject,"scenario":"normal",
         "bindings":{"demand":demand,"limit":limit}}]}

def outcome(catalog, design, artifacts, overlay, selection, trust, cache, *, source_files=None,
            stale=False):
    prepared = plan(catalog, design, selection, artifacts=artifacts, overlay=overlay)
    trust = set(trust) | {prepared["overlay_review_subject"], prepared["approval_subject"]}
    if stale:
        selection = deepcopy(selection)
        selection["open_requirements"].append("New context requires another review.")
    args = dict(artifacts=artifacts, catalog_artifacts=source_files, overlay=overlay,
                application=selection, trusted_receipts=trust)
    report = run(catalog, design, **args)
    assert report == run(catalog, design, cache=cache, **args)
    item, = report["evaluations"]
    assert report["status"] == "blocked"
    return item, report, trust

def native_fixture(name, rails, change):
    rail, owner, row, part, variant, lo, hi, cells = ROWS[name]
    design, artifacts, _, _ = build(name, rails)
    rating = owner + ".rating"
    fact = design["registry"]["facts"][rating]
    catalog, obs, rule = observation(row, part, variant, fact["locator"], fact["property"],
                                     "recommended","continuous","V",(lo,hi),cells,demand=True)
    obs["subject"] = owner
    upstream = run_ev1(design, artifacts=artifacts)
    demand = f"r{rail}.l0.allocated"
    demand_context = obs["context"] | {"rating":"model_derived"}
    overlay = {"bindings":[
        dict(scope="component",subject=owner,value=rating,role="input_limit",concept=LIMIT,
             context=deepcopy(obs["context"]),origin="source_fact",property=fact["property"],observation=obs),
        dict(scope="component",subject=owner,value=demand,role="input_demand",concept=DEMAND,
             context=demand_context,origin="reviewed_derived",lineage_sha256=lineage_pin(upstream["trace"],demand)),
    ]}
    trust = {rule["review"]["receipt_sha256"],observation_pin(catalog.records["terms"]["TEST-TERM@1"],obs)}
    selection = request(rule["pin"],owner,demand,None if change=="missing" else rating,
                        GAPS if name=="battery_logger" else [])
    if change=="variant":
        overlay["bindings"][0]["context"]["variant"] = "AUDIT-OTHER@1"
    elif change=="role":
        overlay["bindings"][0]["role"] = "input_demand"
    elif change=="lineage":
        overlay["bindings"][1]["lineage_sha256"] = "0"*64
    elif change=="artifact":
        artifacts[owner+".pdf"] += b"stale"
    return catalog, design, artifacts, overlay, selection, trust

def native_cli(data, report):
    catalog, design, artifacts, overlay, selection, _ = data
    with TemporaryDirectory() as scratch:
        temp = Path(scratch)
        def put(name, payload):
            path = temp / name
            path.write_text(json.dumps(payload),encoding="utf-8")
            return str(path)
        opts = [put("design",design),put("application",selection),"--overlay",put("overlay",overlay)]
        sources = []
        for key, value in artifacts.items():
            path = temp / key
            path.write_bytes(value)
            sources.extend(["--source",f"{key}={path}"])
        pack_files = [put(f"pack{i}", pack) for i,pack in enumerate(catalog.packs.values())]
        opts += [a for path in pack_files for a in ("--pack",path)] + sources
        cli = [sys.executable,"-B",str(EV2/"ev2.py")]
        plan_cli = subprocess.check_output([*cli,"guided-plan",*opts])
        rebuilt = Catalog(Path(path).read_bytes() for path in pack_files)
        planned = plan(rebuilt,design,selection,artifacts=artifacts,overlay=overlay)
        assert json.loads(plan_cli)==planned
        opts += ["--trust",put("trust",sorted(data[-1] | {planned["approval_subject"],planned["overlay_review_subject"]}))]
        app = subprocess.run([*cli,"guided-run",*opts],capture_output=True)
        assert app.returncode == 1, app.stderr
        assert json.loads(app.stdout)["evaluations"][0]["outcome"] == "PASS"
        result = subprocess.check_output([*cli,"guided-export",*opts,"--design-only"])
        assert json.loads(result)==design
        exported = temp / "export"
        exported.write_bytes(result)
        native = subprocess.run([sys.executable,"-B",str(EV1/"B6/cli.py"),"run",str(exported),*sources],
                                capture_output=True)
        assert native.returncode==1 and json.loads(native.stdout)==report["upstream"],native.stderr
        changed = deepcopy(selection)
        changed["open_requirements"].append("Changed following review.")
        opts[1] = put("changed",changed)
        blocked = subprocess.run([*cli,"guided-export",*opts,"--design-only"],capture_output=True)
        assert blocked.returncode != 0 and not blocked.stdout, blocked

def battery_candidate():
    packs = [path.read_bytes() for path in sorted((EV2/"pilot").glob("*/packs/*.json"))]
    shipped = Catalog(packs)
    author = deepcopy(shipped.records["rules"][BATTERY_PIN])
    source = Path(os.environ["EV2_EDG_CHECKOUT"])/"edg/abstract_parts/Battery.py"
    pin = author["sources"][0]["sha256"]
    assert sha256(source.read_bytes()).hexdigest()==pin
    assert ".within(voltage + self.gnd.link().voltage)" in source.read_text().splitlines()[15]
    author["review"] = {"state":"reviewed","reviewer":"independent-software-fixture",
                       "reason":"Only for the exact synthetic same-reference voltage model in this audit."}
    author["review"]["receipt_sha256"] = record_receipt(author)
    amended = [json.dumps(pack | {"rules":[author if rule["pin"]==BATTERY_PIN else rule
                                         for rule in pack["rules"]]}).encode()
               if "rules" in pack else json.dumps(pack).encode() for pack in shipped.packs.values()]
    reviewed = Catalog(amended)
    scenarios = (("shipped","12","UNKNOWN"),("gold","12","PASS"),("poison","16","FAIL"),
                 ("missing","12","UNKNOWN"),("condition","12","N/A"))
    outcomes = {}
    for label, voltage, expected in scenarios:
        active = shipped if label=="shipped" else reviewed
        design, artifacts, _, _ = build("battery_logger",[("battery",voltage,LOGGER[0][2]),LOGGER[1]])
        registry, graph = design["registry"], design["dependency_graph"]
        registry["quantities"]["q.window"] = q("V","9","15",key="audit.window")
        registry["components"]["battery"]["states"]["normal"]["quantity_ids"].append("q.window")
        repin(design)
        leaf(graph,"logger.window.requirement","q.window",component="battery")
        for value, base in (("logger.output","r0.bus"),("logger.window","logger.window.requirement")):
            derived(graph,value,component="battery")
            relation(graph,value+".identity","identity",{"i":base,"o":value})
            graph["required_outputs"]["normal"].append(value)
        upstream = run_ev1(design,artifacts=artifacts)
        assert upstream["trace"]["values"]["logger.window"]==["9","15"]
        conditions = {"battery_basis":"matching_pack_state_temperature_and_reference",
                      "power_basis":"qualified_steady_state_dc"}
        overlay = {"classifications":[dict(scope="component",subject="battery",classes=["Battery"],
                          conditions=conditions | ({"power_basis":"pulse"} if label=="condition" else {}))],
                   "bindings":[]}
        for key,value in (("demand","logger.output"),("limit","logger.window")):
            slot = author["bindings"][key]
            context = active.records["concepts"][slot["concept"]]["context"] | {"conditions":conditions}
            overlay["bindings"].append(dict(scope="component",subject="battery",value=value,context=context,
                role=slot["subject_role"],concept=slot["concept"],origin="reviewed_derived",
                lineage_sha256=lineage_pin(upstream["trace"],value)))
        selection = request(BATTERY_PIN,"battery","logger.output",None if label=="missing" else "logger.window",GAPS)
        item, _, _ = outcome(active,design,artifacts,overlay,selection,
                              {author["review"]["receipt_sha256"]},PropagationCache(),
                              source_files={pin:source.read_bytes()})
        assert item["outcome"]==expected,item
        outcomes[label] = {"outcome":item["outcome"],"reason":item["reason"]}
    return outcomes

def main():
    profiles = {}
    for name, spec in ROWS.items():
        start = perf_counter()
        rail, _, _, _, _, _, hi, _ = spec
        rails = CASES.get(name,LOGGER)
        cache = PropagationCache()
        trials = (("gold","PASS"),("boundary","PASS"),("poison","FAIL"),("missing","UNKNOWN"))
        if name=="battery_logger":
            trials += tuple((label,"UNKNOWN") for label in ("stale","condition","variant","role","lineage","artifact")
                            if label!="condition")
        observed = {}
        for label, expected in trials:
            design_rails = deepcopy(rails)
            src, nominal, loads = rails[rail]
            voltage = str(int(hi)+1) if label=="poison" else hi if label=="boundary" else nominal
            design_rails[rail] = src,voltage,loads
            data = native_fixture(name,design_rails,label)
            item, report, _ = outcome(*data,cache,stale=label=="stale")
            assert item["outcome"]==expected,(name,label,item)
            observed[label] = {"outcome":item["outcome"],"reason":item["reason"]}
            if name=="battery_logger" and label=="gold":
                native_cli(data,report)
        profiles[name] = {"cases":observed,"wall_s":round(perf_counter()-start,3)}
    print(json.dumps({"profiles":profiles,"shipped_battery_rule":battery_candidate()},indent=2,sort_keys=True))

if __name__ == "__main__":
    main()
