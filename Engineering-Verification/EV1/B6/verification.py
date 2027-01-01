"""B6 orchestration API. Design input is data. Only trusted Python callers register code."""
from collections.abc import Mapping
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version as package_version
from pathlib import Path
import sys

import checks
import component_graph
import dependency_graph
import external
import interchange
import operations
import propagation
import registry
from checks import canonical_json, plain
from interchange import (MAX_ARTIFACT, bounded_read, detached, shape, sha, version)
from operations import report_requests, request_queue, review_dispositions, timestamp

DESIGN_FIELDS = ("schema_version", "registry", "component_graph", "dependency_graph",
                 "check_pack", "scenario", "adapters", "source_pins", "external_models")
MAX_TOTAL_ARTIFACT = 96 * 1024 * 1024
_OMITTED = object()


def migrate(design, *, target_version):
    """Explicit migration entry point. V1 is the first published B6 bundle schema."""
    version(target_version, "migration target")
    data = detached(design)
    if type(data) is not dict:
        raise ValueError("RECORD_SHAPE: design")
    version(data.get("schema_version"), "design")
    shape(data, DESIGN_FIELDS, ("uncertainty",), at="design")
    return data


def _source_states(snapshot, pins, artifacts):
    docs = snapshot.data["documents"]
    if type(pins) is not dict or pins.keys() != docs.keys():
        raise ValueError("SOURCE_PIN_INVENTORY")
    if not isinstance(artifacts, Mapping) or artifacts.keys() - docs.keys():
        raise ValueError("SOURCE_ARTIFACT_INVENTORY")
    if sum(len(blob) for blob in artifacts.values() if type(blob) is bytes) > MAX_TOTAL_ARTIFACT:
        raise ValueError("SOURCE_ARTIFACT_TOTAL_LIMIT")
    states = {}
    for doc_id, doc in sorted(docs.items()):
        pin = pins[doc_id]
        shape(pin, ("revision", "sha256"), at=doc_id)
        sha(pin["sha256"], doc_id)
        if any(pin[key] != doc[key] for key in ("revision", "sha256")):
            raise ValueError(f"SOURCE_PIN_REGISTRY_MISMATCH: {doc_id}")
        states[doc_id] = dict(pin, origin=doc["origin"], evidence_type=doc["evidence_type"],
                              state=external._pinned(pin["sha256"], artifacts.get(doc_id),
                                                     MAX_ARTIFACT, doc_id))
    return states


def _adapters(snapshot, graph, specs, custom):
    if type(specs) is not dict or not isinstance(custom, Mapping):
        raise ValueError("ADAPTER_INVENTORY")
    definitions = {item["definition"]["id"] for item in graph.data["relations"].values()}
    if specs.keys() != definitions:
        raise ValueError("ADAPTER_DECLARATIONS_MUST_MATCH_RELATION_DEFINITIONS")
    selected = {}
    for definition, spec in sorted(specs.items()):
        shape(spec, ("kind", "version"), ("operation", "roles", "digest"), at=definition)
        version_number = spec["version"]
        if type(version_number) is not int or version_number <= 0:
            raise ValueError(f"ADAPTER_VERSION: {definition}")
        if spec["kind"] == "standard":
            shape(spec, ("kind", "version", "operation"), ("roles",), at=definition)
            adapter = propagation.standard_adapter(snapshot, definition, spec["operation"], spec.get("roles"))
        elif spec["kind"] == "custom":
            shape(spec, ("kind", "version", "digest"), at=definition)
            sha(spec["digest"], definition)
            adapter = custom.get(definition)
            if (type(adapter) is not propagation.Adapter or adapter.definition_id != definition
                    or adapter.operation != "custom" or adapter.digest != spec["digest"]
                    or adapter.definition_digest != propagation._definition_digest(snapshot, definition)):
                raise ValueError(f"UNAPPROVED_CUSTOM_ADAPTER: {definition}")
        else:
            raise ValueError(f"ADAPTER_KIND: {definition}")
        if adapter.version != version_number:
            raise ValueError(f"ADAPTER_VERSION: {definition}")
        selected[definition] = adapter
    return selected


