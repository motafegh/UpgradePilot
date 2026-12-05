"""Offline handoff acceptance over fabricated ordinary matrix-CI captures."""
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from test_ci_matrix_runtime_association import _prefix_workflow
from test_investigation import _dependency, _run
from test_cli import _supported_investigation
from upgradepilot.cli import main
from upgradepilot.report_file import read_report, save_report
from upgradepilot.report_projection import project_investigation_report


def fabricated_capture(variant="associated"):
    """Ordinary producer path with mocked provider records, never a target run."""
    harness, workflow = _prefix_workflow()
    source = replace(workflow.definition, content=workflow.definition.content.split("  platform:")[0])
    linux, windows, _ = workflow.jobs
    jobs = (linux, windows)
    run = workflow.run
    if variant == "missing":
        jobs = (linux,)
    elif variant == "skipped":
        jobs = (linux, replace(windows, conclusion="skipped", steps=()))
    elif variant == "unassigned":
        jobs = (linux, replace(windows, job_id=999, name="Other", conclusion="skipped", steps=()))
    elif variant == "ambiguous":
        jobs = (linux, windows, replace(windows, job_id=999))
    elif variant == "attempt":
        run = replace(run, run_attempt=2)
    elif variant == "path":
        source = replace(source, path=".github/workflows/other.yml")
    elif variant == "coordinates":
        source = replace(source, content=source.content.replace("Linux, Windows", "Linux, macOS"))
    elif variant == "mixed":
        source = workflow.definition
        jobs = workflow.jobs
    elif variant == "other_job":
        jobs = (linux, replace(windows, job_id=999))
    elif variant == "head":
        head = "c" * 40
        # Change the frozen proposal in the normal simple producer fixture,
        # which is sufficient to exercise the identity gate before CI access.
        result = _supported_investigation()
        return project_investigation_report(replace(
            result, pull_request=replace(result.pull_request, head_sha=head),
            target_python_result=replace(result.target_python_result, revision=head)))
    harness.repository_client.get_exact_head_workflow_file.return_value = source
    harness.actions_client.get_exact_head_workflow_runs.return_value = (run,)
    harness.actions_client.get_workflow_jobs.return_value = jobs
    return project_investigation_report(_run(harness, _dependency()))


class SavedCIHandoffTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.left = self.root / "left report.json"
        self.right = self.root / "right report.json"

    def invoke(self, first, second, expected=0):
        save_report(first, self.left)
        save_report(second, self.right)
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        out = StringIO()
        with (patch("upgradepilot.cli.investigate_public_pull_request", side_effect=AssertionError),
              patch("upgradepilot.cli.AcquisitionSession", side_effect=AssertionError),
              patch("upgradepilot.cli.CheckpointStore.open", side_effect=AssertionError),
              patch("upgradepilot.cli.save_report", side_effect=AssertionError),
              patch("socket.socket.connect", side_effect=AssertionError),
              redirect_stdout(out)):
            code = main(["--compare-ci-coverage", str(self.left), str(self.right)])
        self.assertEqual(code, expected, out.getvalue())
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})
        self.assertEqual(read_report(self.left), first)
        self.assertEqual(read_report(self.right), second)
        self.assertEqual((first.action.state, second.action.state), ("abstain", "abstain"))
        if expected:
            self.assertIn("CI comparison refused", out.getvalue())
            self.assertNotIn("Declared job package;", out.getvalue())
        return out.getvalue()

    def test_same_aggregate_distinct_job_coverage(self):
        first, second = fabricated_capture(), fabricated_capture("missing")
        for report in (first, second):
            self.assertEqual(next(a.state for a in report.assessments if a.assessment_id == "ci"),
                             "supported_runtime_correlated")
        text = self.invoke(first, second)
        self.assertIn("slot 1; os=Windows (string)", text)
        self.assertIn("Left: associated reported job 301 (completed / success)", text)
        self.assertIn("Right: job evidence missing/unavailable", text)
        self.assertIn("Left: aggregate CI supported_runtime_correlated", text)
        self.assertIn("Right: aggregate CI supported_runtime_correlated", text)
        self.assertNotIn("slot 0;", text)
        self.assertIn(f"--open-report '{self.left}' --show-facts", text)
        self.assertIn(f"--open-report '{self.right}' --show-facts", text)
        self.assertIn("actions/runs/101/attempts/1", text)
        self.assertIn("not proof of command execution", text)

    def test_skip_not_missing(self):
        text = self.invoke(fabricated_capture("missing"), fabricated_capture("skipped"))
        self.assertIn("Left: job evidence missing/unavailable", text)
        self.assertIn("Right: explicit skipped 301 (completed / skipped)", text)

    def test_unassigned_skip_not_assigned(self):
        text = self.invoke(fabricated_capture(), fabricated_capture("unassigned"))
        self.assertIn("Right: job evidence missing/unavailable", text)
        self.assertIn("Right unassigned observation: explicit skipped 999", text)
        self.assertIn("declared origin unresolved", text)
        self.assertNotIn("Right: explicit skipped 999", text)

    def test_unresolved_correspondence(self):
        text = self.invoke(fabricated_capture(), fabricated_capture("ambiguous"))
        self.assertIn("Right: declared/runtime correspondence unresolved", text)

    def test_same_fields_not_equal_evidence(self):
        text = self.invoke(fabricated_capture(), fabricated_capture())
        self.assertIn("No difference in the compared declared-job", text)
        self.assertIn("equal evidence", text)

    def test_moved_proposal_refuses(self):
        text = self.invoke(fabricated_capture(), fabricated_capture("head"), 6)
        self.assertIn("different head/base", text)

    def test_moved_attempt_refuses(self):
        text = self.invoke(fabricated_capture(), fabricated_capture("attempt"), 6)
        self.assertIn("Incompatible observed scope", text)

    def test_mixed_declarations_refuse(self):
        text = self.invoke(fabricated_capture(), fabricated_capture("mixed"), 6)
        self.assertIn("scope unavailable or unresolved", text)

    def test_different_workflow_path_refuses(self):
        text = self.invoke(fabricated_capture(), fabricated_capture("path"), 6)
        self.assertIn("Incompatible observed scope", text)

    def test_missing_attempt_fact_refuses(self):
        right = fabricated_capture()
        source = next(s for s in right.sources if s.kind == "workflow_execution")
        missing = replace(source, identity=tuple(f for f in source.identity
                                                if f.name != "job_301_name"))
        right = replace(right, sources=tuple(missing if s == source else s for s in right.sources))
        self.assertIn("job identity fields are incomplete", self.invoke(fabricated_capture(), right, 6))

    def test_different_coordinates_refuse(self):
        text = self.invoke(fabricated_capture(), fabricated_capture("coordinates"), 6)
        self.assertIn("Incompatible observed scope", text)

    def test_different_associated_job_id_refuses(self):
        text = self.invoke(fabricated_capture(), fabricated_capture("other_job"), 6)
        self.assertIn("associated job IDs differ", text)

    def test_legacy_refusal(self):
        text = self.invoke(fabricated_capture(), replace(fabricated_capture(), generator_version="6"), 6)
        self.assertIn("Unsupported ordinary report generator", text)

    def test_unavailable_scope_refusal(self):
        text = self.invoke(fabricated_capture(), project_investigation_report(_supported_investigation()), 6)
        self.assertIn("Unavailable or mixed scope", text)

    def test_inconsistent_linked_producer_refuses(self):
        right = fabricated_capture()
        row = next(a for a in right.assessments if a.assessment_id == "ci-job-instance-1-0-1")
        source = next(s for s in right.sources if s.source_id in row.source_ids and s.kind == "producer_assessment")
        wrong = replace(source, identity=tuple(replace(f, value="0") if f.name == "expansion_slot" else f
                                                for f in source.identity))
        right = replace(right, sources=tuple(wrong if s == source else s for s in right.sources))
        self.assertIn("producer or required source links", self.invoke(fabricated_capture(), right, 6))

    def test_disputed_identity_refuses(self):
        right = fabricated_capture()
        source = next(s for s in right.sources if s.kind == "pull_request")
        wrong = replace(source, identity=tuple(replace(f, value="c" * 40) if f.name == "head_sha" else f
                                               for f in source.identity))
        right = replace(right, sources=tuple(wrong if s == source else s for s in right.sources))
        self.assertIn("PR source disagrees", self.invoke(fabricated_capture(), right, 6))

    def test_installed_invocation_and_corruption(self):
        save_report(fabricated_capture(), self.left)
        save_report(fabricated_capture("missing"), self.right)
        command = [sys.executable, "-I", "-m", "upgradepilot", "--compare-ci-coverage",
                   str(self.left), str(self.right)]
        before = self.left.read_bytes(), self.right.read_bytes()
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Right: job evidence missing/unavailable", result.stdout)
        self.assertEqual(before, (self.left.read_bytes(), self.right.read_bytes()))
        self.right.write_bytes(b"fabricated corrupt report")
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 6, result.stderr)
        self.assertIn("saved report rejected or unavailable", result.stdout)
        self.assertEqual(self.right.read_bytes(), b"fabricated corrupt report")

    def test_reject_other_modes(self):
        for flags in (["--compare-reports", "x", "y"], ["--open-report", "x"],
                      ["--github-auth", "token-env"], ["--workspace-store", "store"],
                      ["--preview-replay"], ["--save-report", "out"],
                      ["example/project", "7"], ["--expected-head", "b" * 40]):
            with self.subTest(flags=flags), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as exc:
                main(["--compare-ci-coverage", "left", "right", *flags])
            self.assertEqual(exc.exception.code, 2)
