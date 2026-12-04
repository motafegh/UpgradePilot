"""Selected-workflow Workspace delivery and exact offline consumer controls."""

import io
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
from upgradepilot.report_file import read_report
from upgradepilot.report_projection import project_investigation_report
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
