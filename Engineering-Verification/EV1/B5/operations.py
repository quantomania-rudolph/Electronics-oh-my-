"""Independent B5 review dispositions and offline request history."""
from datetime import datetime, timedelta, timezone
import re

from checks import SEVERITIES, _verified_report, digest, plain
from component_graph import _choice, _freeze, _id, _need, _shape, _text
from propagation import _source_context

UTC_SECOND = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", re.ASCII)
SHA256 = re.compile(r"[0-9a-f]{64}", re.ASCII)


def timestamp(value):
    if type(value) is not str or not UTC_SECOND.fullmatch(value):
        raise ValueError("timestamps must be explicit YYYY-MM-DDTHH:MM:SSZ")
    instant = datetime.fromisoformat(value)
    if instant.year > 9998:
        raise ValueError("timestamp exceeds scheduling range")
    return instant


def review_dispositions(report, records, *, as_of):
    """Evaluate immutable candidate notes independently of raw semantic report."""
    semantic = _verified_report(report)
    now = timestamp(as_of)
    dispositions = {}
    for record in records:
        _shape(record, ("id", "target_kind", "target", "subject_digest", "scenario", "revision",
                        "kind", "author", "reason", "expires", "reviews"), (), "review")
        identity = record["id"]
        _id(identity, "review.id")
        _need(identity not in dispositions, "DUPLICATE_REVIEW", identity)
        for field in ("target", "scenario", "author"):
            _id(record[field], identity)
        _text(record["reason"], identity)
        _need(type(record["subject_digest"]) is str and SHA256.fullmatch(record["subject_digest"]),
              "SUBJECT_DIGEST", identity)
        _need(type(record["revision"]) is int and record["revision"] > 0, "REVISION", identity)
        kind = record["kind"]
        _choice(kind, ("exception", "stub", "unused", "not_applicable"),
                       "DISPOSITION_KIND", identity)
        target_kind = record["target_kind"]
        _choice(target_kind, ("check", "coverage"), "TARGET_KIND", identity)
        expires = timestamp(record["expires"])
        reviews = record["reviews"]
        _need(type(reviews) is list and len(reviews) <= 2, "REVIEW_SHAPE", identity)
        subject = {key: record[key] for key in record if key != "reviews"}
        note_digest = digest("ev1-b5-review-subject-v1", subject)
        roles, reviewers = set(), {record["author"]}
        approved = True
        reviewed_at = {}
        for review in reviews:
            _shape(review, ("role", "reviewer", "note_digest", "decision", "at"), (), identity)
            role = review["role"]
            _choice(role, ("reviewer", "overseer"), "REVIEW_ROLE", identity)
            _id(review["reviewer"], identity)
            _need(role not in roles and review["reviewer"] not in reviewers, "REVIEW_INDEPENDENCE", identity)
            roles.add(role)
            reviewers.add(review["reviewer"])
            decision = review["decision"]
            _choice(decision, ("approve", "reject"), "REVIEW_DECISION", identity)
            reviewed_at[role] = timestamp(review["at"])
            approved &= (decision == "approve" and review["note_digest"] == note_digest
                         and reviewed_at[role] <= now)
        if len(reviewed_at) == 2:
            approved &= reviewed_at["reviewer"] <= reviewed_at["overseer"]
        target = (semantic["checks"] if target_kind == "check"
                  else semantic["coverage"]["manifest"]).get(record["target"])
        status = "APPROVED" if approved and len(roles) == 2 else "REVIEW_REQUIRED"
        if target is None or record["scenario"] != semantic["context"]["scenario"] or (
                record["subject_digest"] != target["digest"]
                or record["revision"] != (target["rule"]["revision"] if target_kind == "check" else 1)):
            status = "STALE"
        elif now >= expires:
            status = "EXPIRED"
        elif target_kind == "coverage":
            if kind not in ("stub", "unused") or target["intent"] != kind:
                status = "INELIGIBLE"
        elif not ((kind == "not_applicable" and target["status"] == "N/A")
                  or (kind == "exception" and target["status"] == "FAIL"
                      and target["severity"] != "critical")):
            status = "INELIGIBLE"
        detached = plain(record)
        detached["reviews"].sort(key=lambda decision: decision["role"])
        dispositions[identity] = {"status": status, "note_digest": note_digest, "record": detached}
    return _freeze(dict(sorted(dispositions.items())))


