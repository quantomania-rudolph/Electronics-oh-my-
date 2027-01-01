"""Count distinct sources and distinguish rule-bearing evidence from archival pins."""
from collections import Counter
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from index import Catalog

REPOS = {"edg": "https://github.com/BerkeleyHCI/PolymorphicBlocks",
         "fit": "https://github.com/rveen/fitcalc"}


def audit():
    pilot = ROOT / "pilot"
    catalog = Catalog(p.read_bytes() for p in sorted(pilot.glob("*/packs/*.json")))
    taxonomy = json.loads((ROOT / "taxonomy.json").read_bytes())["classification"]
    compiler_inputs = {}
    def put(digest, **fields):
        compiler_inputs.setdefault(digest, fields)
    comp = json.loads((pilot / "component/source-manifest.json").read_bytes())
    for file in [*comp["files"], *comp.get("references", [])]:
        put(file["sha256"], repository=comp["upstream"], revision=comp["revision"], path=file["path"])
    power = json.loads((pilot / "power/sources.json").read_bytes())
    for name, upstream in power.items():
        for path, file in upstream["files"].items():
            put(file["sha256"], repository=REPOS[name], revision=upstream["revision"], path=path)
    knowledge = pilot / "expansion/knowledge.json"
    if knowledge.exists():
        modern = json.loads(knowledge.read_bytes())["modern"]
        put(modern["license_sha256"], repository="https://github.com/NxRLab/ModernRobotics",
            revision="cbd41fdf0bf75dbd5e986d832ae14226964ff0ac", path="LICENSE")
    documents = {}
    for family in ("manufacturer", "expansion"):
        path = pilot / family / "sources.json"
        if path.exists():
            for doc in json.loads(path.read_bytes())["documents"].values():
                documents.setdefault(doc["sha256"], doc)
    rule_inputs = {cite["sha256"] for rule in catalog.records["rules"].values() for cite in rule["sources"]}
    other_inputs = {cite["sha256"] for rule in catalog.records["dependencies"].values() for cite in rule["sources"]}
    references = [cite for pack in catalog.packs.values() for row in pack["import"]["trace"]
                  for cite in [row["source"]]]
    for cite in references:
        url = urlsplit(cite["uri"])
        if url.netloc == "github.com":
            parts = url.path.strip("/").split("/")
            if len(parts) > 4 and parts[2] == "blob":
                put(cite["sha256"], repository="https://github.com/" + "/".join(parts[:2]),
                    revision=cite["revision"], path="/".join(parts[4:]))
    def classify(rows):
        return {pin: data | {"use": ("invariant" if pin in rule_inputs else "scaffold"
                                    if pin in other_inputs else "reference_or_rejected")}
                for pin, data in sorted(rows.items())}
    return {
        "catalog_sha256": catalog.summary["semantic_sha256"],
        "records": {kind: len(rows) for kind, rows in catalog.records.items()},
        "rule_signatures": len(catalog.duplicate_groups),
        "rule_sources_by_primary_family": dict(sorted(Counter(
            taxonomy[pin][0] for pin in catalog.records["rules"] if taxonomy.get(pin)
        ).items())),
        "rule_sources_by_category": dict(sorted(Counter(category for pin in catalog.records["rules"]
                                                        for category in taxonomy.get(pin, ())).items())),
        "repository_revisions": sorted({(row["repository"], row["revision"]) for row in compiler_inputs.values()}),
        "raw_repository_files": classify(compiler_inputs),
        "manufacturer_revisions": classify(documents),
        "trace_dispositions": dict(Counter(row["decision"] for pack in catalog.packs.values() for row in pack["import"]["trace"])),
    }


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True, indent=2))
