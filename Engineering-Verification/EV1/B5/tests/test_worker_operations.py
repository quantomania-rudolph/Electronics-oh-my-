"""Worker-only policy and replay regressions."""
from copy import deepcopy
from dataclasses import replace
import unittest

from checks import digest, plain
from operations import report_requests, request_id, request_queue, review_dispositions
from test_worker_checks import assembled, run, verdict

NOW = "2026-12-29T12:00:00Z"
LATER = "2026-12-30T12:00:00Z"


def review(report, target="voltage", *, target_kind="check", kind="exception"):
    row = (report.semantic["checks"] if target_kind == "check"
           else report.semantic["coverage"]["manifest"])[target]
    record = {"id": "rv", "target_kind": target_kind, "target": target,
              "subject_digest": row["digest"], "scenario": "normal", "revision": 1,
              "kind": kind, "author": "fixture.author", "reason": "Fixture scope only",
              "expires": LATER}
    note_digest = digest("ev1-b5-review-subject-v1", record)
    record["reviews"] = [
        {"role": role, "reviewer": "fixture." + role, "note_digest": note_digest,
         "decision": "approve", "at": NOW} for role in ("reviewer", "overseer")]
    return record


def request():
    return {"key": "buck.mode", "question": "Which fixture operating mode applies?", "owner": "fixture.owner",
            "severity": "material", "contact": "fixture contact record", "component": "buck",
            "source": "Fixture guide", "blocked_paths": [["check", "voltage"]],
            "origin": "fixture.req", "initial_state": "request_needed", "resolution": None}


def event(identity, kind, at):
    return {"id": identity, "request": request_id("buck.mode"), "kind": kind, "at": at,
            "actor": "fixture.owner", "note": f"Recorded fixture {kind}"}


class WorkerDispositions(unittest.TestCase):
    def test_altered_reports_are_rejected_even_with_fresh_outer_digest(self):
        fixture = assembled("12")
        report = run(fixture)
        for mutate in (
            lambda body: body["checks"]["voltage"].update(status="FAIL"),
            lambda body: body["coverage"]["manifest"]["vin_expected"].update(intent="stub"),
            lambda body: body.update(gate="BLOCKED"),
        ):
            body = plain(report.semantic)
            mutate(body)
            forged = replace(report, semantic=body, digest=digest("ev1-b5-report-v1", body))
            with self.assertRaisesRegex(ValueError, "UNISSUED_REPORT"):
                review_dispositions(forged, [], as_of=NOW)
            with self.assertRaisesRegex(ValueError, "UNISSUED_REPORT"):
                list(report_requests(fixture[0], forged))

    def test_reviewed_raw_fail_kept(self):
        report = run(assembled("6"))
        before = report.json()
        record = review(report)
        self.assertEqual(review_dispositions(report, [record], as_of=NOW)["rv"]["status"], "APPROVED")
        self.assertEqual(verdict(report), ("FAIL", "VIOLATION_PROVED"))
        self.assertEqual(report.semantic["gate"], "BLOCKED")
        self.assertEqual(report.json(), before)

    def test_evidence_only_edit_invalidates_review(self):
        original = run(assembled("6"))
        def replace_evidence(data, _physical, _dependency):
            data["documents"]["buck.evm"]["limitations"] += " Fixture context restated."
            from b2_fixtures import rebind
            rebind(data)
        revised = run(assembled("6", edit=replace_evidence))
        self.assertEqual(verdict(original), verdict(revised))
        self.assertNotEqual(original.digest, revised.digest)
        self.assertEqual(review_dispositions(revised, [review(original)], as_of=NOW)["rv"]["status"], "STALE")

    def test_rule_and_condition_edits_invalidate_review(self):
        fixture = assembled("6", guard=1)
        report = run(fixture)
        record = review(report)
        fixture[2]["rules"]["vin"]["revision"] = fixture[2]["checks"]["voltage"]["revision"] = 2
        self.assertEqual(review_dispositions(run(fixture), [record], as_of=NOW)["rv"]["status"], "STALE")
        self.assertEqual(review_dispositions(run(assembled("6", guard=0)), [record], as_of=NOW)["rv"]["status"],
                         "STALE")

    def test_topology_only_edit_invalidates_review(self):
        before = run(assembled("6"))
        def rename_net(_data, physical, _dependency):
            physical["nets"]["new_rail"] = physical["nets"].pop("rail")
        revised = run(assembled("6", edit=rename_net))
        self.assertEqual(verdict(before), verdict(revised))
        self.assertEqual(review_dispositions(revised, [review(before)], as_of=NOW)["rv"]["status"], "STALE")

    def test_expired_and_independence(self):
        report = run(assembled("6"))
        record = review(report)
        self.assertEqual(review_dispositions(report, [record], as_of=LATER)["rv"]["status"], "EXPIRED")
        record["reviews"][1]["reviewer"] = record["reviews"][0]["reviewer"]
        with self.assertRaisesRegex(ValueError, "REVIEW_INDEPENDENCE"):
            review_dispositions(report, [record], as_of=NOW)

    def test_critical_requirement_cannot_be_waived_by_advisory_rule(self):
        def critical(data, _physical, _dependency):
            data["requirements"]["vin_requirement"]["severity"] = "critical"
        fixture = assembled("6", edit=critical)
        fixture[2]["rules"]["vin"]["severity"] = "advisory"
        report = run(fixture)
        self.assertEqual(review_dispositions(report, [review(report)], as_of=NOW)["rv"]["status"], "INELIGIBLE")

    def test_intentional_stub_review_vs_accidental_omission(self):
        fixture = assembled("12")
        original = fixture[2]["coverage"]["vin_expected"]
        fixture[2]["coverage"]["not_installed"] = dict(original, target="additional", intent="stub")
        report = run(fixture)
        record = review(report, "not_installed", target_kind="coverage", kind="stub")
        one = deepcopy(record)
        one["reviews"].pop()
        self.assertEqual(review_dispositions(report, [one], as_of=NOW)["rv"]["status"], "REVIEW_REQUIRED")
        self.assertEqual(review_dispositions(report, [record], as_of=NOW)["rv"]["status"], "APPROVED")
        self.assertEqual(report.semantic["gate"], "BLOCKED")
        fixture[2]["coverage"]["not_installed"]["intent"] = "expected"
        accidental = run(fixture)
        self.assertEqual(accidental.semantic["coverage"]["manifest"]["not_installed"]["status"], "MISSING_CHECK")
        self.assertEqual(review_dispositions(accidental, [record], as_of=NOW)["rv"]["status"], "STALE")

    def test_note_edit_invalidates_approvals(self):
        report = run(assembled("6"))
        record = review(report)
        record["reason"] = "Changed without repeating reviews"
        self.assertEqual(review_dispositions(report, [record], as_of=NOW)["rv"]["status"], "REVIEW_REQUIRED")


