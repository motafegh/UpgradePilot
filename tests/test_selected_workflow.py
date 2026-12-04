"""Static selection is a separate source observation, not an observed CI input."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from test_investigation import _Harness, _identity, _dependency
from upgradepilot.ci.selected_workflow import inspect_selected_workflow
from upgradepilot.cli import main
from upgradepilot.dependency.environment import RequirementsFileDependencyContext
from upgradepilot.github.api import GitHubAcquisitionError
from upgradepilot.github.repository import RepositoryTextFile, UnavailableRepositoryFile
from upgradepilot.github.workflow_definition import SelectedWorkflowJob
from upgradepilot.investigation import investigate_public_pull_request
from upgradepilot.report import render_investigation_report, render_report_source
from upgradepilot.report_file import ReportValidationError, decode_report, encode_report, read_report
from upgradepilot.report_projection import project_investigation_report


PATH = ".github/workflows/chosen.yml"
SELECTION = SelectedWorkflowJob(PATH, "test")
HEADER = """name: Example
on: pull_request
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
"""
DECLARATION = HEADER + """      - name: Install
        run: |
          python -m venv venv
          source venv/bin/activate
          pip3 install --disable-pip-version-check -r requirements.txt
"""


class SelectedWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.identity = _identity()
        self.dependency = _dependency()
        self.context = RequirementsFileDependencyContext(
            self.identity.repository, self.identity.head_sha,
            self.dependency.normalized_package, self.dependency.source_evidence[0],
        )
        self.client = Mock()

    def inspect(self, source, selection=SELECTION):
        self.client.get_exact_head_text_file.return_value = RepositoryTextFile(
            self.identity.repository, PATH, self.identity.head_sha, source,
        )
        return inspect_selected_workflow(
            selection, self.identity, self.dependency, (self.context,), self.client,
        )

    def test_exact_declaration_and_occurrence_address(self):
        result = self.inspect(DECLARATION)
        self.client.get_exact_head_text_file.assert_called_once_with(self.identity, PATH)
        self.assertEqual(result.reason, "direct_requirements_install_declared")
        self.assertEqual(result.workflow.content, DECLARATION)
        self.assertEqual(result.revision, self.identity.head_sha)
        declaration = result.declaration
        self.assertEqual(declaration.source_path, "requirements.txt")
        self.assertEqual(declaration.step_index, 1)
        self.assertEqual(declaration.run_line, 9)
        self.assertEqual(declaration.command, "pip3 install --disable-pip-version-check -r requirements.txt")
        self.assertEqual(declaration.working_directory, ".")
        self.assertIsNotNone(result.retrieved_at)

    def test_refuses_non_declarations_and_wrong_path(self):
        for command in (
            "echo pip install -r requirements.txt",
            "pip install -r unrelated.txt",
            "pip check",
        ):
            with self.subTest(command=command):
                result = self.inspect(HEADER + "      - run: " + command + "\n")
                self.assertEqual(result.reason, "install_declaration_not_observed")
                self.assertIsNone(result.declaration)

    def test_refuses_multiple_occurrences_even_in_same_step(self):
        for suffix in (
            "      - run: pip install -r requirements.txt\n",
            "",
        ):
            source = (DECLARATION + suffix if suffix else HEADER
                      + "      - run: pip install -r requirements.txt && pip install -r requirements.txt\n")
            with self.subTest(suffix=suffix):
                result = self.inspect(source)
                self.assertEqual(result.reason, "multiple_install_declarations")
                self.assertIsNone(result.declaration)

    def test_refuses_dynamic_or_ambiguous_job(self):
        variants = (
            HEADER + "      - run: pip install -r $FILE\n",
            HEADER + "      - run: pip install -r requirements.txt $FLAGS\n",
            DECLARATION.replace("    runs-on:", "    strategy:\n      matrix:\n        python: ['3.10', '3.12']\n    runs-on:"),
            DECLARATION + "  test:\n    runs-on: ubuntu-latest\n    steps: []\n",
            DECLARATION.replace("        run: |", "        working-directory: ${{ matrix.path }}\n        run: |"),
        )
        for source in variants:
            with self.subTest(source=source):
                self.assertIsNone(self.inspect(source).declaration)
        self.assertIsNone(self.inspect(DECLARATION, SelectedWorkflowJob(PATH, "other")).declaration)

    def test_refuses_ambiguous_argument_roles(self):
        for command in (
            "pip install -- -r requirements.txt",
            "pip install --target -r requirements.txt",
            "pip install -r requirements.txt -r other.txt",
            "pip install --unrecognized -r requirements.txt",
        ):
            with self.subTest(command=command):
                self.assertIsNone(self.inspect(HEADER + "      - run: " + command + "\n").declaration)

    def test_selected_job_not_another_jobs_declaration(self):
        source = DECLARATION.replace("  test:", "  other:") + """  test:
    runs-on: ubuntu-latest
    steps:
      - run: echo hello