def _code_lock():
    modules = (interchange, external, registry, component_graph, dependency_graph, propagation, checks, operations)
    paths = {module.__name__: Path(module.__file__) for module in modules}
    paths["verification"] = Path(__file__)
    paths["cli"] = Path(__file__).with_name("cli.py")
    return {name: sha256(bounded_read(path)).hexdigest() for name, path in paths.items()}


def _tuple_records(mapping):
    return [{"key": list(key), "value": value} for key, value in sorted(mapping.items())]


def _prepare(design, artifacts, custom):
    data = migrate(design, target_version=1)
    snapshot = registry.RegistrySnapshot.from_data(data["registry"])
    physical = component_graph.ComponentGraph.from_data(snapshot, data["component_graph"])
    graph = dependency_graph.DependencyGraph.from_data(snapshot, physical, data["dependency_graph"])
    checks._validate(graph, detached(data["check_pack"]))
    scenario = data["scenario"]
    if type(scenario) is not str or scenario not in snapshot.data["scenarios"]:
        raise ValueError("SCENARIO")
    uncertainty = data.get("uncertainty", "interval")
    if uncertainty not in ("interval", "affine"):
        raise ValueError("UNCERTAINTY")
    adapters = _adapters(snapshot, graph, data["adapters"], custom)
    sources = _source_states(snapshot, data["source_pins"], artifacts)
    subject = {"design_sha256": external.sha256_payload(data), "scenario": scenario,
               "graphs": {"registry": snapshot.digest, "component": physical.digest, "dependency": graph.digest}}
    requests = external.requests(data["external_models"], subject)
    try:
        yaml_version = package_version("PyYAML")
    except PackageNotFoundError:
        yaml_version = None
    lock = dict(subject, schema_version=1, code_sha256=_code_lock(), python=sys.version.split()[0],
                pyyaml=yaml_version, source_pins=data["source_pins"],
                adapters={key: item.digest for key, item in adapters.items()},
                request_digests={key: item["request_digest"] for key, item in requests.items()})
    manifest = {"schema_version": 1, "audit_lock": lock, "lock_sha256": external.sha256_payload(lock),
                "source_artifacts": sources, "external_requests": requests,
                "status": "blocked" if any(item["state"] != "verified" for item in sources.values()) else "valid"}
    return data, graph, adapters, manifest


def validate(design, *, artifacts=None, custom=None):
    """Validate all authored contracts without executing propagation."""
    return _prepare(design, {} if artifacts is None else artifacts, {} if custom is None else custom)[3]


def plan(design, *, artifacts=None, custom=None):
    """Return a structural plan even when evidence is missing."""
    data, graph, _, manifest = _prepare(design, {} if artifacts is None else artifacts,
                                        {} if custom is None else custom)
    scenario = data["scenario"]
    coverage = dict(graph.coverage(scenario))
    coverage["obligations"] = _tuple_records(coverage["obligations"])
    relations = {rid: {"incidence": graph.declared_incidence(rid),
                       "guard_reads": graph.guard_reads(rid),
                       "guard_state": graph.guard_state(rid, scenario),
                       "source": relation["source"]}
                 for rid, relation in graph.data["relations"].items()}
    return plain(dict(manifest, plan={"dependencies": graph.dependencies(scenario),
                                      "relations": relations, "coverage": coverage,
                                      "physical": graph.component_graph.coverage(scenario)}))


