"""Test CLI presentation and exit policy independently of application orchestration."""

from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from packaging.tags import Tag
from test_github_client import _changed_file as github_changed_file
from test_github_client import _identity as github_identity
from test_github_client import _pull_request_payload, _response

from upgradepilot.ci.dependency_exercise import DependencyCICoverageResult
from upgradepilot.ci.dependency_state import RuntimeDependencyStateResult
from upgradepilot.cli import main
from upgradepilot.dependency.change import (
    DependencyChangeProblem,
    DependencyChangeSourceEvidence,
    DependencyVersionChange,
)
from upgradepilot.dependency.environment import RequirementsFileDependencyContext
from upgradepilot.github.actions import WorkflowJob, WorkflowRun, WorkflowStep
from upgradepilot.github.api import GitHubAcquisitionError, GitHubResponseError
from upgradepilot.github.identity import UpgradePilotInputError
from upgradepilot.github.pull_request import ChangedFile, PullRequestIdentity
from upgradepilot.impact.artifact_serviceability import (
    ArtifactServiceabilityEvidenceProblem,
    ArtifactServiceabilityImpactCandidate,
    PublishedWheelArtifact,
    evaluate_artifact_serviceability_impact,
)
from upgradepilot.investigation import (
    DependencySourceArtifactEnvironmentResult,
    PublicPullRequestInvestigation,
)
from upgradepilot.investigation_inputs import CIAcquisitionError
from upgradepilot.pypi.release import PackageReleaseEvidence
from upgradepilot.report import ReportFact, ReportSource
from upgradepilot.report_file import read_report, save_report
from upgradepilot.report_projection import project_investigation_report
from upgradepilot.target.artifact_environment import (
    TargetArtifactEnvironmentEvidence,
    TargetArtifactEnvironmentFact,
    TargetArtifactEnvironmentProblem,
)
from upgradepilot.target.python import TargetPythonDeclaration
from upgradepilot.upstream.repository import UpstreamRepositoryEvidence
from upgradepilot.workspace.native_representation import NativeReconstructionError