def registry_requests(graph):
    """Import B1 request metadata. A state without timestamps stays undated."""
    data = graph.registry.data
    for key, record in sorted(data["information_requests"].items()):
        statuses = {"open": "request_needed", "sent": "sent_no_response",
                    "replied": "replied", "closed": "closed"}
        availability = [data["quantities"][qid].get("availability", {})
                        for qid in record["quantity_ids"]]
        candidates = sorted({item["candidate_source"] for item in availability if "candidate_source" in item})
        state = statuses[record["status"]]
        if state == "request_needed" and candidates and all(
                item.get("state") == "available_unbound" for item in availability):
            state = "available_elsewhere"
        document = data["documents"].get(record.get("document_id"))
        yield {"key": record["dedupe_key"], "question": record["question"], "owner": record["owner"],
               "severity": record["severity"], "contact": record.get("contact"),
               "component": record.get("component_id"),
               "source": document["origin"] if document else ("; ".join(candidates) or None),
               "blocked_paths": [["quantity", qid] for qid in record["quantity_ids"]]
                                + [["registry", bid] for bid in record["blocked_ids"]],
               "origin": key, "initial_state": state, "resolution": record.get("resolution")}


def request_id(key):
    _id(key, "request.key")
    return "rq." + digest("ev1-b5-request-id-v1", key)


STATES = ("unset", "available_elsewhere", "request_needed", "sent_no_response", "replied", "closed")


def _request_specs(specs):
    queue = {}
    origins = {}
    for spec in specs:
        _shape(spec, ("key", "question", "owner", "severity", "contact", "component", "source",
                      "blocked_paths", "origin", "initial_state", "resolution"), (), "request")
        key = request_id(spec["key"])
        for field in ("owner", "origin"):
            _id(spec[field], key)
        for field in ("question", "source", "contact", "resolution"):
            if field == "question" or spec[field] is not None:
                _text(spec[field], key)
        if spec["component"] is not None:
            _id(spec["component"], key)
        _choice(spec["severity"], SEVERITIES, "REQUEST_SEVERITY", key)
        _choice(spec["initial_state"], STATES, "REQUEST_STATE", key)
        _need(spec["initial_state"] not in ("replied", "closed") or spec["resolution"] is not None,
              "REQUEST_RESOLUTION", key)
        paths = spec["blocked_paths"]
        _need(type(paths) is list and bool(paths), "BLOCKED_PATHS", key)
        for path in paths:
            _need(type(path) is list and len(path) >= 2, "BLOCKED_PATH", key)
            for segment in path:
                _id(segment, key)
        metadata = {field: spec[field] for field in spec if field not in ("blocked_paths", "origin")}
        item = queue.setdefault(key, dict(metadata, blocked_paths=set()))
        _need(all(item[field] == value for field, value in metadata.items()),
              "REQUEST_DEDUPE_CONFLICT", key)
        item["blocked_paths"].update(tuple(path) for path in paths)
        origins.setdefault(key, set()).add(spec["origin"])
    for key, item in queue.items():
        item["origins"] = sorted(origins[key])
        item["blocked_paths"] = sorted(item["blocked_paths"])
        item.update(state=item["initial_state"], sent_at=None, replied_at=None, last_contact_at=None,
                    follow_up_at=None, follow_up_due=False)
    return queue


