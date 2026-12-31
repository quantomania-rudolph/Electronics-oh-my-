"""Focused worker regressions for the public B6 API and actual CLI subprocess."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from b3_fixtures import derived, identity, leaf, q, relation, role, template
from b4_fixtures import blocked_and_independent, cycle_and_independent, unknown_and_independent
from b6_fixtures import SECTORS, add_external, bundle, repin, source_chain_bundle, vertical
from checks import canonical_json
from operations import request_id
from interchange import MAX_DEPTH, loads
from propagation import Interval, custom_adapter
import verification as api

CLI = Path(api.__file__).with_name("cli.py")


def identity_bundle():
    return bundle(*identity(), {"identity": ("identity", None)})


def output_bytes(value):
    return canonical_json(value).encode("ascii")


def pinned_result(body):
    data = output_bytes(body)
    return sha256(data).hexdigest(), data


def double_voltage(inputs):
    return {"output": inputs["input"] * Interval(2, 2)}


class B6Contract(unittest.TestCase):
    def test_roundtrip_cold_output_and_lock(self):
        design = identity_bundle()
        encoded = output_bytes(design)
        loaded = loads(encoded)
        baseline = api.run(loaded)
        self.assertEqual(baseline, api.report(design, expected_lock=baseline["audit_lock"]))
        self.assertEqual(baseline["trace"]["values"]["load"], ["12", "14"])
        body = dict(baseline)
        self.assertEqual(body.pop("report_sha256"), sha256(output_bytes(body)).hexdigest())
        self.assertEqual(api.migrate(loaded, target_version=1), design)
        self.assertEqual(api.diff(design, loaded)["changes"], [])
        changed = deepcopy(design)
        changed["uncertainty"] = "affine"
        self.assertEqual(api.diff(design, changed)["changes"],
                         [{"path": "/uncertainty", "op": "add", "after": "affine"}])
        with self.assertRaisesRegex(ValueError, "AUDIT_LOCK_MISMATCH"):
            api.run(changed, expected_lock=baseline["audit_lock"])

    def test_yaml_equivalence_and_rejection(self):
        import yaml

        design = identity_bundle()
        encoded = yaml.safe_dump(design, allow_unicode=True).encode()
        self.assertEqual(api.run(design), api.run(loads(encoded, format="yaml")))
        for text, error in ((b"a: 1\na: 2", "DUPLICATE_KEY"),
                            (b"a: &anchor []\nb: *anchor", "YAML_ALIAS"),
                            (b"a: !!python/name:os.system ''", "YAML_ALIAS"),
                            (b"a: 1.1", "JSON_DATA_REQUIRED")):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, error):
                loads(text, format="yaml")

    def test_bad_schema_and_duplicate_json(self):
        with self.assertRaisesRegex(ValueError, "DUPLICATE_KEY"):
            loads(b'{"relations":{"id":1,"id":2}}')
        with self.assertRaisesRegex(ValueError, "STRUCTURE_LIMIT"):
            loads(b"[" * (MAX_DEPTH + 2) + b"0" + b"]" * (MAX_DEPTH + 2))
        with self.assertRaisesRegex(ValueError, "EXACT_DECIMAL"):
            loads(b'{"x":NaN}')
        design = identity_bundle()
        design["schema_version"] = 2
        with self.assertRaisesRegex(ValueError, "explicit migration"):
            api.validate(design)
        with self.assertRaisesRegex(ValueError, "migration target"):
            api.migrate(design, target_version=2)

    def test_duplicate_ids_in_stage_array(self):
        design = identity_bundle()
        design["dependency_graph"]["required_outputs"]["normal"] *= 2
        with self.assertRaisesRegex(ValueError, "DUPLICATE"):
            api.validate(design)

    def test_unknown_adapter_and_version(self):
        design = identity_bundle()
        adapter = design["adapters"]["identity"]
        adapter["version"] = 2
        with self.assertRaisesRegex(ValueError, "ADAPTER_VERSION"):
            api.plan(design)
        adapter.update(version=1, operation="arbitrary.call")
        with self.assertRaisesRegex(ValueError, "unsupported standard operation"):
            api.validate(design)

    def test_source_boundaries_on_three_sectors(self):
        for sector, (doc, component, fact, _, _, _) in SECTORS.items():
            with self.subTest(sector=sector):
                design = vertical(sector)
                self.assertEqual(design["registry"]["facts"][fact]["document_id"], doc)
                self.assertEqual(design["registry"]["quantities"]["q.demand"]["source"]["type"], "assumption")
                plan = api.plan(design)
                self.assertEqual(plan["plan"]["relations"]["allocate"]["source"]["kind"], "assumption")
                self.assertEqual(plan["plan"]["relations"]["allocate"]["incidence"]["outputs"], {"o": "rail.copy"})
                self.assertEqual(plan["plan"]["physical"]["qualification"], "not_evaluated")
                self.assertEqual(plan["source_artifacts"][doc]["state"], "missing")
                result = api.run(design, artifacts={doc: b"wrong PDF"})
                self.assertEqual(result["source_artifacts"][doc]["state"], "hash_mismatch")
                self.assertIsNone(result["b5"])
                self.assertEqual(result["blockers"], ["SOURCE_EVIDENCE_UNVERIFIED"])
                self.assertEqual(design["check_pack"]["checks"]["rail"]["component"], component)
                design["source_pins"][doc]["revision"] = "wrong"
                with self.assertRaisesRegex(ValueError, "SOURCE_PIN_REGISTRY_MISMATCH"):
                    api.validate(design)

    def test_missing_or_malformed_source_trace(self):
        for locator in ("", 42, None):
            design = vertical("motion")
            fact = design["registry"]["facts"]["motor.vm"]
            if locator is None:
                del fact["locator"]
            else:
                fact["locator"] = locator
            with self.subTest(locator=locator), self.assertRaisesRegex(ValueError, "locator"):
                api.validate(design)

    def test_source_backed_plan_fan_in_out(self):
        plan = api.plan(source_chain_bundle())["plan"]
        relations = plan["relations"]
        self.assertEqual(relations["r.alloc_driver"]["incidence"]["inputs"], {"i": "bus"})
        self.assertEqual(relations["r.alloc_converter"]["incidence"]["inputs"], {"i": "bus"})
        self.assertEqual(relations["r.aggregate"]["incidence"]["inputs"],
                         {"motor": "motor.i", "logic": "converter.i"})
        self.assertEqual(relations["r.convert"]["incidence"]["outputs"],
                         {"pout": "converter.out.p", "loss": "converter.loss"})

    def test_custom_relation_digest_and_single_execution(self):
        design = identity_bundle()
        template(design["registry"], "double", {"input": role("V", "input"), "output": role("V", "output")},
                 revision=2)
        snapshot = repin(design)
        graph = design["dependency_graph"]
        derived(graph, "doubled")
        relation(graph, "r.double", "double", {"input": "load", "output": "doubled"}, revision=2)
        graph["required_outputs"]["normal"].append("doubled")
        calls = []

        def evaluate(inputs):
            calls.append(inputs)
            return double_voltage(inputs)

        adapter = custom_adapter(snapshot, "double", source="synthetic voltage scaling",
                                 domain="finite voltage", oracle="two times endpoint", evaluate=evaluate,
                                 implementation_fingerprint=sha256(Path(__file__).read_bytes()).hexdigest(), version=3)
        design["adapters"]["double"] = {"kind": "custom", "digest": adapter.digest, "version": 3}
        with self.assertRaisesRegex(ValueError, "UNAPPROVED_CUSTOM_ADAPTER"):
            api.run(design)
        api.plan(design, custom={"double": adapter})
        self.assertEqual(calls, [])
        result = api.run(design, custom={"double": adapter})
        self.assertEqual(len(calls), 1)
        self.assertEqual(result["trace"]["values"]["doubled"], ["24", "28"])
        trace = result["trace"]["provenance"]["doubled"]
        self.assertEqual((trace["definition_revision"], trace["adapter_version"], trace["adapter_digest"]),
                         (2, 3, adapter.digest))
        self.assertEqual(trace["evidence"], "exploratory")

    def test_standard_fan_in_and_fan_out_execute(self):
        design = identity_bundle()
        snapshot = design["registry"]
        template(snapshot, "voltage_difference", {"a": role("V", "input", kind="signed"),
                                          "b": role("V", "input", kind="signed"),
                                          "out": role("V", "output", kind="signed")})
        # A typed two-input difference consumes independent signed voltage inputs.
        for name, value in (("upper", "10"), ("lower", "3")):
            snapshot["quantities"]["q." + name] = q("V", value, value, kind="signed", key=name)
            leaf(design["dependency_graph"], name, "q." + name, kind="signed")
        graph = design["dependency_graph"]
        for name in ("split.one", "split.two"):
            derived(graph, name)
            relation(graph, name, "identity", {"i": "load", "o": name})
        derived(graph, "span", kind="signed")
        relation(graph, "r.span", "voltage_difference", {"a": "upper", "b": "lower", "out": "span"})
        repin(design)
        design["adapters"]["voltage_difference"] = {"kind": "standard", "version": 1, "operation": "difference"}
        deps = api.plan(design)["plan"]["dependencies"]
        self.assertEqual((deps["split.one"], deps["split.two"]), (["copy"], ["copy"]))
        values = api.run(design)["trace"]["values"]
        self.assertEqual((values["split.one"], values["split.two"], values["span"]),
                         (["12", "14"], ["12", "14"], ["7", "7"]))

    def test_missing_dependency_and_unsupported_feedback(self):
        blocked = bundle(*blocked_and_independent(), {
            "demand_reverse": ("reverse_pv", None), "id_current": ("identity", None)})
        result = api.run(blocked)
        self.assertEqual(result["trace"]["missing_outputs"], ["dependent"])
        self.assertEqual(result["trace"]["values"]["independent"], ["2", "5"])
        self.assertEqual(result["b5"]["semantic"]["propagation"]["relations"]["r.copy"], "blocked_upstream")
        cycle = api.run(bundle(*cycle_and_independent(), {"identity": ("identity", None)}))
        self.assertEqual(cycle["trace"]["cycles"], [["r.a", "r.b"]])
        self.assertEqual(cycle["trace"]["values"]["load"], ["12", "14"])
        self.assertEqual(cycle["b5"]["semantic"]["propagation"]["relations"]["r.downstream"], "blocked_upstream")

    def test_external_result_boundary(self):
        design = identity_bundle()
        artifacts = add_external(design)
        request = api.plan(design, artifacts=artifacts)["external_requests"]["model"]
        self.assertEqual(request["input_sha256"], sha256(b'{"load":"1"}').hexdigest())
        self.assertEqual(api.run(design, artifacts=artifacts)["external_results"]["model"]["state"], "missing")
        body = {key: request[key] for key in ("request_digest", "model", "input_sha256", "conditions")}
        body.update(schema_version=1, status="complete", outputs={"x": "42"},
                    evidence={"model_trace": dict(design["source_pins"]["model_trace"], locator="line 1")})

        def run(submission, design=design):
            return api.run(design, artifacts=artifacts, submissions={"model": submission})

        good = run(pinned_result(body))
        self.assertEqual(good["external_results"]["model"]["state"], "complete")
        self.assertNotIn("EXTERNAL_MODEL_UNRESOLVED", good["blockers"])
        self.assertNotIn("x", good["trace"]["values"])
        self.assertEqual(run(("b" * 64, output_bytes(body)))["external_results"]["model"]["state"],
                         "hash_mismatch")
        for field, edit, expected in (
            ("model", dict(body["model"], sha256="b" * 64), "model_mismatch"),
            ("input_sha256", "b" * 64, "stale"), ("conditions", {"mode": "other"}, "stale"),
            ("evidence", {"missing": body["evidence"]["model_trace"]}, "invalid_evidence"),
            ("evidence", {"model_trace": {"sha256": "b" * 64}}, "invalid_result"),
        ):
            with self.subTest(field=field):
                result = run(pinned_result(dict(body, **{field: edit})))
                self.assertEqual(result["external_results"]["model"]["state"], expected)
                self.assertIn("EXTERNAL_MODEL_UNRESOLVED", result["blockers"])
        missing_trace = dict(body)
        del missing_trace["evidence"]
        self.assertEqual(run(pinned_result(missing_trace))["external_results"]["model"]["state"], "invalid_result")
        stale = deepcopy(design)
        stale["uncertainty"] = "affine"
        self.assertEqual(run(pinned_result(body), stale)["external_results"]["model"]["state"], "stale")

    def test_workflow_and_no_forged_report(self):
        design = identity_bundle()
        result = api.run(design, workflow={"as_of": "2026-12-30T12:00:00Z", "notes": [], "events": []})
        self.assertEqual(result["workflow"]["queue"]["as_of"], "2026-12-30T12:00:00Z")
        self.assertEqual(result["workflow"]["dispositions"], {})
        with self.assertRaisesRegex(ValueError, "RECORD_SHAPE"):
            api.report(result)
        with self.assertRaisesRegex(ValueError, "RECORD_SHAPE"):
            api.run(dict(design, b5=result["b5"]))

    def test_request_history_replay(self):
        design = bundle(*unknown_and_independent(), {"identity": ("identity", None)})
        name = next(iter(design["registry"]["information_requests"]))
        rec = design["registry"]["information_requests"][name]
        rec["contact"] = "synthetic contact identity"
        repin(design)
        key = request_id(rec["dedupe_key"])
        sent = {"id": "sent", "request": key, "kind": "sent", "at": "2026-12-27T12:00:00Z",
                "actor": "fixture.owner", "note": "Synthetic recorded send"}
        workflow = {"as_of": "2026-12-30T12:00:00Z", "notes": [], "events": [sent]}
        result = api.run(design, workflow=workflow)
        request = result["workflow"]["queue"]["requests"][key]
        self.assertEqual(request["state"], "sent_no_response")
        self.assertTrue(request["follow_up_due"])
        self.assertEqual(request["follow_up_at"], workflow["as_of"])
        self.assertIn(["output", "normal", "missing"], request["blocked_paths"])
        self.assertEqual(result["status"], "blocked")

    def test_api_rejects_explicit_nonrecord_replay_options(self):
        design = identity_bundle()
        for option, diagnostic in (("expected_lock", "audit lock"), ("workflow", "workflow")):
            for value in (None, False, [], ""):
                with self.subTest(option=option, value=value):
                    with self.assertRaisesRegex(ValueError, f"RECORD_SHAPE: {diagnostic}"):
                        api.report(design, **{option: value})

    def test_cli_verbs_and_cold_repeat(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp, "case.json")
            path.write_bytes(output_bytes(identity_bundle()))

            def cli(verb, *more, seed="1"):
                return subprocess.run([sys.executable, str(CLI), verb, str(path), *more],
                                      cwd=temp, env=dict(os.environ, PYTHONHASHSEED=seed),
                                      capture_output=True, check=False)

            for verb, extra, code in (("validate", (), 0), ("plan", (), 0), ("run", (), 1),
                                      ("report", (), 1), ("diff", (str(path),), 0)):
                with self.subTest(verb=verb):
                    outcome = cli(verb, *extra)
                    self.assertEqual(outcome.returncode, code, outcome.stderr)
                    self.assertEqual(outcome.stdout, cli(verb, *extra, seed="45").stdout)
                    self.assertEqual(json.loads(outcome.stdout)["schema_version"], 1)
            self.assertEqual(cli("run").stdout, cli("report").stdout)
            path.write_text('{"duplicate":0,"duplicate":1}')
            rejected = cli("validate")
            self.assertEqual(rejected.returncode, 2)
            self.assertIn("DUPLICATE_KEY", json.loads(rejected.stderr)["diagnostic"])