def run(design, *, artifacts=None, custom=None, submissions=None,
        workflow=_OMITTED, expected_lock=_OMITTED, cache=None):
    """Execute B1–B5 and attach external and operational evidence."""
    data, graph, adapters, manifest = _prepare(design, {} if artifacts is None else artifacts,
                                               {} if custom is None else custom)
    if expected_lock is not _OMITTED:
        lock = detached(expected_lock)
        if type(lock) is not dict:
            raise ValueError("RECORD_SHAPE: audit lock")
        if canonical_json(lock) != canonical_json(manifest["audit_lock"]):
            raise ValueError("AUDIT_LOCK_MISMATCH")
    if workflow is _OMITTED:
        workflow = None
    else:
        workflow = detached(workflow)
        shape(workflow, ("as_of", "notes", "events"), at="workflow")
        timestamp(workflow["as_of"])
        if any(type(workflow[key]) is not list for key in ("notes", "events")):
            raise ValueError("WORKFLOW_LISTS")
    submissions = {} if submissions is None else submissions
    requests = manifest["external_requests"]
    if not isinstance(submissions, Mapping) or submissions.keys() - requests.keys():
        raise ValueError("EXTERNAL_SUBMISSION_INVENTORY")
    total_results = sum(len(entry[1]) for entry in submissions.values()
                        if type(entry) is tuple and len(entry) == 2 and type(entry[1]) is bytes)
    if total_results > MAX_TOTAL_ARTIFACT:
        raise ValueError("EXTERNAL_RESULT_TOTAL_LIMIT")
    results = {key: external.assess(req, submissions.get(key), manifest["source_artifacts"])
               for key, req in requests.items()}
    output = dict(manifest, external_results=results, qualification="not_evaluated",
                  b5=None, trace=None, workflow=None, workflow_sha256=None)
    if manifest["status"] == "blocked":
        output["blockers"] = ["SOURCE_EVIDENCE_UNVERIFIED"]
    else:
        report, trace = checks.run_with_trace(graph, data["scenario"], adapters, data["check_pack"],
                                               uncertainty=data.get("uncertainty", "interval"), cache=cache)
        blocked = list(report.semantic["blockers"])
        if trace["incomplete"]:
            blocked.append("PROPAGATION_INCOMPLETE")
        if any(item["state"] != "complete" for item in results.values()):
            blocked.append("EXTERNAL_MODEL_UNRESOLVED")
        specs = list(report_requests(graph, report))
        operational = {"request_specs": specs}
        if workflow is not None:
            operational.update(dispositions=review_dispositions(report, workflow["notes"], as_of=workflow["as_of"]),
                               queue=request_queue(specs, workflow["events"], as_of=workflow["as_of"]))
        output.update(b5={"digest": report.digest, "semantic": report.semantic}, blockers=blocked,
                      trace={key: trace[key] for key in ("values", "provenance", "cycles", "missing_outputs",
                                                       "numerical_complete", "enclosure_method")},
                      workflow=operational,
                      workflow_sha256=external.sha256_payload(workflow) if workflow is not None else None)
    output["status"] = "blocked" if output["blockers"] else "declared_checks_satisfied"
    output = plain(output)
    return dict(output, report_sha256=external.sha256_payload(output))


def report(design, **kwargs):
    """Report only from a fresh trusted execution. Serialized reports are never accepted."""
    return run(design, **kwargs)


def diff(before, after, *, artifacts=None, after_artifacts=None, custom=None, after_custom=None):
    """Compare validated design sections with stable JSON Pointer paths."""
    old, _, _, left = _prepare(before, {} if artifacts is None else artifacts,
                                {} if custom is None else custom)
    new, _, _, right = _prepare(after, {} if after_artifacts is None else after_artifacts,
                                 {} if after_custom is None else after_custom)
    changes = []

    def compare(a, b, path):
        if type(a) is dict and type(b) is dict:
            for key in sorted(a.keys() | b.keys()):
                child = path + "/" + key.replace("~", "~0").replace("/", "~1")
                if key not in a:
                    changes.append({"path": child, "op": "add", "after": b[key]})
                elif key not in b:
                    changes.append({"path": child, "op": "remove", "before": a[key]})
                else:
                    compare(a[key], b[key], child)
        elif canonical_json(a) != canonical_json(b):
            changes.append({"path": path, "op": "replace", "before": a, "after": b})

    compare(old, new, "")
    return {"schema_version": 1, "before_lock": left["lock_sha256"],
            "after_lock": right["lock_sha256"], "changes": changes,
            "before_sources": left["source_artifacts"], "after_sources": right["source_artifacts"],
            "status": "blocked" if "blocked" in (left["status"], right["status"]) else "valid"}