def request_queue(specs, events, *, as_of):
    """Fold explicit, externally recorded events. Makes no external contact.

    Reuse the original specs/event history on replay. For legacy imported
    sent/replied states no timestamp or follow-up is inferred.
    """
    now = timestamp(as_of)
    queue = _request_specs(specs)
    history = {}
    last_at = {}
    for event in events:
        _shape(event, ("id", "request", "kind", "at", "actor", "note"), (), "request.event")
        event_id = event["id"]
        _id(event_id, "request.event")
        _id(event["actor"], event_id)
        _text(event["note"], event_id)
        if event_id in history:
            _need(history[event_id] == event, "EVENT_ID_CONFLICT", event_id)
            continue
        key = event["request"]
        _need(type(key) is str and key in queue, "UNKNOWN_REQUEST", event_id)
        item = queue[key]
        when = timestamp(event["at"])
        _need(last_at.get(key, datetime.min.replace(tzinfo=timezone.utc)) <= when <= now,
              "EVENT_TIME_ORDER", event_id)
        state, action = item["state"], event["kind"]
        _need(type(action) is str, "REQUEST_EVENT_KIND", event_id)
        transitions = {
            "locate": (("unset", "request_needed"), "available_elsewhere"),
            "request": (("unset", "available_elsewhere"), "request_needed"),
            "sent": (("request_needed",), "sent_no_response"),
            "follow_up": (("sent_no_response",), "sent_no_response"),
            "reply": (("sent_no_response",), "replied"),
            "close": (("unset", "available_elsewhere", "request_needed", "sent_no_response", "replied"), "closed"),
        }
        _need(action in transitions and state in transitions[action][0], "REQUEST_TRANSITION", event_id)
        if action == "follow_up":
            last = item["last_contact_at"]
            _need(last is not None and timestamp(last) + timedelta(days=3) <= when, "FOLLOW_UP_NOT_DUE", event_id)
        if action == "sent":
            _need(item["contact"] is not None, "REQUEST_CONTACT_MISSING", event_id)
            item["sent_at"] = event["at"]
        if action in ("sent", "follow_up"):
            item["last_contact_at"] = event["at"]
        if action == "reply":
            item["replied_at"] = event["at"]
        if action in ("reply", "close"):
            item["resolution"] = event["note"]
        item["state"] = transitions[action][1]
        last_at[key] = when
        history[event_id] = dict(event)

    for item in queue.values():
        if item["state"] == "sent_no_response" and item["last_contact_at"] is not None:
            due = timestamp(item["last_contact_at"]) + timedelta(days=3)
            item["follow_up_at"] = due.isoformat().replace("+00:00", "Z")
            item["follow_up_due"] = now >= due
    return _freeze({"schema_version": 1, "as_of": as_of, "requests": dict(sorted(queue.items())),
                    "events": list(history.values())})


