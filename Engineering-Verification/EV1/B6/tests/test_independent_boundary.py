"""Independent assertions against the public CLI and authored B6 contract."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from b6_fixtures import add_external, bundle, repin, vertical
from b4_fixtures import EVM_ADAPTERS
from fixtures import approve, locks_for, source_registry, state
from test_b6 import identity_bundle
from propagation import custom_adapter
from registry import RegistrySnapshot
import verification
from test_worker_checks import assembled


CLI = Path(__file__).resolve().parents[1] / "cli.py"


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")


def digest(value):
    return sha256(canonical(value)).hexdigest()


class IndependentBoundary(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def write(self, name, value):
        path = self.root / name
        path.write_bytes(canonical(value))
        return path

    def invoke(self, verb, design, *options, seed="12"):
        path = design if isinstance(design, Path) else self.write("design.json", design)
        return subprocess.run(
            [sys.executable, str(CLI), verb, str(path), *map(str, options)],
            capture_output=True, check=False, env=dict(os.environ, PYTHONHASHSEED=seed),
        )

    def output(self, result, code):
        self.assertEqual(result.returncode, code, (result.stdout[:250], result.stderr))
        body = json.loads(result.stderr if code == 2 else result.stdout)
        if code != 2:
            self.assertEqual(result.stdout, canonical(body) + b"\n")
            if "report_sha256" in body:
                payload = dict(body)
                pin = payload.pop("report_sha256")
                self.assertEqual(pin, digest(payload))
        return body

    def test_canonical_cold_json_yaml(self):
        import yaml

        design = vertical("power")
        a = self.invoke("plan", design)
        yaml_path = self.root / "design.yaml"
        yaml_path.write_text(yaml.safe_dump(design, sort_keys=False), encoding="utf-8")
        b = self.invoke("plan", yaml_path, seed="89")
        self.assertEqual(self.output(a, 1), self.output(b, 1))
        self.assertEqual(a.stdout, b.stdout)
        lock = json.loads(a.stdout)["audit_lock"]
        self.assertEqual(lock["design_sha256"], digest(design))

    def test_duplicate_version_and_closed_schema(self):
        design = vertical("power")
        duplicate = self.root / "dupe.json"
        duplicate.write_bytes(b'{"schema_version":1,' + canonical(design)[1:])
        yaml_duplicate = self.root / "dupe.yaml"
        yaml_duplicate.write_text("schema_version: 1\nschema_version: 1\n", encoding="utf-8")
        for authored, diagnostic in (
            (duplicate, "DUPLICATE_KEY"),
            (yaml_duplicate, "DUPLICATE_KEY"),
            (dict(design, schema_version=2), "SCHEMA_VERSION"),
            (dict(design, schema_version=True), "SCHEMA_VERSION"),
            (dict(design, unexpected={}), "RECORD_SHAPE"),
        ):
            with self.subTest(diagnostic=diagnostic, authored_type=type(authored)):
                self.assertIn(diagnostic, self.output(self.invoke("validate", authored), 2)["diagnostic"])

    def test_source_byte_and_registry_revision_gate(self):
        design = vertical("power")
        bad = self.root / "wrong.pdf"
        bad.write_bytes(b"unrelated source bytes")
        for opts, state in (((), "missing"), (("--source", f"tps54302={bad}"), "hash_mismatch")):
            with self.subTest(state=state):
                body = self.output(self.invoke("run", design, *opts), 1)
                self.assertEqual(body["source_artifacts"]["tps54302"]["state"], state)
                self.assertIsNone(body["b5"])
                self.assertIsNone(body["trace"])
        design["source_pins"]["tps54302"]["revision"] = "different-edition"
        error = self.output(self.invoke("validate", design), 2)
        self.assertIn("SOURCE_PIN_REGISTRY_MISMATCH", error["diagnostic"])

    def test_external_identity_separate_from_result_file_pin(self):
        design = vertical("power")
        evidence = add_external(design)["model_trace"]
        artifact = self.root / "synthetic.txt"
        artifact.write_bytes(evidence)
        source = ("--source", f"model_trace={artifact}")
        plan = self.output(self.invoke("plan", design, *source), 1)
        request = plan["external_requests"]["model"]
        self.assertEqual(request["input_sha256"], digest({"load": "1"}))
        base = dict(schema_version=1, model=request["model"], request_digest=request["request_digest"],
                    input_sha256=request["input_sha256"], conditions={"mode": "fixture"},
                    status="complete", outputs={"load": "1"}, evidence={"model_trace": {
                        "revision": "fixture-v1", "sha256": sha256(evidence).hexdigest(), "locator": "line 1"}})
        for field, new, state in (
            (None, None, "complete"),
            ("request_digest", "0" * 64, "stale"),
            ("input_sha256", "0" * 64, "stale"),
            ("conditions", {"mode": "other"}, "stale"),
            ("model", dict(base["model"], id="other"), "model_mismatch"),
            ("evidence", {"model_trace": dict(base["evidence"]["model_trace"], revision="old")},
             "invalid_evidence"),
        ):
            with self.subTest(field=field):
                result = base if field is None else dict(base, **{field: new})
                path = self.write("result.json", result)
                body = self.output(self.invoke("run", design, *source, "--result",
                                               f"model={digest(result)}:{path}"), 1)
                self.assertEqual(body["external_results"]["model"]["state"], state)
                self.assertIsNone(body["b5"])

    def test_lock_current_and_changed_design(self):
        design = vertical("power")
        original = self.output(self.invoke("run", design), 1)
        lock = self.write("lock.json", original["audit_lock"])
        self.assertEqual(self.output(self.invoke("report", design, "--lock", lock), 1), original)
        changed = dict(design, uncertainty="affine")
        error = self.output(self.invoke("report", changed, "--lock", lock), 2)
        self.assertIn("AUDIT_LOCK_MISMATCH", error["diagnostic"])

    def test_supplied_null_lock_and_workflow_are_malformed(self):
        design = identity_bundle()
        baseline = self.output(self.invoke("report", design), 1)
        self.assertIsNotNone(baseline["b5"])
        null = self.write("null.json", None)
        for option in ("--lock", "--workflow"):
            with self.subTest(option=option):
                self.output(self.invoke("report", design, option, null), 2)

    def test_unapproved_adapter_declarations(self):
        design = vertical("motion")
        self.output(self.invoke("validate", design), 1)
        for spec in (
            {"kind": "standard", "version": 2, "operation": "identity"},
            {"kind": "custom", "version": 1, "digest": "0" * 64},
            {"kind": "standard", "version": 1, "operation": "identity", "import": "builtins"},
        ):
            with self.subTest(spec=spec):
                edited = dict(design, adapters={"identity": spec})
                self.output(self.invoke("validate", edited), 2)

        authored = identity_bundle()
        snapshot = RegistrySnapshot.from_data(authored["registry"])
        adapter = custom_adapter(
            snapshot, "identity", source="Synthetic identity", domain="Finite voltage",
            oracle="The output equals the input", evaluate=lambda inputs: {"o": inputs["i"]},
            implementation_fingerprint=sha256(Path(__file__).read_bytes()).hexdigest(), version=3,
        )
        authored["adapters"]["identity"] = dict(kind="custom", version=3, digest=adapter.digest)
        selected = {"identity": adapter}
        plan = verification.plan(authored, custom=selected)
        self.assertEqual(plan["audit_lock"]["adapters"]["identity"], adapter.digest)
        authored["adapters"]["identity"]["digest"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "UNAPPROVED_CUSTOM_ADAPTER"):
            verification.plan(authored, custom=selected)

    @unittest.skipUnless("EV1_B6_AUDIT_PDF_DIR" in os.environ, "Requires pinned manufacturer PDFs")
    def test_pinned_chip_board_and_stress_controls(self):
        pdfs = Path(os.environ["EV1_B6_AUDIT_PDF_DIR"])
        for volts, chip, stress, expected in (
            ("6", True, False, "PASS"),
            ("6", False, False, "FAIL"),
            ("29", True, False, "FAIL"),
            ("29", True, True, "PASS"),
        ):
            with self.subTest(volts=volts, chip=chip, stress=stress):
                if chip:
                    design = vertical("power", demand=volts)
                    if stress:
                        registry = design["registry"]
                        original = source_registry()
                        fact_id = "power.abs"
                        quantity_id = "q.power.abs"
                        registry["facts"][fact_id] = original["facts"][fact_id]
                        registry["quantities"][quantity_id] = original["quantities"][quantity_id]
                        registry["quantities"]["q.demand"]["kind"] = "signed"
                        approve(registry, fact_id)
                        component = registry["components"]["power"]
                        component["locks"] = locks_for(registry, [fact_id])
                        component["states"]["normal"] = state([fact_id], [quantity_id])
                        values = design["dependency_graph"]["values"]
                        for value in ("rating", "rail.demand", "rail.copy"):
                            values[value]["kind"] = "signed"
                        values["rating"]["source"]["id"] = quantity_id
                        design["check_pack"]["rules"]["voltage"].update(
                            kind="signed", rating="absolute_maximum")
                        definition = registry["definitions"]["identity"]
                        for role in definition["roles"].values():
                            role["kind"] = "signed"
                        repin(design)
                else:
                    graph, _, pack = assembled(volts)
                    design = bundle(graph.registry, graph.component_graph, graph.data, EVM_ADAPTERS, pack)
                source_args = []
                for doc, pin in design["source_pins"].items():
                    path = next(path for path in pdfs.glob("*.pdf")
                                if sha256(path.read_bytes()).hexdigest() == pin["sha256"])
                    source_args.extend(("--source", f"{doc}={path}"))
                body = self.output(self.invoke("run", design, *source_args), 1)
                check = body["b5"]["semantic"]["checks"]["rail" if chip else "voltage"]
                self.assertEqual(check["status"], expected)
                self.assertEqual(body["qualification"], "not_evaluated")
                self.assertIn("PHYSICAL_DECLARATION_INCOMPLETE", body["blockers"])
                self.assertTrue(body["trace"]["values"])
                changed = deepcopy(body)
                changed["trace"]["values"] = {}
                self.assertNotEqual(changed.pop("report_sha256"), digest(changed))

                if not chip:
                    self.assert_workflow_identity(design, source_args, body, check)

    def assert_workflow_identity(self, design, source_args, baseline, check):
        subject = dict(id="audit", target_kind="check", target="voltage",
                       subject_digest=check["digest"], scenario="normal", revision=1,
                       kind="exception", author="fixture.author", reason="Synthetic review control",
                       expires="2027-01-02T00:00:00Z")
        for stale in (False, True):
            note = dict(subject, subject_digest="0" * 64) if stale else subject
            note_digest = digest(["ev1-b5-review-subject-v1", note])
            reviews = [dict(role=role, reviewer=person, note_digest=note_digest,
                            decision="approve", at=at)
                       for role, person, at in (
                           ("reviewer", "fixture.first", "2026-12-30T09:00:00Z"),
                           ("overseer", "fixture.second", "2026-12-30T10:00:00Z"),
                       )]
            workflow = dict(as_of="2026-12-30T12:00:00Z", notes=[dict(note, reviews=reviews)], events=[])
            path = self.write("workflow.json", workflow)
            body = self.output(self.invoke("report", design, *source_args, "--workflow", path), 1)
            self.assertEqual(body["workflow_sha256"], digest(workflow))
            self.assertEqual(body["b5"], baseline["b5"])
            self.assertEqual(body["blockers"], baseline["blockers"])
            disposition = body["workflow"]["dispositions"]["audit"]
            self.assertEqual(disposition["status"], "STALE" if stale else "APPROVED")