class CLITests(unittest.TestCase):
    def test_save_then_open_preserves_record_and_has_no_acquisition_or_token_access(
        self,
    ):
        investigation = _supported_investigation()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            with patch(
                "upgradepilot.cli.investigate_public_pull_request",
                return_value=investigation,
            ):
                status, original = _run(
                    ["example/project", "7", "--save-report", str(path)]
                )
            self.assertEqual(status, 0)
            original_bytes = path.read_bytes()
            with (
                patch("upgradepilot.cli.investigate_public_pull_request") as acquire,
                patch("upgradepilot.cli.os.getenv") as getenv,
            ):
                status, reopened = _run(["--open-report", str(path)])
            self.assertEqual(status, 0)
            acquire.assert_not_called()
            getenv.assert_not_called()
            self.assertEqual(path.read_bytes(), original_bytes)
            self.assertIn("Mode: saved report; no live refresh", reopened)
            self.assertIn("CI dependency coverage: no_successful_ci", reopened)
            # Same renderer and same semantic record; only the mode/save acknowledgement differ.
            before = original.replace(
                "Mode: new investigation report", "Mode: saved report; no live refresh"
            )
            self.assertEqual(before.rsplit("Saved report:", 1)[0], reopened)

    def test_open_argument_conflicts_are_rejected_before_acquisition(self):
        for argv in (
            ["example/project", "7", "--open-report", "x"],
            ["--open-report", "x", "--save-report", "y"],
            ["--open-report", "x", "--github-auth", "anonymous"],
            ["example/project", "7", "--show-facts", "source-1"],
            ["--open-workspace", "x", "--revision", "rev", "--show-facts", "source-1"],
            ["--open-report", "x", "--show-source", "source-1", "--show-facts", "source-2"],
            [],
        ):
            with (
                self.subTest(argv=argv),
                patch("upgradepilot.cli.investigate_public_pull_request") as acquire,
            ):
                with self.assertRaises(SystemExit) as error:
                    _run(argv)
                self.assertEqual(error.exception.code, 2)
                acquire.assert_not_called()

    def test_requested_save_failure_is_nonzero_even_after_report_display(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            path.write_text("existing")
            with patch(
                "upgradepilot.cli.investigate_public_pull_request",
                return_value=_supported_investigation(),
            ):
                status, output = _run(
                    ["example/project", "7", "--save-report", str(path)]
                )
            self.assertEqual(status, 5)
            self.assertIn("Dependency change: supported", output)
            self.assertIn("Report save failed", output)
            self.assertEqual(path.read_text(), "existing")

    def test_invalid_saved_file_is_validation_failure_and_never_an_investigation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            path.write_text("malformed")
            with patch("upgradepilot.cli.investigate_public_pull_request") as acquire:
                for selection in ([], ["--show-facts", "source-1"]):
                    with self.subTest(selection=selection):
                        status, output = _run(["--open-report", str(path), *selection])
                        self.assertEqual(status, 6)
                        self.assertIn("Saved report rejected", output)
            acquire.assert_not_called()

    def test_saved_fact_view_displays_only_the_selected_record_offline(self):
        report = project_investigation_report(_supported_investigation())
        artifact = ReportSource(
            "source-900", "artifact_capabilities", None,
            (ReportFact("removed_tag_1", "Removed tag", "py3-none-any"),),
            "saved comparison", None, "selected_facts", None, "publication scope only",
        )
        package = replace(
            artifact, source_id="source-901", kind="package_metadata",
            identity=(
                ReportFact("file_1_filename", "Distribution file", "sample-2.tar.gz"),
                ReportFact("file_2_filename", "Distribution file", "sample-2.whl\x1b"),
            ),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            save_report(replace(report, sources=(*report.sources, artifact, package)), path)
            saved = path.read_bytes()
            with (
                patch("upgradepilot.cli.investigate_public_pull_request") as acquire,
                patch("upgradepilot.cli.os.getenv") as getenv,
            ):
                for chosen, other in ((artifact, package), (package, artifact)):
                    with self.subTest(source=chosen.source_id):
                        status, output = _run(["--open-report", str(path), "--show-facts", chosen.source_id])
                        self.assertEqual(status, 0)
                        self.assertIn(f"Report: {report.report_id}", output)
                        self.assertIn(f"Source: {chosen.source_id} | {chosen.kind} | selected_facts", output)
                        self.assertIn("Observation time: not recorded", output)
                        self.assertIn("Preservation limit: publication scope only", output)
                        self.assertIn("Selected facts\n" + "\n".join(
                            f"{fact.label} [{fact.name}]: {fact.value.removesuffix(chr(27))}"
                            for fact in chosen.identity
                        ), output)
                        self.assertNotIn(other.source_id, output)
                        self.assertNotIn("\x1b", output)
            acquire.assert_not_called()
            getenv.assert_not_called()
            self.assertEqual(path.read_bytes(), saved)
            status, output = _run(["--open-report", str(path), "--show-source", artifact.source_id])
            self.assertEqual(status, 7)
            self.assertIn("no retained original text", output)

    def test_saved_fact_view_distinguishes_unavailable_sources(self):
        report = project_investigation_report(_supported_investigation())
        empty = ReportSource(
            "source-900", "artifact_capabilities", None, (), "saved comparison",
            None, "selected_facts", None, "publication scope only",
        )
        unsupported = replace(empty, source_id="source-901", kind="publisher_provenance")
        original = replace(
            empty, source_id="source-902", kind="target_source",
            retention="retained_text", content="literal source",
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            save_report(replace(report, sources=(*report.sources, empty, unsupported, original)), path)
            for source_id, reason in (
                ("source-999", "Unknown report source ID"),
                (empty.source_id, "no saved fact values"),
                (unsupported.source_id, "unavailable for publisher_provenance"),
                (original.source_id, "does not retain selected facts"),
            ):
                with self.subTest(source=source_id):
                    status, output = _run(["--open-report", str(path), "--show-facts", source_id])
                    self.assertEqual(status, 7)
                    self.assertIn(reason, output)
            status, output = _run(["--open-report", str(path), "--show-source", original.source_id])
            self.assertEqual(status, 0)
            self.assertIn("BEGIN LITERAL SOURCE TEXT\nliteral source", output)

    def test_exact_attempt_step_inspection_and_legacy_counts(self):
        investigation = _supported_investigation()
        head = investigation.pull_request.head_sha
        run = WorkflowRun(41, 10, "CI", "pull_request", head, "completed", "failure", 2)
        job = WorkflowJob(
            71, 41, "test (3.12)", head, "completed", "failure",
            (
                WorkflowStep(4, "Install\nFake heading\x1b[31m", "completed", "failure"),
                WorkflowStep(5, "Tests", "completed", "skipped"),
                WorkflowStep(8, "Post", "in_progress", None),
            ),
        )
        unavailable = replace(job, job_id=72, conclusion="success", steps=None)
        skipped = replace(job, job_id=73, name="Coverage", conclusion="skipped", steps=())
        result = replace(investigation, workflow_evidence=((run, (job, unavailable, skipped)),))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            with patch("upgradepilot.cli.investigate_public_pull_request", return_value=result):
                status, output = _run(["example/project", "7", "--save-report", str(path)])
            self.assertEqual(status, 0)
            report = read_report(path)
            source, = (item for item in report.sources if item.kind == "workflow_execution")
            self.assertIn(f"--show-facts {source.source_id}", output)
            self.assertNotIn("Fake heading", output)
            original = path.read_bytes()
            with patch("upgradepilot.cli.investigate_public_pull_request") as acquire:
                status, facts = _run(["--open-report", str(path), "--show-facts", source.source_id])
                acquire.assert_not_called()
            self.assertEqual(status, 0)
            self.assertEqual(path.read_bytes(), original)
            self.assertIn(f"Run: 41\nAttempt: 2\nExecution revision: {head}", facts)
            self.assertIn("Job 71 'test (3.12)'", facts)
            self.assertIn("Job 72 'test (3.12)'", facts)
            self.assertIn(r"4. 'Install\nFake heading\x1b[31m' | 'completed' | 'failure'", facts)
            self.assertNotIn("\nFake heading", facts)
            self.assertNotIn("\x1b", facts)
            self.assertIn("5. 'Tests' | 'completed' | 'skipped'", facts)
            self.assertIn("8. 'Post' | 'in_progress' | not reported", facts)
            self.assertIn("Step details unavailable in capture.", facts)
            self.assertIn("No step rows in captured job.", facts)
            self.assertIn("Step outcomes absent from the retained rows are unknown.", facts)

            legacy_source = replace(source, identity=tuple(
                fact for fact in source.identity
                if not fact.name.endswith("_reported_steps") and fact.name != "captured_job_count"
            ))
            legacy = replace(report, generator_version="2", sources=tuple(
                legacy_source if item == source else item for item in report.sources
            ))
            legacy_path = path.with_name("legacy.json")
            save_report(legacy, legacy_path)
            status, legacy_facts = _run([
                "--open-report", str(legacy_path), "--show-facts", source.source_id,
            ])
            self.assertEqual(status, 0)
            self.assertIn("Individual step outcomes were not saved in this report.", legacy_facts)
            self.assertIn("Captured step count: 3", legacy_facts)
            self.assertNotIn("Fake heading", legacy_facts)

    def test_duplicate_workflow_job_id_rejects_ambiguous_report(self):
        investigation = _supported_investigation()
        head = investigation.pull_request.head_sha
        run = WorkflowRun(41, 10, "CI", "pull_request", head, "completed", "success", 2)
        job = WorkflowJob(71, 41, "test", head, "completed", "success", ())
        evidence = ((run, (job, replace(job, name="different"))),)
        result = replace(investigation, workflow_evidence=evidence)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            with patch("upgradepilot.cli.investigate_public_pull_request", return_value=result):
                status, output = _run(["example/project", "7", "--save-report", str(path)])
            self.assertEqual(status, 8)
            self.assertIn("Duplicate workflow job ID in run 41 attempt 2", output)
            self.assertFalse(path.exists())

    def test_pre_result_acquisition_failure_does_not_fabricate_saved_report(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            with patch(
                "upgradepilot.cli.investigate_public_pull_request",
                side_effect=GitHubAcquisitionError("offline", reason="transport_error"),
            ):
                status, output = _run(
                    ["example/project", "7", "--save-report", str(path)]
                )
            self.assertEqual(status, 3)
            self.assertFalse(path.exists())
            self.assertNotIn("Maintainer action:", output)

    def test_partial_ci_report_saves_with_exit_3_and_opens_offline(self):
        investigation = replace(
            _supported_investigation(),
            ci_coverage_result=None,
            runtime_dependency_state_result=None,
            ci_acquisition_error=CIAcquisitionError(
                GitHubAcquisitionError("provider failure", reason="http_error", status_code=502),
                "listing workflow runs", None, (), (),
            ),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            with patch("upgradepilot.cli.investigate_public_pull_request", return_value=investigation):
                status, output = _run(["example/project", "7", "--save-report", str(path)])
                self.assertEqual(status, 3)
                original = path.read_bytes()
                self.assertEqual(_run(["example/project", "7", "--save-report", str(path)])[0], 5)
            with patch("upgradepilot.cli.investigate_public_pull_request", side_effect=AssertionError("offline")):
                reopened_status, reopened = _run(["--open-report", str(path)])
            self.assertEqual(reopened_status, 0)
            for display in (output, reopened):
                self.assertIn("Partial investigation report", display)
                self.assertIn("listing workflow runs (http_error, HTTP 502)", display)
                self.assertIn("Maintainer action: abstain", display)
            self.assertEqual(path.read_bytes(), original)

    def test_ordinary_revision_guard_refuses_before_changed_files(self):
        identity = github_identity(changed_files=1)
        for flag in ("--expected-base", "--expected-head"):
            with self.subTest(flag=flag), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "report.json"
                with patch(
                    "upgradepilot.github.api.GitHubPublicSession.get",
                    return_value=_response(_pull_request_payload(identity)),
                ) as get, patch("socket.socket.connect", side_effect=AssertionError("unexpected network")):
                    code, output = _run([
                        identity.repository, str(identity.number), flag, "f" * 40,
                        "--save-report", str(path),
                    ])
                self.assertEqual(code, 4, output)
                self.assertIn("differs from the frozen base/head", output)
                get.assert_called_once()
                self.assertTrue(get.call_args.args[0].endswith(f"/pulls/{identity.number}"))
                self.assertFalse(path.exists())
                self.assertNotIn("Maintainer action:", output)

    def test_ordinary_native_capture_refusal_returns_no_report_or_action(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            with patch(
                "upgradepilot.cli.investigate_public_pull_request",
                side_effect=NativeReconstructionError(
                    "native_resource_limit", "Scoped CI inputs exceeded capacity.",
                ),
            ):
                code, output = _run(["example/project", "7", "--save-report", str(path)])
            self.assertEqual(code, 8, output)
            self.assertIn("Investigation evidence rejected: native_resource_limit", output)
            self.assertNotIn("Maintainer action:", output)
            self.assertFalse(path.exists())

    def test_matching_ordinary_revision_guards_still_require_a_stable_reread(self):
        identity = github_identity(changed_files=1)
        moved = replace(identity, head_sha="f" * 40)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            with patch(
                "upgradepilot.github.api.GitHubPublicSession.get",
                side_effect=[
                    _response(_pull_request_payload(identity)),
                    _response([github_changed_file(1)]),
                    _response(_pull_request_payload(moved)),
                ],
            ) as get, patch("socket.socket.connect", side_effect=AssertionError("unexpected network")):
                code, output = _run([
                    identity.repository, str(identity.number),
                    "--expected-base", identity.base_sha.upper(),
                    "--expected-head", identity.head_sha,
                    "--save-report", str(path),
                ])
            self.assertEqual(code, 4, output)
            self.assertIn("identity changed while acquiring changed-file evidence", output)
            pr_url = f"https://api.github.com/repos/{identity.repository}/pulls/{identity.number}"
            self.assertEqual([call.args[0] for call in get.call_args_list], [
                pr_url, f"{pr_url}/files", pr_url,
            ])
            self.assertFalse(path.exists())
            self.assertNotIn("Maintainer action:", output)

    def test_supported_investigation_is_rendered_without_obsolete_claim_state(
        self,
    ) -> None:
        investigation = _supported_investigation()
        with patch(
            "upgradepilot.cli.investigate_public_pull_request",
            return_value=investigation,
        ) as investigate:
            exit_code, output = _run(["example/project", "7"])

        self.assertEqual(exit_code, 0)
        investigate.assert_called_once()
        self.assertIn("Dependency change: supported", output)
        self.assertIn("Package: demo", output)
        self.assertIn("Target Python declaration: available", output)
        self.assertIn("Target Python source: pyproject.toml @ ", output)
        self.assertIn("Target requires-python: >=3.10", output)
        self.assertNotIn("Target Python blob SHA:", output)
        self.assertIn("CI dependency coverage: no_successful_ci", output)
        self.assertIn("Package evidence: available", output)
        self.assertIn("Upstream repository: available", output)
        self.assertIn("Upstream repository identity: example/upstream", output)
        self.assertIn("Old package artifact evidence: not evaluated", output)
        self.assertIn("Artifact serviceability candidate: not evaluated", output)
        self.assertIn("Target artifact environments: not activated", output)
        self.assertIn("Artifact applicability: not evaluated", output)
        self.assertNotIn("Claim state:", output)
        self.assertNotIn("Accepted tag:", output)

    def test_artifact_candidate_and_target_evidence_render_proof_strength_without_tag_dump(
        self,
    ) -> None:
        investigation = _artifact_candidate_investigation()
        with patch(
            "upgradepilot.cli.investigate_public_pull_request",
            return_value=investigation,
        ):
            exit_code, output = _run(["example/project", "7"])

        self.assertEqual(exit_code, 0)
        self.assertIn("Old package artifact evidence: available", output)
        self.assertIn("Old published package: demo==1.0", output)
        self.assertIn("Artifact serviceability candidate: established", output)
        self.assertIn("Removed published wheel-tag capabilities: 1", output)
        self.assertIn("Added published wheel-tag capabilities: 1", output)
        self.assertIn("Proposed source distribution: unavailable", output)
        self.assertIn("Target artifact environments: 1", output)
        self.assertIn("Target artifact environment 1 source: requirements.txt", output)
        self.assertIn("Target artifact environment 1: available", output)
        self.assertIn("Workflow: .github/workflows/ci.yml @ ", output)
        self.assertIn("Job: test", output)
        self.assertIn("Runner: ubuntu-22.04", output)
        self.assertIn("Python: 3.9", output)
        self.assertIn("Dependency installation declaration: observed", output)
        self.assertIn("Exact wheel compatibility: unresolved", output)
        self.assertIn("Artifact applicability: unresolved", output)
        self.assertIn("Exact target wheel compatibility: not established", output)
        self.assertNotIn("cp39-cp39-manylinux_2_17_x86_64", output)
        self.assertNotIn("Maintainer recommendation", output)

    def test_artifact_target_problem_is_rendered_without_strengthening_applicability(
        self,
    ) -> None:
        investigation = _artifact_candidate_investigation(target_problem=True)
        with patch(
            "upgradepilot.cli.investigate_public_pull_request",
            return_value=investigation,
        ):
            exit_code, output = _run(["example/project", "7"])

        self.assertEqual(exit_code, 0)
        self.assertIn(
            "Target artifact environment 1: ambiguous_target_job_selection",
            output,
        )
        self.assertIn("Target selection remains ambiguous.", output)
        self.assertIn("Artifact applicability: unresolved", output)
        self.assertIn("Exact target wheel compatibility: not established", output)

    def test_artifact_evidence_problem_is_distinct_from_no_candidate(self) -> None:
        investigation = _artifact_problem_investigation()
        with patch(
            "upgradepilot.cli.investigate_public_pull_request",
            return_value=investigation,
        ):
            exit_code, output = _run(["example/project", "7"])

        self.assertEqual(exit_code, 0)
        self.assertIn("Artifact serviceability candidate: evidence problem", output)
        self.assertIn(
            "Artifact candidate problem: wheel_filename_uninterpretable", output
        )
        self.assertIn("Artifact candidate file: broken.whl", output)
        self.assertIn("Target artifact environments: not activated", output)
        self.assertIn("Artifact applicability: not evaluated", output)
        self.assertNotIn("Artifact serviceability candidate: not observed", output)

    def test_completed_artifact_comparison_can_render_no_candidate(self) -> None:
        investigation = _no_artifact_candidate_investigation()
        with patch(
            "upgradepilot.cli.investigate_public_pull_request",
            return_value=investigation,
        ):
            exit_code, output = _run(["example/project", "7"])

        self.assertEqual(exit_code, 0)
        self.assertIn("Old package artifact evidence: available", output)
        self.assertIn("Artifact serviceability candidate: not observed", output)
        self.assertIn(
            "comparison completed without a bounded published-wheel capability loss",
            output,
        )
        self.assertIn("Target artifact environments: not activated", output)
        self.assertIn("Artifact applicability: not evaluated", output)

    def test_dependency_problem_renders_downstream_stops(self) -> None:
        investigation = _problem_investigation()
        with patch(
            "upgradepilot.cli.investigate_public_pull_request",
            return_value=investigation,
        ):
            exit_code, output = _run(["example/project", "7"])

        self.assertEqual(exit_code, 0)
        self.assertIn("Dependency change: unsupported", output)
        self.assertIn("Target Python declaration: not activated", output)
        self.assertIn("CI dependency coverage: not evaluated", output)
        self.assertIn("Package evidence: not evaluated", output)
        self.assertIn("Upstream repository: not evaluated", output)
        self.assertIn("Old package artifact evidence: not evaluated", output)
        self.assertIn("Artifact serviceability candidate: not evaluated", output)
        self.assertIn("Target artifact environments: not activated", output)
        self.assertIn("Artifact applicability: not evaluated", output)
        self.assertIn("Target Python relevance: not evaluated", output)

    def test_input_error_maps_to_exit_2(self) -> None:
        with patch(
            "upgradepilot.cli.investigate_public_pull_request",
            side_effect=UpgradePilotInputError("bad input"),
        ):
            exit_code, output = _run(["bad", "7"])
        self.assertEqual(exit_code, 2)
        self.assertIn("Input rejected: bad input", output)

    def test_github_acquisition_error_maps_to_exit_3(self) -> None:
        with patch(
            "upgradepilot.cli.investigate_public_pull_request",
            side_effect=GitHubAcquisitionError(
                "missing",
                reason="not_found_or_inaccessible",
                status_code=404,
            ),
        ):
            exit_code, output = _run(["example/project", "7"])
        self.assertEqual(exit_code, 3)
        self.assertIn("Reason: not_found_or_inaccessible", output)
        self.assertIn("HTTP status: 404", output)

    def test_github_response_error_maps_to_exit_4(self) -> None:
        with patch(
            "upgradepilot.cli.investigate_public_pull_request",
            side_effect=GitHubResponseError("bad JSON"),
        ):
            exit_code, output = _run(["example/project", "7"])
        self.assertEqual(exit_code, 4)
        self.assertIn("bad JSON", output)


def _run(argv: list[str]) -> tuple[int, str]:
    stream = io.StringIO()
    with redirect_stdout(stream):
        exit_code = main(argv)
    return exit_code, stream.getvalue()


def _identity() -> PullRequestIdentity:
    return PullRequestIdentity(
        repository="example/project",
        number=7,
        title="Bump demo",
        state="open",
        merged=False,
        author="dependabot[bot]",
        base_ref="main",
        base_sha="a" * 40,
        head_ref="dependabot/demo",
        head_sha="b" * 40,
        changed_files=1,
    )


def _dependency() -> DependencyVersionChange:
    return DependencyVersionChange(
        package="demo",
        normalized_package="demo",
        old_version="1.0",
        proposed_version="1.1",
        source_evidence=(
            DependencyChangeSourceEvidence(
                path="requirements.txt",
                file_format="exact_requirement",
                extraction_method="changed_file_patch",
            ),
        ),
    )


def _package(version: str) -> PackageReleaseEvidence:
    return PackageReleaseEvidence(
        requested_package="demo",
        normalized_package="demo",
        requested_version=version,
        published_name="demo",
        published_version=version,
        source_url=f"https://pypi.org/pypi/demo/{version}/json",
        retrieved_at=datetime(2026, 8, 4, tzinfo=UTC),
        last_serial=1,
        distribution_files=(),
        project_urls=(),
    )


def _supported_investigation() -> PublicPullRequestInvestigation:
    dependency = _dependency()
    package = _package("1.1")
    upstream = UpstreamRepositoryEvidence(
        package_release=package,
        repository="example/upstream",
        source_candidates=(),
        provenance=(),
        provenance_unavailable_files=(),
    )
    return PublicPullRequestInvestigation(
        pull_request=_identity(),
        changed_files=(
            ChangedFile(
                filename="requirements.txt",
                status="modified",
                additions=1,
                deletions=1,
                changes=2,
                patch="-demo==1.0\n+demo==1.1",
            ),
        ),
        dependency_result=dependency,
        target_python_result=TargetPythonDeclaration(
            path="pyproject.toml",
            revision="b" * 40,
            requires_python=">=3.10",
        ),
        workflow_evidence=(),
        ci_coverage_result=DependencyCICoverageResult(
            state="no_successful_ci",
            reason="no_exact_head_workflows",
            detail="No workflows.",
            workflows=(),
        ),
        runtime_dependency_state_result=RuntimeDependencyStateResult(
            evaluation_state="no_admitted_candidate",
            reason="no_admitted_runtime_dependency_state_candidate",
            detail="Synthetic CLI fixture has no admitted command candidate.",
        ),
        package_result=package,
        upstream_repository_result=upstream,
    )


def _artifact_candidate() -> tuple[
    ArtifactServiceabilityImpactCandidate,
    PackageReleaseEvidence,
]:
    dependency = _dependency()
    identity = _identity()
    old_release = _package("1.0")
    proposed_release = _package("1.1")
    old_tag = Tag("cp39", "cp39", "manylinux_2_17_x86_64")
    proposed_tag = Tag("cp310", "cp310", "manylinux_2_17_x86_64")
    candidate = ArtifactServiceabilityImpactCandidate(
        pull_request=identity,
        dependency=dependency,
        old_release=old_release,
        proposed_release=proposed_release,
        target_repository=identity.repository,
        target_revision=identity.head_sha,
        mechanism_status="established",
        exposure_status="to_evaluate",
        consequence_status="possible",
        old_wheels=(
            PublishedWheelArtifact(
                filename="demo-1.0-cp39-cp39-manylinux_2_17_x86_64.whl",
                tags=frozenset({old_tag}),
            ),
        ),
        proposed_wheels=(
            PublishedWheelArtifact(
                filename="demo-1.1-cp310-cp310-manylinux_2_17_x86_64.whl",
                tags=frozenset({proposed_tag}),
            ),
        ),
        removed_wheel_tags=frozenset({old_tag}),
        added_wheel_tags=frozenset({proposed_tag}),
        old_source_distribution_available=False,
        proposed_source_distribution_available=False,
        exposure_proposition="Exact target wheel compatibility remains to evaluate.",
        possible_consequence="The target may lose a prebuilt wheel path.",
    )
    return candidate, old_release


def _artifact_candidate_investigation(
    *,
    target_problem: bool = False,
) -> PublicPullRequestInvestigation:
    base = _supported_investigation()
    candidate, old_release = _artifact_candidate()
    assessment = evaluate_artifact_serviceability_impact(candidate)
    dependency = candidate.dependency
    source_context = RequirementsFileDependencyContext(
        repository=candidate.target_repository,
        revision=candidate.target_revision,
        normalized_package=dependency.normalized_package,
        source_evidence=dependency.source_evidence[0],
    )

    if target_problem:
        target_result = TargetArtifactEnvironmentProblem(
            state="ambiguous_target_job_selection",
            repository=candidate.target_repository,
            revision=candidate.target_revision,
            workflow_path=".github/workflows/ci.yml",
            detail="Target selection remains ambiguous.",
        )
    else:
        target_result = TargetArtifactEnvironmentEvidence(
            repository=candidate.target_repository,
            revision=candidate.target_revision,
            workflow_path=".github/workflows/ci.yml",
            job="test",
            runner=TargetArtifactEnvironmentFact(
                value="ubuntu-22.04",
                source="runs-on declaration at line 4",
            ),
            python_version=TargetArtifactEnvironmentFact(
                value="3.9",
                source="setup-python python-version at line 8",
            ),
            dependency_installation_declaration="observed",
            installation_declaration_source="pip install -r requirements.txt",
            limitations=(),
        )

    return replace(
        base,
        package_result=candidate.proposed_release,
        old_package_result=old_release,
        artifact_serviceability_candidate_result=candidate,
        target_artifact_environment_results=(
            DependencySourceArtifactEnvironmentResult(
                dependency_source=source_context,
                target_environment=target_result,
            ),
        ),
        artifact_serviceability_impact_result=assessment,
    )


def _artifact_problem_investigation() -> PublicPullRequestInvestigation:
    base = _supported_investigation()
    old_release = _package("1.0")
    problem = ArtifactServiceabilityEvidenceProblem(
        state="wheel_filename_uninterpretable",
        release_version="1.0",
        filename="broken.whl",
        detail="Published wheel filename could not be interpreted.",
    )
    return replace(
        base,
        old_package_result=old_release,
        artifact_serviceability_candidate_result=problem,
    )


def _no_artifact_candidate_investigation() -> PublicPullRequestInvestigation:
    return replace(
        _supported_investigation(),
        old_package_result=_package("1.0"),
        artifact_serviceability_candidate_result=None,
    )


def _problem_investigation() -> PublicPullRequestInvestigation:
    return PublicPullRequestInvestigation(
        pull_request=_identity(),
        changed_files=(),
        dependency_result=DependencyChangeProblem(
            reason="no_supported_dependency_file",
            detail="No supported dependency file.",
        ),
        target_python_result=None,
        workflow_evidence=(),
        ci_coverage_result=None,
        runtime_dependency_state_result=None,
        package_result=None,
        upstream_repository_result=None,
    )


if __name__ == "__main__":
    unittest.main()