def report_requests(graph, report):
    """Link report blockers to existing B1 requests or create unset queue specs."""
    semantic = _verified_report(report)
    scope = semantic["context"]
    _need(scope["dependency_graph_digest"] == graph.digest, "REQUEST_REPORT_SCOPE", "requests")
    scenario = scope["scenario"]
    registry = graph.registry.data
    specs = {spec["origin"]: spec for spec in registry_requests(graph)}
    upstream = graph.coverage(scenario)
    values = graph.data["values"]
    requests_by_subject = {}
    for rid, request in registry["information_requests"].items():
        if request["status"] != "closed":
            for target in (*request["quantity_ids"], *request["blocked_ids"]):
                requests_by_subject.setdefault(target, set()).add(rid)

    def linked(*subjects):
        return {rid for subject in subjects for rid in requests_by_subject.get(subject, ())}

    def quantity_requests(qid):
        quantity = registry["quantities"][qid]
        source = quantity["source"]
        reference = (source["id"] if source["type"] == "request"
                     else quantity.get("availability", {}).get("request_id"))
        pending = linked(qid)
        if reference is not None and registry["information_requests"][reference]["status"] != "closed":
            pending.add(reference)
        return pending

    def value_requests(frontier, trace=None):
        pending, visited = set(), set()
        frontier = list(frontier)
        while frontier:
            vid = frontier.pop()
            if vid in visited or vid not in values:
                continue
            visited.add(vid)
            pending.update(linked(vid))
            source = values[vid]["source"]
            if source["kind"] == "quantity":
                qid = source["id"]
                pending.update(quantity_requests(qid))
                _, unresolved = _source_context(graph.registry, qid, scenario)
                for condition_id in unresolved:
                    pending.update(quantity_requests(condition_id))
            else:
                for relation in (*upstream["producers"][vid], *upstream["possible_producers"][vid]):
                    pending.update(linked(relation))
                    frontier.extend(graph.declared_incidence(relation)["inputs"].values())
                    frontier.extend(graph.guard_reads(relation))
            provenance = (trace or {}).get(vid, {}).get("provenance") or {}
            for qid in provenance.get("blocking_context_conditions", ()):
                pending.update(quantity_requests(qid))
        return pending

    def route(path, pending, question, *, owner="unassigned", severity="material",
              component=None, source=None):
        for rid in sorted(pending):
            specs[rid]["blocked_paths"].append(path)
        if not pending:
            identity = path if path[0] == "obligation" else [scenario, path]
            yield {"key": "gap." + digest("ev1-b5-unmapped-gap-v1", identity),
                   "question": question, "owner": owner, "severity": severity, "contact": None,
                   "component": component, "source": source, "blocked_paths": [path],
                   "origin": path[-1], "initial_state": "unset", "resolution": None}

    check_requests = {}
    requirement_requests = {}
    for check_id, raw in semantic["checks"].items():
        if raw["status"] != "UNKNOWN":
            continue
        pending = linked(check_id) | value_requests(raw["inputs"], raw["inputs"])
        check_requests[check_id] = pending
        requirement_id = raw["binding"].get("requirement")
        if requirement_id is not None:
            requirement_requests.setdefault(requirement_id, set()).update(pending)
        requirement = registry["requirements"].get(requirement_id, {})
        yield from route(["check", check_id], pending,
                         f"What applicable input or evidence resolves {raw['diagnostic']} on {check_id}?",
                         owner=requirement.get("owner", "unassigned"), severity=raw["severity"],
                         component=raw["binding"]["component"], source=raw["rule"]["source"])

    coverage = semantic["coverage"]
    for requirement_id, item in coverage["requirements"].items():
        if item["status"] == "CONSUMED_BY_CHECK":
            continue
        req = registry["requirements"][requirement_id]
        pending = linked(requirement_id) | quantity_requests(req["quantity_id"])
        if "margin_id" in req:
            pending.update(quantity_requests(req["margin_id"]))
        pending.update(requirement_requests.get(requirement_id, ()))
        component = req["scope"]["id"] if req["scope"]["level"] in ("component", "port") else None
        yield from route(["requirement", scenario, requirement_id], pending,
                         f"What check or evidence covers requirement {requirement_id}?",
                         owner=req["owner"], severity=req["severity"], component=component, source=req["source"])
    for quantity_id, component in coverage["unconsumed_state_inputs"]:
        path = ["input", scenario, quantity_id]
        if component is not None:
            path.append(component)
        yield from route(path, quantity_requests(quantity_id),
                         f"Where is the required input {quantity_id} consumed?", component=component)
    for value_id in coverage["missing_outputs"]:
        yield from route(["output", scenario, value_id], value_requests([value_id]),
                         f"What binding or evidence supplies required output {value_id}?",
                         component=values.get(value_id, {}).get("component_id"))
    for manifest_id, item in coverage["manifest"].items():
        if (not item["required"] or item["intent"] != "expected"
                or item["status"] not in {"MISSING_CHECK", "MISSING_VALUE_DECLARATION",
                                          "VALUE_ROLE_MISMATCH", "VALUE_UNAVAILABLE"}):
            continue
        target = item["target"]
        pending = linked(manifest_id, target)
        if item["kind"] == "check":
            pending.update(check_requests.get(target, ()))
        else:
            pending.update(value_requests([target]))
        yield from route(["manifest", scenario, manifest_id], pending,
                         f"What resolves {item['status']} for required coverage of {target}?")

    for obligation in coverage["obligations"]:
        if obligation["status"] == "bound":
            continue
        kind, owner, category, definition = (
            obligation[key] for key in ("kind", "owner", "category", "definition"))
        path = ["obligation", scenario, kind, owner, category, definition]
        if "request_id" in obligation:
            specs[obligation["request_id"]]["blocked_paths"].append(path)
            continue
        target = obligation["target_id"]
        mapped = linked(definition, target)
        if category == "invariants":
            mapped.update(check_requests.get(target, ()))
        elif target in graph.data["relations"]:
            mapped.update(value_requests(graph.declared_incidence(target)["inputs"].values()))
            mapped.update(value_requests(graph.guard_reads(target)))
        requirement = registry["requirements"].get(owner, {}) if kind == "requirement" else {}
        definition_record = registry["definitions"][definition]
        yield from route(path, mapped, f"What evidence or binding resolves {definition} for {owner}?",
                         owner=requirement.get("owner", definition_record["author"]),
                         severity=requirement.get("severity", "material"),
                         component=owner if kind == "component" else None,
                         source=requirement.get("source", definition_record["description"]))
    yield from specs.values()