class WorkerRequests(unittest.TestCase):
    def test_dedupe_and_three_day_schedule_with_reply(self):
        first = request()
        second = dict(first, origin="extra", blocked_paths=[["quantity", "q.mode"]])
        sent = event("evt.sent", "sent", "2026-12-26T12:00:00Z")
        response = event("evt.reply", "reply", NOW)
        queue = request_queue([second, first], [sent, sent], as_of=NOW)
        item, = queue["requests"].values()
        self.assertEqual(item["origins"], ("extra", "fixture.req"))
        self.assertEqual(item["blocked_paths"], (("check", "voltage"), ("quantity", "q.mode")))
        self.assertEqual(item["follow_up_at"], NOW)
        self.assertTrue(item["follow_up_due"])
        self.assertEqual(len(queue["events"]), 1)
        queue = request_queue([first, second], [sent, response, response], as_of=NOW)
        item, = queue["requests"].values()
        self.assertEqual((item["state"], item["replied_at"], item["follow_up_due"]), ("replied", NOW, False))
        self.assertEqual(len(queue["events"]), 2)

    def test_followup_replay_and_duplicate_block(self):
        sent = event("evt.sent", "sent", "2026-12-26T12:00:00Z")
        follow = event("evt.follow", "follow_up", NOW)
        queue = request_queue([request()], [sent, follow, follow], as_of=NOW)
        item, = queue["requests"].values()
        self.assertEqual(item["follow_up_at"], "2027-01-01T12:00:00Z")
        self.assertFalse(item["follow_up_due"])
        with self.assertRaisesRegex(ValueError, "FOLLOW_UP_NOT_DUE"):
            request_queue([request()], [sent, follow, dict(follow, id="evt.duplicate")], as_of=NOW)
        reply = event("evt.reply", "reply", NOW)
        with self.assertRaisesRegex(ValueError, "REQUEST_TRANSITION"):
            request_queue([request()], [sent, reply, follow], as_of=NOW)
        with self.assertRaisesRegex(ValueError, "REQUEST_TRANSITION"):
            request_queue([request()], [sent, dict(sent, id="evt.duplicate")], as_of=NOW)

    def test_states_unset_available_legacy_undated(self):
        for state in ("unset", "available_elsewhere", "sent_no_response"):
            with self.subTest(state=state):
                queue = request_queue([dict(request(), initial_state=state)], [], as_of=NOW)
                item, = queue["requests"].values()
                self.assertEqual(item["state"], state)
                self.assertIsNone(item["follow_up_at"])
        legacy = dict(request(), initial_state="sent_no_response")
        with self.assertRaisesRegex(ValueError, "FOLLOW_UP_NOT_DUE"):
            request_queue([legacy], [event("evt.follow", "follow_up", NOW)], as_of=NOW)

    def test_dedup_conflict_and_out_of_order_events(self):
        first = request()
        with self.assertRaisesRegex(ValueError, "REQUEST_DEDUPE_CONFLICT"):
            request_queue([first, dict(first, question="Other question")], [], as_of=NOW)
        sent = event("evt.sent", "sent", NOW)
        reply = event("evt.reply", "reply", "2026-12-29T11:59:59Z")
        with self.assertRaisesRegex(ValueError, "EVENT_TIME_ORDER"):
            request_queue([first], [sent, reply], as_of=NOW)