"""
        self.assertEqual(self.inspect(source).reason, "install_declaration_not_observed")

    def test_unavailable_mismatch_and_error_preserve_selection(self):
        cases = (
            UnavailableRepositoryFile(self.identity.repository, PATH, self.identity.head_sha, "not_found", "Missing."),
            RepositoryTextFile(self.identity.repository, PATH, self.identity.base_sha, DECLARATION),
        )
        for source in cases:
            with self.subTest(source=source):
                self.client.get_exact_head_text_file.return_value = source
                result = inspect_selected_workflow(
                    SELECTION, self.identity, self.dependency, (self.context,), self.client,
                )
                self.assertIsNone(result.workflow)
                self.assertIsNone(result.declaration)
                self.assertEqual(result.selection, SELECTION)
                self.assertEqual(result.revision, self.identity.head_sha)
        self.client.get_exact_head_text_file.side_effect = GitHubAcquisitionError(
            "Unavailable", reason="http_error", status_code=503,
        )
        result = inspect_selected_workflow(
            SELECTION, self.identity, self.dependency, (self.context,), self.client,
        )
        self.assertEqual(result.reason, "http_error")

    def test_ambiguous_source_refuses_before_read(self):
        result = inspect_selected_workflow(
            SELECTION, self.identity, self.dependency, (self.context, self.context), self.client,
        )
        self.assertEqual(result.reason, "ambiguous_dependency_source")
        self.client.get_exact_head_text_file.assert_not_called()


class SelectedWorkflowDeliveryTests(unittest.TestCase):
    def harness(self):
        h = _Harness()
        h.stop_upstream_at_changelog()
        original = h.repository_client.get_exact_head_text_file.return_value
        workflow = RepositoryTextFile(h.identity.repository, PATH, h.identity.head_sha, DECLARATION)
        h.repository_client.get_exact_head_text_file.side_effect = (
            lambda identity, path: workflow if path == PATH else original
        )
        return h

    def test_integrated_cli_saved_report_and_source(self):
        h = self.harness()
        baseline = investigate_public_pull_request("example/project", 7, **h.kwargs())
        self.assertIsNone(baseline.selected_workflow)
        with tempfile.TemporaryDirectory() as directory:
            saved = Path(directory) / "report.json"
            with patch("upgradepilot.cli.investigate_public_pull_request",
                       side_effect=lambda *a, **kw: investigate_public_pull_request(*a, **kw, **h.kwargs())):
                with redirect_stdout(io.StringIO()) as live:
                    status = main(["example/project", "7", "--select-workflow", PATH,
                                   "--select-workflow-job", "test", "--save-report", str(saved)])
                self.assertEqual(status, 0)
            report = read_report(saved)
            comparison = project_investigation_report(baseline)
            self.assertEqual(comparison.generator_version, "7")
            self.assertEqual(report.generator_version, "8")
            for assessment in ("ci", "runtime"):
                self.assertEqual(
                    next(a for a in report.assessments if a.assessment_id == assessment),
                    next(a for a in comparison.assessments if a.assessment_id == assessment),
                )
            self.assertEqual(report.action, comparison.action)
            self.assertEqual(report.action.state, "abstain")
            selected = next(a for a in report.assessments if a.assessment_id == "selected-workflow-declaration")
            self.assertEqual(selected.state, "declared")
            source = next(s for s in report.sources if s.kind == "workflow_source" and s.source_id in selected.source_ids)
            self.assertEqual(source.content, DECLARATION)
            self.assertIn(h.identity.head_sha, source.locator)
            with patch("upgradepilot.cli.investigate_public_pull_request") as acquire:
                with redirect_stdout(io.StringIO()) as offline:
                    self.assertEqual(main(["--open-report", str(saved)]), 0)
                acquire.assert_not_called()
            self.assertIn("Declared in workflow", offline.getvalue())
            self.assertIn("Actual executed command, environment, consumption, installed state and failure cause are not established", offline.getvalue())
            self.assertEqual(live.getvalue().replace("Mode: new investigation report", "Mode: saved report; no live refresh").rsplit("Saved report:", 1)[0], offline.getvalue())
            self.assertIn(DECLARATION, render_report_source(report, source.source_id))

    def test_saved_declaration_rejects_source_mismatch(self):
        h = self.harness()
        result = investigate_public_pull_request("example/project", 7, selected_workflow_job=SELECTION, **h.kwargs())
        report = project_investigation_report(result)
        for changed in (
            lambda source: replace(source, locator="https://github.com/example/project/blob/main/chosen.yml"),
            lambda source: replace(source, content="wrong text"),
        ):
            altered = replace(report, sources=tuple(changed(source) if source.kind == "workflow_source" else source for source in report.sources))
            with self.assertRaises(ReportValidationError):
                encode_report(altered)

    def test_observed_ci_or_inventory_failure_is_not_replaced(self):
        for observed in (True, False):
            with self.subTest(observed=observed):
                h = self.harness()
                if observed:
                    h.set_workflow(DECLARATION)
                else:
                    h.actions_client.get_exact_head_workflow_runs.side_effect = GitHubAcquisitionError(
                        "Unavailable", reason="http_error", status_code=502,
                    )
                baseline = investigate_public_pull_request("example/project", 7, **h.kwargs())
                result = investigate_public_pull_request(
                    "example/project", 7, selected_workflow_job=SELECTION, **h.kwargs(),
                )
                self.assertEqual(result.ci_coverage_result, baseline.ci_coverage_result)
                self.assertEqual(result.runtime_dependency_state_result, baseline.runtime_dependency_state_result)
                self.assertIsNone(result.selected_workflow.declaration)
                self.assertNotIn(PATH, [c.args[1] for c in h.repository_client.get_exact_head_text_file.call_args_list])
                report = decode_report(encode_report(project_investigation_report(result)))
                self.assertEqual(report.action.state, "abstain")
                self.assertIn("Selected workflow declaration: unresolved", render_investigation_report(report))
                self.assertNotIn("Declared in workflow", render_investigation_report(report))

    def test_invalid_cli_selection_rejected_before_provider_access(self):
        for flags in (
            ["--select-workflow", PATH],
            ["--select-workflow", "../bad.yml", "--select-workflow-job", "test"],
            ["--select-workflow", PATH, "--select-workflow-job", "test", "--evidence-profile", "caller-signature"],
            ["--select-workflow", PATH, "--select-workflow-job", "test", "--open-report", "x"],
        ):
            with self.subTest(flags=flags), patch("upgradepilot.cli.investigate_public_pull_request") as acquire:
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                    main(["example/project", "7", *flags])
                self.assertEqual(error.exception.code, 2)
                acquire.assert_not_called()


if __name__ == "__main__":
    unittest.main()
