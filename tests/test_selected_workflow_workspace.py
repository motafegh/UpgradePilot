"""Selected-workflow Workspace delivery and exact offline consumer controls."""

import io
import shlex
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import test_selected_workflow as fixtures
from test_selected_workflow import PATH, SELECTION, DECLARATION
from upgradepilot.caller_signature_delivery import (
    deliver_selected_workflow_report, open_caller_signature_checkpoint,
)
from upgradepilot.cli import main
from upgradepilot.github.api import GitHubAcquisitionError
from upgradepilot.github.repository import RepositoryTextFile, UnavailableRepositoryFile
from upgradepilot.github.workflow_definition import SelectedWorkflowJob
from upgradepilot.investigation import investigate_public_pull_request
from upgradepilot.report_file import read_report, encode_report
from upgradepilot.report_projection import project_investigation_report
from upgradepilot.report import render_investigation_report
from upgradepilot.workspace.checkpoint_store import CheckpointStore
from upgradepilot.workspace.lifecycle_host import InvestigationWorkspaceHost
from upgradepilot.workspace.native_codecs import encode_native_value
from upgradepilot.workspace.native_projection import reconstruct_selected_workflow
from upgradepilot.workspace.native_representation import NativeReconstructionError


def run_cli(args):
    with redirect_stdout(io.StringIO()) as output:
        status = main(args)
    return status, output.getvalue()


class SelectedWorkflowWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.h = fixtures.SelectedWorkflowDeliveryTests().harness()

    def save(self, case="declared"):
        h = self.h
        if case in {"missing", "ambiguous"}:
            original = h.repository_client.get_exact_head_text_file.return_value
            source = (UnavailableRepositoryFile(h.identity.repository, PATH, h.identity.head_sha,
                      "not_found_or_inaccessible", "Fixture unavailable.")
                      if case == "missing" else
                      RepositoryTextFile(h.identity.repository, PATH, h.identity.head_sha,
                                         DECLARATION + "      - run: pip install -r requirements.txt\n"))
            h.repository_client.get_exact_head_text_file.side_effect = (
                lambda identity, path: source if path == PATH else original
            )
        elif case == "unsupported":
            h.pull_client.get_changed_files.return_value = (
                replace(h.pull_client.get_changed_files.return_value[0], filename="README.txt"),
            )
        elif case == "observed":
            h.set_workflow(DECLARATION)
        elif case == "ci_error":
            h.actions_client.get_exact_head_workflow_runs.side_effect = GitHubAcquisitionError(
                "Unavailable", reason="http_error", status_code=502,
            )
        path = self.root / "workspace"
        report_path = self.root / "report.json"
        with patch("upgradepilot.cli.investigate_public_pull_request",
                   side_effect=lambda *a, **kw: investigate_public_pull_request(*a, **kw, **h.kwargs())):
            status, live = run_cli(["example/project", "7", "--select-workflow", PATH,
                                   "--select-workflow-job", "test",
                                   "--workspace-store", str(path), "--save-report", str(report_path)])
        self.assertEqual(status, 3 if case == "ci_error" else 0, live)
        revision_id = live.split("Confirmed revision: ", 1)[1].splitlines()[0]
        return path, revision_id, read_report(report_path), live

    def open(self, path, revision_id, *flags):
        # The offline CLI must not invoke either ordinary acquisition or report projection.
        with patch("upgradepilot.cli.investigate_public_pull_request") as acquire, \
                patch("upgradepilot.cli.project_investigation_report") as project:
            status, output = run_cli(["--open-workspace", str(path), "--revision", revision_id, *flags])
            acquire.assert_not_called()
            project.assert_not_called()
        return status, output

    def check_saved(self, case, reason, retained):
        path, revision_id, external, live = self.save(case)
        store = CheckpointStore.open(path, read_only=True)
        opened = open_caller_signature_checkpoint(store, revision_id)
        self.assertEqual(opened.report, external)
        self.assertEqual(opened.report.action.state, "abstain")
        obs = opened.selected_workflow
        self.assertEqual(obs.reason, reason)
        self.assertEqual(obs.selection, SELECTION)
        self.assertEqual(obs.revision, self.h.identity.head_sha)
        self.assertEqual(obs.workflow is not None, retained)
        assessment = next(a for a in external.assessments if a.assessment_id == "selected-workflow-declaration")
        source = next(s for s in external.sources if s.kind == "workflow_source" and s.source_id in assessment.source_ids)
        self.assertEqual(source.retention, "retained_text" if retained else "reference_only")
        self.assertIn(self.h.identity.head_sha, source.locator)
        self.assertTrue(source.locator.endswith(PATH))
        status, offline = self.open(path, revision_id)
        self.assertEqual(status, 0, offline)
        self.assertIn("Maintainer action: abstain", offline)
        self.assertIn("Selected workflow source: " + ("retained text" if retained else "no retained text; reference only"), offline)
        self.assertIn(reason, offline)
        self.assertEqual(offline.count("Selected install evidence gap"), 1)
        self.assertIn("renderer version: 20", offline)
        self.assertIn("Required binding: actual run/attempt/job/step, executed command, actual input path and content identity at execution", offline)
        self.assertIn("Evidence request only; not a maintainer recommendation or a finding of failure.", offline)
        self.assertIn("Not established by this view: actual checkout, execution-to-input binding, installed version", offline)
        self.assertIn(f"Workflow: {PATH}; static job: test", offline)
        self.assertIn(f"Present: original selected workflow text ({source.source_id})." if retained else
                      f"Present: exact selected workflow reference only ({source.source_id}); no retained text.", offline)
        expected = {
            "declared": "No exact-head run/attempt/job install-step witness binds this declared command to its actual input.",
            "ambiguous": "Retained workflow text does not establish one admitted install occurrence",
            "missing": "Selected exact-head workflow text unavailable or not retained",
            "observed": "The recorded run inventory prevented the static fallback",
            "ci_error": "Exact-head run inventory unresolved; the static fallback was not admitted.",
            "unsupported": "The selected dependency transition or input scope is not admitted",
        }[case]
        self.assertIn("Missing or unresolved link: " + expected, offline)
        self.assertIn("Next evidence needed:", offline)
        self.assertIn("Present: static install declaration for requirements.txt" if case == "declared" else
                      f"Declaration not established: {reason}.", offline)
        if case != "declared":
            self.assertNotIn("Present: static install declaration", offline)
        with patch("upgradepilot.cli.investigate_public_pull_request") as acquire:
            code, saved = run_cli(["--open-report", str(self.root/"report.json")])
            acquire.assert_not_called()
        self.assertEqual(code, 0)
        self.assertEqual(saved, offline.split("Selected workflow source:", 1)[0])
        body = live.split("Workspace lineage:", 1)[0].replace("Mode: new investigation report", "Mode: saved report; no live refresh")
        self.assertEqual(body, offline.split("Selected workflow source:", 1)[0])
        status, text = self.open(path, revision_id, "--show-source", source.source_id)
        self.assertEqual(status, 0 if retained else 7)
        if retained:
            self.assertIn(obs.workflow.content, text)
            self.assertIn(sha256(obs.workflow.content.encode()).hexdigest(), text)
        else:
            self.assertIn("Source unavailable", text)
        return path, revision_id, opened

    def replay(self, path, revision_id):
        return self.open(path, revision_id, "--replay-selected-workflow-projection")

    def test_ordinary_save_and_offline_reopen_offer_exact_opt_in_comparison(self):
        # Fabricated supported inputs through the ordinary installed CLI, not
        # a separately composed report/checkpoint. Admission must not replay.
        self.root = self.root / "with spaces"
        self.root.mkdir()
        with patch("upgradepilot.workspace.selected_projection_replay.project_selected_workflow_view",
                   side_effect=AssertionError("handoff must not replay")):
            path, revision_id, report, live = self.save()
            database = path / "workspace.sqlite3"
            report_file = self.root / "report.json"
            before = database.read_bytes(), report_file.read_bytes()
            with patch.object(CheckpointStore, "publish", side_effect=AssertionError("store write forbidden")), patch(
                "socket.socket.connect", side_effect=AssertionError("network forbidden")
            ):
                status, offline = self.open(path, revision_id)
        self.assertEqual(status, 0, offline)
        command = shlex.join(("upgradepilot", "--open-workspace", str(path), "--revision", revision_id,
                              "--replay-selected-workflow-projection"))
        for output in (live, offline):
            self.assertIn("Selected projection replay: comparison inputs admitted; not replayed.", output)
            self.assertIn("Compare selected projection: " + command, output)
            self.assertNotIn("Replay outcome:", output)
        self.assertEqual(before, (database.read_bytes(), report_file.read_bytes()))
        self.assertEqual(report.action.state, "abstain")
        self.assertEqual(encode_report(report), before[1])
        self.assertEqual(live.split("Workspace lineage:", 1)[0].replace(
            "Mode: new investigation report", "Mode: saved report; no live refresh"),
            offline.split("Selected workflow source:", 1)[0])
        code, result = run_cli(shlex.split(command)[1:])
        self.assertEqual(code, 0, result)
        self.assertIn("Replay outcome: reproduced", result)
        self.assertEqual(before, (database.read_bytes(), report_file.read_bytes()))

    def test_replay_projection_reproduces_only_selected_typed_slice(self):
        path, revision_id, report, _ = self.save()
        from upgradepilot.report_projection import project_selected_workflow_view
        before = self.open(path, revision_id)
        database = path / "workspace.sqlite3"
        digest = sha256(database.read_bytes()).hexdigest()
        with patch("upgradepilot.workspace.selected_projection_replay.project_selected_workflow_view",
                   wraps=project_selected_workflow_view) as project, patch(
            "upgradepilot.ci.selected_workflow.parse_workflow_definition",
            side_effect=AssertionError("workflow parsing forbidden")
        ), patch("upgradepilot.investigation.run_source_analysis", side_effect=AssertionError("source analysis forbidden")), patch(
            "upgradepilot.report_projection.synthesize_maintainer_action", side_effect=AssertionError("action synthesis forbidden")
        ), patch("upgradepilot.cli.AcquisitionSession", side_effect=AssertionError("providers forbidden")), patch(
            "socket.socket.connect", side_effect=AssertionError("network forbidden")
        ), patch.object(CheckpointStore, "publish", side_effect=AssertionError("store write forbidden")), patch(
            "os.walk", side_effect=AssertionError("filesystem traversal forbidden")
        ):
            status, display = self.replay(path, revision_id)
        self.assertEqual(status, 0, display)
        self.assertEqual(project.call_count, 1)
        self.assertIn("Replay outcome: reproduced", display)
        self.assertIn("Historical method: selected-workflow/1; generator: 8", display)
        self.assertIn("No workflow parsing/execution", display)
        self.assertEqual(sha256(database.read_bytes()).hexdigest(), digest)
        self.assertEqual(before, self.open(path, revision_id))
        self.assertEqual(read_report(self.root / "report.json"), report)
        self.assertEqual(report.action.state, "abstain")

    def test_replay_projection_refuses_missing_source_and_native_only_revision(self):
        path, revision_id, _, live = self.save("missing")
        for output in (live, self.open(path, revision_id)[1]):
            self.assertIn("Selected projection replay: unavailable (incomplete_projection_input).", output)
            self.assertNotIn("Compare selected projection:", output)
        with patch("upgradepilot.workspace.selected_projection_replay.project_selected_workflow_view") as project:
            status, display = self.replay(path, revision_id)
        self.assertEqual(status, 9, display)
        self.assertIn("incomplete_projection_input", display)
        project.assert_not_called()
        status, display = self.replay(path, "not-a-revision")
        self.assertEqual(status, 9, display)
        self.assertIn("missing_checkpoint_revision", display)

    def test_replay_projection_refuses_unresolved_ci_gate(self):
        path, revision_id, _, _ = self.save("ci_error")
        with patch("upgradepilot.workspace.selected_projection_replay.project_selected_workflow_view") as project:
            status, display = self.replay(path, revision_id)
        self.assertEqual(status, 9, display)
        self.assertIn("incomplete_projection_input", display)
        project.assert_not_called()

    def test_replay_projection_refuses_earlier_native_only(self):
        path, revision_id, _, _ = self.save()
        opened = open_caller_signature_checkpoint(CheckpointStore.open(path, read_only=True), revision_id)
        earlier = opened.selected.revision.predecessor_id
        code, historical = self.open(path, earlier)
        self.assertEqual(code, 0, historical)
        self.assertIn("Selected projection replay: unavailable (missing_or_ambiguous_report_delivery).", historical)
        self.assertNotIn("Compare selected projection:", historical)
        with patch("upgradepilot.workspace.selected_projection_replay.project_selected_workflow_view") as project:
            status, display = self.replay(path, earlier)
        self.assertEqual(status, 9, display)
        self.assertIn("missing_or_ambiguous_report_delivery", display)
        project.assert_not_called()

    def test_replay_projection_different_for_fabricated_retained_output(self):
        def changed(result, **kwargs):
            report = project_investigation_report(result, **kwargs)
            # Change an output display field only; inputs and source bindings stay intact.
            assessments = tuple(replace(a, topic="Fabricated alternate display topic")
                                if a.assessment_id == "selected-workflow-declaration" else a
                                for a in report.assessments)
            return replace(report, assessments=assessments)
        # Fabricated test control bypasses producer's usual equality guard once.
        with patch("upgradepilot.cli.project_investigation_report", side_effect=changed), patch(
            "upgradepilot.caller_signature_delivery.validate_selected_workflow_report"
        ):
            path, revision_id, report, _ = self.save()
        status, display = self.replay(path, revision_id)
        self.assertEqual(status, 12, display)
        self.assertIn("Replay outcome: different", display)
        self.assertIn("Differing output fields: topic", display)
        self.assertEqual(report.action.state, "abstain")
        self.assertEqual(read_report(self.root / "report.json"), report)
        self.assertEqual(self.open(path, revision_id)[0], 9)

    def test_replay_projection_refuses_fabricated_mismatched_source(self):
        def changed(result, **kwargs):
            report = project_investigation_report(result, **kwargs)
            sources = []
            for source in report.sources:
                if source.kind == "workflow_source" and any(f.name == "static_job" for f in source.identity):
                    content = source.content + "\\n# fabricated control\\n"
                    identity = tuple(replace(f, value=sha256(content.encode()).hexdigest()) if f.name == "sha256" else f for f in source.identity)
                    source = replace(source, content=content, identity=identity)
                sources.append(source)
            return replace(report, sources=tuple(sources))
        with patch("upgradepilot.cli.project_investigation_report", side_effect=changed), patch(
            "upgradepilot.caller_signature_delivery.validate_selected_workflow_report"
        ):
            path, revision_id, _, _ = self.save()
        with patch("upgradepilot.workspace.selected_projection_replay.project_selected_workflow_view") as project:
            status, display = self.replay(path, revision_id)
        self.assertEqual(status, 9, display)
        self.assertIn("invalid_report_basis", display)
        project.assert_not_called()

    def test_replay_projection_refuses_unsupported_delivery_version(self):
        from upgradepilot.caller_signature_delivery import SELECTED_WORKFLOW_REPORT_METHOD
        with patch("upgradepilot.caller_signature_delivery.SELECTED_WORKFLOW_REPORT_METHOD",
                   replace(SELECTED_WORKFLOW_REPORT_METHOD, version="selected-workflow/999")):
            path, revision_id, _, live = self.save()
        self.assertIn("Selected projection replay: unavailable (unsupported_report_projection).", live)
        self.assertNotIn("Compare selected projection:", live)
        with patch("upgradepilot.workspace.selected_projection_replay.project_selected_workflow_view") as project:
            status, display = self.replay(path, revision_id)
        self.assertEqual(status, 9, display)
        self.assertIn("unsupported_report_projection", display)
        project.assert_not_called()

    def test_replay_projection_refuses_corrupt_fabricated_revision(self):
        import sqlite3
        path, revision_id, _, _ = self.save()
        with sqlite3.connect(path / "workspace.sqlite3") as connection:
            trigger = connection.execute(
                "SELECT sql FROM sqlite_schema WHERE name='immutable_revisions_update'"
            ).fetchone()[0]
            connection.execute("DROP TRIGGER immutable_revisions_update")
            connection.execute("UPDATE revisions SET digest=? WHERE revision_id=?", ("0" * 64, revision_id))
            connection.execute(trigger)
        with patch("upgradepilot.workspace.selected_projection_replay.project_selected_workflow_view") as project:
            status, display = self.replay(path, revision_id)
        self.assertEqual(status, 9, display)
        self.assertIn("invalid_checkpoint_storage", display)
        project.assert_not_called()

    def test_replay_projection_requires_exact_offline_selection(self):
        flag = "--replay-selected-workflow-projection"
        for args in ([flag], ["--open-workspace", str(self.root), flag],
                     ["--open-workspace", str(self.root), "--revision", "x", flag, "--preview-replay"],
                     ["--open-workspace", str(self.root), "--revision", "x", flag, "--show-source", "source-1"]):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                main(args)
            self.assertEqual(exc.exception.code, 2)

    def test_declared_report_and_original_source_round_trip(self):
        self.check_saved("declared", "direct_requirements_install_declared", True)

    def test_refusal_retains_text_without_declaration(self):
        _, _, opened = self.check_saved("ambiguous", "multiple_install_declarations", True)
        self.assertIsNone(opened.selected_workflow.declaration)

    def test_unavailable_source_stays_reference_only(self):
        self.check_saved("missing", "not_found_or_inaccessible", False)

    def test_observed_ci_remains_unchanged(self):
        self.check_saved("observed", "exact_head_ci_present", False)
        self.assertNotIn(PATH, [c.args[1] for c in self.h.repository_client.get_exact_head_text_file.call_args_list])

    def test_failed_inventory_refusal_delivered_with_exit_three(self):
        self.check_saved("ci_error", "ci_inventory_unresolved", False)

    def test_unsupported_transition_retains_explicit_selection_gap(self):
        self.check_saved("unsupported", "dependency_change_unsupported", False)
        self.h.actions_client.get_exact_head_workflow_runs.assert_not_called()
        self.assertNotIn(PATH, [c.args[1] for c in self.h.repository_client.get_exact_head_text_file.call_args_list])

    def test_gap_is_presentation_only_and_unselected_report_unchanged(self):
        result = investigate_public_pull_request("example/project", 7, **self.h.kwargs())
        report = project_investigation_report(result)
        output = render_investigation_report(report)
        self.assertIn("renderer version: 19", output)
        self.assertNotIn("Selected install evidence gap", output)
        _, _, opened = self.check_saved("declared", "direct_requirements_install_declared", True)
        before = encode_report(opened.report)
        render_investigation_report(opened.report, saved=True)
        self.assertEqual(encode_report(opened.report), before)
        self.assertEqual(opened.report.generator_version, "8")

    def test_earlier_revision_has_only_original_selected_native_view(self):
        path, revision_id, opened = self.check_saved("declared", "direct_requirements_install_declared", True)
        store = CheckpointStore.open(path, read_only=True)
        old_id = opened.selected.revision.predecessor_id
        old = open_caller_signature_checkpoint(store, old_id)
        self.assertIsNone(old.report)
        self.assertEqual(old.selected_workflow, opened.selected_workflow)
        code, view = self.open(path, old_id)
        self.assertEqual(code, 0)
        self.assertIn("retained ordinary report/action absent", view)
        self.assertIn("Declared in workflow", view)
        self.assertNotIn("Maintainer action:", view)
        self.assertIn("Selected install evidence gap", view)
        self.assertIn("PR-wide CI assessment: not delivered in this view.", view)
        self.assertIn("Missing or unresolved link: No exact-head run/attempt/job install-step witness", view)
        self.assertIn("Later revisions excluded: 1", view)
        code, source = self.open(path, old_id, "--show-source", "source-1")
        self.assertEqual(code, 0)
        self.assertIn(DECLARATION, source)

    def test_bound_native_provenance_refuses_re_signed_wrong_identity(self):
        _, _, opened = self.check_saved("declared", "direct_requirements_install_declared", True)
        boundary = opened.selected.revision.boundary
        record = next(r for r in boundary.records if r.family == "selected_workflow")
        for changed in (
            replace(opened.selected_workflow, revision="a"*40),
            replace(opened.selected_workflow, selection=SelectedWorkflowJob(".github/workflows/other.yml", "test")),
            replace(opened.selected_workflow, workflow=None, retrieved_at=None),
        ):
            with self.subTest(changed=changed):
                payload = encode_native_value("selected_workflow", changed)
                rebound = replace(record, payload=payload, payload_digest=sha256(payload).hexdigest())
                altered = replace(boundary, records=tuple(rebound if r == record else r for r in boundary.records))
                with self.assertRaises(NativeReconstructionError):
                    reconstruct_selected_workflow(altered, expected_target=boundary.target)

    def test_selected_basis_requires_original_ci_inventory_edge(self):
        _, _, opened = self.check_saved("declared", "direct_requirements_install_declared", True)
        boundary = opened.selected.revision.boundary
        records = {r.family: r for r in boundary.records}
        selected = records["selected_workflow"]
        self.assertEqual(selected.input_record_ids, (
            records["investigation_inputs"].record_id, records["ci_coverage"].record_id,
        ))
        rebound = replace(selected, input_record_ids=(records["investigation_inputs"].record_id,))
        altered = replace(boundary, records=tuple(rebound if r == selected else r for r in boundary.records))
        with self.assertRaises(NativeReconstructionError):
            reconstruct_selected_workflow(altered, expected_target=boundary.target)

    def test_report_for_another_selected_job_cannot_be_published(self):
        host = InvestigationWorkspaceHost(store=CheckpointStore.create(self.root/"workspace", schema_version=2))
        result = investigate_public_pull_request("example/project", 7, selected_workflow_job=SELECTION,
                                                 workspace_host=host, **self.h.kwargs())
        original = host.current
        changed = replace(result.selected_workflow, selection=SelectedWorkflowJob(PATH, "other"))
        mismatched = project_investigation_report(replace(result, selected_workflow=changed))
        delivery = deliver_selected_workflow_report(host, mismatched)
        self.assertIsNone(delivery.report)
        self.assertEqual(delivery.problems[0].stage, "report")
        self.assertEqual(host.current, original)
        self.assertIsNone(open_caller_signature_checkpoint(host.store, original.revision_id).report)

    def test_unselected_ordinary_workspace_still_rejected(self):
        with patch("upgradepilot.cli.investigate_public_pull_request") as acquire:
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                main(["example/project", "7", "--workspace-store", str(self.root/"workspace")])
            self.assertEqual(exc.exception.code, 2)
            acquire.assert_not_called()
