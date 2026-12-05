"""Explicit projection of owned investigation facts into the shared report contract.

Read ``project_investigation_report`` for full results, ``project_ci_report`` for
admitted CI-only inputs, or ``project_caller_signature_report`` for native source-only
evidence, then their shared evidence-family mapping. No dataclass
reflection, domain reparsing, network acquisition or new impact/action inference occurs.
Each assessment cites its producer result; retained upstream text has its own exact source.
Absent inputs stay explicit, and an empty candidate horizon never becomes absence of risk.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
from urllib.parse import quote
from uuid import uuid4

from packaging.utils import canonicalize_version

from .caller_signature.analysis import fact_identity
from .caller_signature.evidence import SourceAnalysisRun, SourceAnalysisResult, SourceComparisonCandidate
from .caller_signature.source_evidence import CallerSignatureSources
from .ci.dependency_exercise import (
    DependencyCICoverageResult, WorkflowDependencyCoverageInput,
    WorkflowDependencyCoverageResult,
)
from .ci.consumption import StaticDependencyConsumptionEvidence
from .ci.job_log_diagnostic import CIJobLogDiagnostic
from .ci.selected_workflow import SelectedWorkflowObservation
from .ci.dependency_state import (
    RequirementSatisfiedAtCommandCompletion,
    RuntimeDependencyStateResult,
)
from .dependency.change import DependencyChangeProblem, DependencyVersionChange
from .dependency.package_manager_semantics import (
    DirectRequirementHandlingFact,
    InstallationDestinationFact,
    ManagerEnvironmentSelectionFact,
    PackageMutationModeFact,
)
from .github.actions import WorkflowJob, WorkflowRun
from .github.changelog import ChangelogPathDiscoveryProblem
from .github.pull_request import PullRequestIdentity
from .github.tag import GitHubTagCommitProblem
from .github.workflow_definition import StepsJobDefinition, WorkflowDefinition
from .github.workflow_specialization import (
    WorkflowJobInstance, WorkflowJobInstanceIdentity, literal_job_name_prefix,
)
from .impact.artifact_python_compatibility import DeclaredPythonReleaseCompatibility
from .impact.artifact_serviceability import (
    ArtifactServiceabilityEvidenceProblem,
    ArtifactServiceabilityImpactCandidate,
    TargetWheelCompatibilityEvidence,
)
from .investigation import PublicPullRequestInvestigation
from .investigation_inputs import CIAcquisitionError
from .maintainer_action import synthesize_maintainer_action
from .pypi.release import (
    PackageReleaseEvidence,
    PackageReleaseEvidenceWithAdvisories,
    PackageReleaseIndexProblem,
    PackageReleaseProblem,
    PackageReleaseResult,
)
from .report import (
    CIReport,
    InvestigationReport,
    ReportAction,
    ReportAssessment,
    ReportFact,
    ReportFinding,
    ReportSource,
    ReportUnknown,
    _setup_failure_gap_overview,
    _declared_python_review_hint,
    _uniform_python_floor_transition,
)
from .report_file import ReportValidationError, serialized_source_fact_bytes
from .target.artifact_environment import TargetArtifactEnvironmentEvidence
from .target.python import TargetPythonDeclaration
from .upstream.claim import GroundedPythonSupportDropClaim
from .upstream.interval import (
    AuthoritativeUpstreamIntervalEvidence,
    TaggedChangelogEvidence,
    UpstreamAuthoritySourceProblem,
)
from .upstream.interval_evidence import CrossedReleaseIndexSelectionProblem
from .upstream.repository import UpstreamRepositoryEvidence
from .workspace.native_boundary import CapturedNativeBoundary, exact_investigation_target
from .workspace.native_projection import (
    CallerSignatureNativeProjection, reconstruct_caller_signature_projection,
    reconstruct_ci_job_log_diagnostic, reconstruct_pull_request_description,
)
from .workspace.native_representation import NativeReconstructionError


_REPORTED_STEP_DETAIL_BYTES = 128 * 1024


def _fact(name: str, label: str, value: object) -> ReportFact:
    return ReportFact(name, label, str(value) if value is not None else "not recorded")


class _ReportEvidence:
    """Shared invocation-local report accumulation, independent of application scope."""

    def __init__(self) -> None:
        self.assessments: list[ReportAssessment] = []
        self.sources: list[ReportSource] = []
        self.findings: list[ReportFinding] = []
        self.unknowns: list[ReportUnknown] = []

    def source(
        self,
        kind: str,
        *,
        locator: str | None = None,
        identity: tuple[ReportFact, ...] = (),
        method: str,
        content: str | None = None,
        retrieved_at: str | None = None,
        limitation: str = "Original input content is not retained in this report.",
    ) -> str:
        source_id = f"source-{len(self.sources) + 1}"
        retention = (
            "producer_result"
            if kind == "producer_assessment"
            else "retained_text"
            if content is not None
            else "selected_facts"
            if kind
            in {
                "package_metadata",
                "workflow_execution",
                "artifact_capabilities",
                "publisher_provenance",
            }
            else "reference_only"
        )
        self.sources.append(
            ReportSource(
                source_id,
                kind,
                locator,
                identity,
                method,
                retrieved_at,
                retention,
                content,
                limitation,
            )
        )
        return source_id

    def assess(
        self,
        assessment_id: str,
        topic: str,
        owner: str,
        state: str,
        detail: str,
        *,
        reason: str = "recorded_owner_result",
        status: str = "available",
        strength: str = "recorded_fact",
        proposition: str,
        facts: tuple[ReportFact, ...] = (),
        source_ids: tuple[str, ...] = (),
        limitations: tuple[str, ...] = (),
        question: str | None = None,
        consequence: str = "A maintainer-action consequence is not established.",
    ) -> None:
        producer = self.source(
            "producer_assessment",
            method=owner,
            identity=(
                _fact("assessment_id", "Assessment", assessment_id),
                _fact("state", "Recorded state", state),
                _fact("reason", "Recorded reason", reason),
            )
            + facts,
            content=detail,
            limitation="Retained producer assessment, not the original raw input.",
        )
        refs = (producer,) + source_ids
        self.assessments.append(
            ReportAssessment(
                assessment_id,
                topic,
                owner,
                state,
                status,
                reason,
                detail,
                proposition,
                strength,
                refs,
                facts,
                limitations,
            )
        )
        if status == "available":
            self.findings.append(ReportFinding(assessment_id, detail, strength, refs))
        if question is not None:
            self.unknowns.append(
                ReportUnknown(assessment_id, question, detail, refs, consequence)
            )

    def not_evaluated(
        self,
        assessment_id: str,
        topic: str,
        owner: str,
        state: str = "not evaluated",
        *,
        detail: str = "This branch has no evaluated result in the recorded investigation.",
        source_ids: tuple[str, ...] = (),
    ) -> None:
        self.assess(
            assessment_id,
            topic,
            owner,
            state,
            detail,
            reason="not_evaluated",
            status="not_evaluated",
            strength="unresolved",
            proposition="No positive or negative conclusion was established.",
            source_ids=source_ids,
            question=f"What does the {topic.lower()} branch establish?",
        )


class _ReportProjection(_ReportEvidence):
    """Full-report context; the partial CI route never fabricates this application result."""

    def __init__(self, result: PublicPullRequestInvestigation) -> None:
        super().__init__()
        self.result = result


def project_ci_report(
    *,
    pull_request: PullRequestIdentity,
    dependency_result: DependencyVersionChange | DependencyChangeProblem,
    workflow_evidence: tuple[tuple[WorkflowRun, tuple[WorkflowJob, ...]], ...],
    ci_coverage_result: DependencyCICoverageResult | None,
    runtime_dependency_state_result: RuntimeDependencyStateResult | None,
    workflow_inputs: tuple[WorkflowDependencyCoverageInput, ...] = (),
) -> CIReport:
    """Copy admitted CI-native fields through the full report's single CI mapping.

    The normal partial caller is a validated CINativeProjection. Its reconstruction
    owns material/target validity; this function neither revalidates that boundary nor
    evaluates domains. None means no evaluated result, not absent risk. No full
    investigation, model interpretation or maintainer synthesis is needed or invented.
    """
    p = _ReportEvidence()
    _project_ci(
        p, pull_request=pull_request, workflow_evidence=workflow_evidence,
        dependency_result=dependency_result,
        ci_coverage_result=ci_coverage_result,
        runtime_dependency_state_result=runtime_dependency_state_result,
        workflow_inputs=workflow_inputs,
    )
    identity = _pull_request_identity(pull_request)
    if isinstance(dependency_result, DependencyVersionChange):
        identity += (
            _fact("package", "Dependency", dependency_result.normalized_package),
            _fact("old_version", "Old version", dependency_result.old_version),
            _fact("proposed_version", "Proposed version", dependency_result.proposed_version),
        )
    else:
        identity += (_fact("dependency_problem", "Dependency transition problem", dependency_result.reason),)
    return CIReport(
        identity, tuple(p.assessments), tuple(p.findings), tuple(p.unknowns),
        tuple(p.sources),
        (
            "Recorded CI owner results only; no live refresh or new domain evaluation.",
            "Static declarations, correlated execution and command-completion state retain different scopes.",
            "This view establishes neither whole-update compatibility nor maintainer-action permission.",
            "Source references do not retain original raw inputs; capture provenance/gaps belong to the supplying boundary.",
        ),
    )


def _pull_request_identity(pr: PullRequestIdentity) -> tuple[ReportFact, ...]:
    return (
        _fact("repository", "Repository", pr.repository),
        _fact("pull_number", "PR", pr.number),
        _fact("title", "Title", pr.title),
        _fact("author", "Author", pr.author),
        _fact("state", "State", pr.state),
        _fact("merged", "Merged", str(pr.merged).lower()),
        _fact("base_ref", "Base ref", pr.base_ref),
        _fact("base_sha", "Base", pr.base_sha),
        _fact("head_ref", "Head ref", pr.head_ref),
        _fact("head_sha", "Head", pr.head_sha),
    )


def project_investigation_report(
    result: PublicPullRequestInvestigation,
    *,
    auth_mode: str = "anonymous",
    now: datetime | None = None,
) -> InvestigationReport:
    """Copy available evidence and explicitly scoped unknowns; do not rerun analysis."""
    if auth_mode not in {"anonymous", "token-env"}:
        raise ValueError("unsupported declared authentication mode")
    produced = now or datetime.now(UTC)
    if produced.tzinfo is None or produced.utcoffset() is None:
        raise ValueError("report generation time must be timezone-aware")
    p = _ReportProjection(result)
    pr = result.pull_request
    identity = _pull_request_identity(pr)
    pr_source = _project_pull_request_source(p, identity)
    _project_dependency(p, pr_source)
    _project_ci(
        p, pull_request=pr, workflow_evidence=result.workflow_evidence,
        dependency_result=result.dependency_result,
        ci_coverage_result=result.ci_coverage_result,
        runtime_dependency_state_result=result.runtime_dependency_state_result,
        workflow_inputs=result.ci_workflow_inputs,
        acquisition_error=result.ci_acquisition_error,
    )
    _project_selected_workflow(p, result.selected_workflow)
    _project_packages(p)
    _project_upstream(p)
    _project_artifact(p)
    _project_python_target(p)
    synthesis = synthesize_maintainer_action(result)
    action = ReportAction(
        synthesis.action,
        synthesis.decisive_reasons,
        synthesis.residual_uncertainty,
        synthesis.limitations,
        synthesis.claim_limits,
    )
    try:
        product_version = version("upgradepilot")
    except PackageNotFoundError:
        product_version = None
    report = InvestigationReport(
        str(uuid4()),
        produced.astimezone(UTC).isoformat(),
        "9" if any(item.python_compatibility is not None for item in result.target_artifact_environment_results)
        else "8" if result.selected_workflow is not None else "7",
        product_version,
        auth_mode,
        (
            "Code revision, model/prompt/config identity and complete operation history are not recorded.",
            "Generation time identifies report production; unavailable acquisition times remain unavailable.",
        ),
        identity,
        tuple(p.assessments),
        tuple(p.findings),
        tuple(p.unknowns),
        action,
        tuple(p.sources),
        (
            "Original workflow files/logs, dependency source files and arbitrary target code are not fully retained.",
            "Source references are availability-dependent; opening does not retrieve them.",
            "This record cannot replay analysis, resume an agent, or establish compatibility.",
            "A file digest detects corruption, not authenticity or evidence truth.",
        ),
    )

    # Mark only new records that can support this source-bound view. Historical
    # generators keep their previous rendering; no evidence is re-acquired.
    if _uniform_python_floor_transition(report):
        return replace(report, generator_version="12")
    if _declared_python_review_hint(report):
        return replace(report, generator_version="11")
    return replace(report, generator_version="10") if _setup_failure_gap_overview(report) else report


def _project_selected_workflow(p: _ReportEvidence, observation: SelectedWorkflowObservation | None) -> None:
    if observation is None:
        return
    selection = observation.selection
    identity = (
        _fact("repository", "Repository", observation.repository),
        _fact("workflow_revision", "Exact head", observation.revision),
        _fact("workflow_path", "Workflow path", selection.workflow_path),
        _fact("static_job", "Static job ID", selection.job),
    )
    locator = _repository_file_locator(observation.repository, observation.revision, selection.workflow_path)
    source = observation.workflow
    ref = p.source(
        "workflow_source", locator=locator, identity=identity + (
            (_fact("sha256", "Workflow text SHA-256", sha256(source.content.encode("utf-8")).hexdigest()),)
            if source is not None else ()
        ), method="explicit exact-head workflow selection",
        content=source.content if source is not None else None,
        retrieved_at=observation.retrieved_at,
        limitation="Selected static workflow only; no observed run or executed command is implied.",
    )
    declaration = observation.declaration
    limits = (
        "Actual executed command, environment, consumption, installed state and failure cause are not established by this declaration.",
        "The configured directory and literal command are static syntax; conditions, checkout, shell state and effective installer options are not evaluated here.",
    )
    facts = identity
    if declaration is not None:
        facts += (
            _fact("dependency_path", "Declared dependency source", declaration.source_path),
            _fact("step_index", "Static step source index (zero-based)", declaration.step_index),
            _fact("run_line", "YAML run declaration starts at line", declaration.run_line),
            _fact("command_order", "Command source order (zero-based)", declaration.command_order),
            _fact("command_rows", "Command rows in run text (zero-based)",
                  f"{declaration.command_start_row}-{declaration.command_end_row}"),
            _fact("declared_command", "Declared command", declaration.command),
            _fact("working_directory", "Static configured working directory", declaration.working_directory),
        )
    p.assess(
        "selected-workflow-declaration", "Selected workflow install declaration",
        "ci.selected_workflow", "declared" if declaration is not None else "unresolved",
        "Declared in workflow" if declaration is not None else "No admitted install declaration for the explicit selection.",
        reason=observation.reason,
        status="available" if declaration is not None else "problem",
        strength="recorded_fact" if declaration is not None else "unresolved",
        proposition="One selected exact-head source declaration, not runtime evidence.",
        facts=facts, source_ids=(ref,), limitations=limits,
    )


def project_selected_workflow_view(observation: SelectedWorkflowObservation) -> CIReport:
    """A narrow native-only consumer when the exact ordinary report was not delivered."""
    evidence = _ReportEvidence()
    _project_selected_workflow(evidence, observation)
    return CIReport(
        (), tuple(evidence.assessments), tuple(evidence.findings),
        tuple(evidence.unknowns), tuple(evidence.sources),
        ("Selected static declaration only; retained ordinary report/action absent.",),
    )


def validate_selected_workflow_report(
    report: InvestigationReport, observation: SelectedWorkflowObservation,
) -> None:
    """Check that the retained report copied this exact native observation.

    Compare the existing typed projection, not a newly generated investigation report.
    Source IDs are report-local; all other source/assessment fields must agree.
    """
    expected = _ReportEvidence()
    _project_selected_workflow(expected, observation)
    wanted, = expected.assessments
    actual = next((a for a in report.assessments if a.assessment_id == wanted.assessment_id), None)
    if actual is None or len(actual.source_ids) != len(wanted.source_ids):
        raise ReportValidationError("Selected workflow report lacks the native observation.")
    if replace(wanted, source_ids=actual.source_ids) != actual:
        raise ReportValidationError("Selected workflow report differs from the native observation.")
    by_id = {source.source_id: source for source in report.sources}
    expected_by_id = {source.source_id: source for source in expected.sources}
    for expected_id, actual_id in zip(wanted.source_ids, actual.source_ids, strict=True):
        if replace(expected_by_id[expected_id], source_id=actual_id) != by_id.get(actual_id):
            raise ReportValidationError("Selected workflow report source differs from native provenance.")


def _project_pull_request_source(
    p: _ReportProjection, identity: tuple[ReportFact, ...]
) -> str:
    """Attribute a source from Workspace without promoting copied text to a finding.

    Only unsupported decoding is optional unavailability. Corruption, substituted inputs
    and target mismatch must reach the caller as an integrity failure.
    """
    result = p.result
    description = None
    state = "not_recorded"
    limitation = "PR description was not recorded in this investigation."
    if result.workspace_revision is not None:
        try:
            description = reconstruct_pull_request_description(
                result.workspace_revision.boundary,
                expected_target=exact_investigation_target(
                    result.pull_request, result.dependency_result
                ),
            )
        except NativeReconstructionError as exc:
            if exc.reason not in {
                "unsupported_native_codec", "unsupported_native_semantic_version"
            }:
                raise
            state = "unsupported"
            limitation = f"PR description unavailable: {exc.reason}."
    if description is not None:
        state = description.state
        limitation = (
            f"Initial PR body observation: {state}; retention bound 262144 UTF-8 bytes. "
            "PR-authored/copied context is unverified; upstream coverage is unassessed. "
            "Later PR edits are not refreshed; this source grants no finding or action permission."
        )
        identity += (
            _fact("description_source_url", "Observed API source", description.source_url),
            _fact("description_utf8_bytes", "Description UTF-8 bytes", description.utf8_bytes),
            _fact("description_sha256", "Description SHA-256", description.content_sha256),
        )
    identity += (_fact("description_state", "PR description state", state),)
    return p.source(
        "pull_request",
        locator=f"https://github.com/{result.pull_request.repository}/pull/{result.pull_request.number}",
        identity=identity,
        method="exact PR base/head identity acquisition; initial PR body observation",
        content=description.text if description is not None else None,
        retrieved_at=description.observed_at.isoformat() if description is not None else None,
        limitation=limitation,
    )


def _project_dependency(p: _ReportProjection, pr_source: str) -> None:
    result = p.result
    dependency = result.dependency_result
    changed = tuple(
        _fact(f"changed_file_{i}", "Changed file", f"{f.filename} ({f.status})")
        for i, f in enumerate(result.changed_files, 1)
    )
    if not isinstance(dependency, DependencyVersionChange):
        p.assess(
            "dependency",
            "Dependency change",
            "dependency.change",
            "unsupported",
            dependency.detail,
            reason=dependency.reason,
            status="problem",
            strength="unresolved",
            proposition="One supported exact dependency transition was not established.",
            facts=changed,
            source_ids=(pr_source,),
            question="What exact dependency transition is supported?",
        )
        return
    refs = []
    for evidence in dependency.source_evidence:
        refs.append(
            p.source(
                "dependency_source",
                method=evidence.extraction_method,
                locator=_repository_file_locator(
                    result.pull_request.repository,
                    result.pull_request.head_sha,
                    evidence.path,
                ),
                identity=(
                    _fact("path", "Dependency evidence", evidence.path),
                    _fact("format", "Format", evidence.file_format),
                    _fact("base_sha", "Base", result.pull_request.base_sha),
                    _fact("head_sha", "Head", result.pull_request.head_sha),
                ),
            )
        )
    p.assess(
        "dependency",
        "Dependency change",
        "dependency.change",
        "supported",
        "One supported exact dependency version transition was established.",
        proposition="Exact version transition only, not installation or compatibility.",
        facts=(
            _fact("package", "Package", dependency.package),
            _fact(
                "normalized_package",
                "Normalized package",
                dependency.normalized_package,
            ),
            _fact("old_version", "Old version", dependency.old_version),
            _fact("proposed_version", "Proposed version", dependency.proposed_version),
        )
        + changed,
        source_ids=(pr_source, *refs),
        limitations=dependency.limitations,
    )


def _reported_job_steps(job: WorkflowJob) -> ReportFact:
    if job.steps is None:
        detail = "Step details unavailable in capture."
    elif not job.steps:
        detail = "No step rows in captured job."
    else:
        # Quoting provider fields keeps names and unfamiliar statuses inside one row.
        rows = []
        for step in job.steps:
            conclusion = repr(step.conclusion) if step.conclusion is not None else "not reported"
            rows.append(f"{step.number}. {step.name!r} | {step.status!r} | {conclusion}")
        detail = "\n".join(rows)
    return _fact(f"job_{job.job_id}_reported_steps", "Reported steps", detail)


def _attempt_step_facts(
    jobs: tuple[WorkflowJob, ...], available_bytes: int,
    *, summary: tuple[ReportFact, ...] = (),
) -> tuple[tuple[ReportFact, ...], int]:
    """Admit detail for the whole attempt or keep only its inventory."""
    facts = []
    used_bytes = 0
    for job in jobs:
        fact = _reported_job_steps(job)
        used_bytes += serialized_source_fact_bytes(fact)
        if used_bytes > available_bytes:
            return (
                (_fact("reported_steps_omission", "Reported step detail",
                       "Omitted for this attempt because the report's step-detail budget would be exceeded."),),
                0,
            )
        facts.append(fact)
    # The compact view shares the budget and never displaces already retained rows.
    summary_bytes = sum(serialized_source_fact_bytes(fact) for fact in summary)
    if used_bytes + summary_bytes <= available_bytes:
        facts.extend(summary)
        used_bytes += summary_bytes
    return tuple(facts), used_bytes


def _reported_failed_step_pair(
    run: WorkflowRun, jobs: tuple[WorkflowJob, ...], head: str,
) -> tuple[ReportFact, ...]:
    """Select two directly reported adjacent outcomes from one unambiguous job."""
    if (run.event, run.head_sha, run.status, run.conclusion) != (
        "pull_request", head, "completed", "failure",
    ) or len(jobs) != 1:
        return ()
    job, = jobs
    if (job.run_id, job.head_sha, job.status, job.conclusion) != (
        run.run_id, head, "completed", "failure",
    ) or not job.steps:
        return ()

    steps = {step.number: step for step in job.steps}
    failures = [step for step in job.steps if (step.status, step.conclusion) == ("completed", "failure")]
    if len(steps) != len(job.steps) or len(failures) != 1:
        return ()
    failed, = failures
    skipped = steps.get(failed.number + 1)
    if skipped is None or (skipped.status, skipped.conclusion) != ("completed", "skipped"):
        return ()
    prefix = f"job_{job.job_id}_"
    return (
        _fact(prefix + "failed_step_number", "Failed step number", failed.number),
        _fact(prefix + "failed_step_name", "Failed step label", failed.name),
        _fact(prefix + "skipped_step_number", "Following skipped step number", skipped.number),
        _fact(prefix + "skipped_step_name", "Following skipped step label", skipped.name),
    )


def _project_ci(
    p: _ReportEvidence, *, pull_request: PullRequestIdentity,
    dependency_result: DependencyVersionChange | DependencyChangeProblem,
    workflow_evidence: tuple[tuple[WorkflowRun, tuple[WorkflowJob, ...]], ...],
    ci_coverage_result: DependencyCICoverageResult | None,
    runtime_dependency_state_result: RuntimeDependencyStateResult | None,
    workflow_inputs: tuple[WorkflowDependencyCoverageInput, ...],
    acquisition_error: CIAcquisitionError | None = None,
) -> None:
    run_refs = []
    remaining_step_bytes = _REPORTED_STEP_DETAIL_BYTES
    for run, jobs in workflow_evidence:
        if len({job.job_id for job in jobs}) != len(jobs):
            raise ReportValidationError(
                f"Duplicate workflow job ID in run {run.run_id} attempt {run.run_attempt}."
            )
        summary = (
            _reported_failed_step_pair(run, jobs, pull_request.head_sha)
            if len(workflow_evidence) == 1 else ()
        )
        step_facts, used_bytes = _attempt_step_facts(jobs, remaining_step_bytes, summary=summary)
        remaining_step_bytes -= used_bytes
        run_refs.append(
            p.source(
                "workflow_execution",
                method="exact-head run and captured-attempt jobs acquisition",
                locator=f"https://github.com/{pull_request.repository}/actions/runs/{run.run_id}/attempts/{run.run_attempt}",
                identity=(
                    _fact("workflow_name", "Workflow", run.name),
                    _fact("run_id", "Run", run.run_id),
                    _fact("run_attempt", "Attempt", run.run_attempt),
                    _fact("head_sha", "Execution revision", run.head_sha),
                    _fact("status", "Status", run.status),
                    _fact("conclusion", "Conclusion", run.conclusion),
                    _fact("captured_job_count", "Captured jobs", len(jobs)),
                )
                + tuple(
                    fact
                    for job in jobs
                    for fact in (
                        _fact(f"job_{job.job_id}_name", "Job", job.name),
                        _fact(
                            f"job_{job.job_id}_head_sha",
                            "Job execution revision",
                            job.head_sha,
                        ),
                        _fact(f"job_{job.job_id}_status", "Job status", job.status),
                        _fact(
                            f"job_{job.job_id}_conclusion",
                            "Job conclusion",
                            job.conclusion,
                        ),
                        _fact(
                            f"job_{job.job_id}_steps",
                            "Job steps",
                            "not retained" if job.steps is None else len(job.steps),
                        ),
                    )
                )
                + step_facts,
            )
        )
    ci = ci_coverage_result
    command_scopes: dict[int, tuple[
        StaticDependencyConsumptionEvidence, tuple[ReportFact, ...], tuple[str, ...]
    ]] = {}
    if workflow_inputs and (
        workflow_evidence != tuple((item.run, item.jobs) for item in workflow_inputs)
        or (ci is not None and len(ci.workflows) != len(workflow_inputs))
    ):
        raise ReportValidationError("CI report inputs do not match the recorded workflows.")
    if acquisition_error is not None:
        definition_refs = tuple(
            p.source(
                "workflow_source",
                locator=_repository_file_locator(source.repository, source.revision, source.path),
                identity=(
                    _fact("path", "Workflow path", source.path),
                    _fact("revision", "Static revision", source.revision),
                ),
                method="exact-head workflow file acquisition",
                limitation="The file was acquired. CI coverage was not evaluated after acquisition stopped.",
            )
            for source in acquisition_error.observed_definitions
        )
        facts = (_fact("operation", "Failed acquisition operation", acquisition_error.operation),)
        if acquisition_error.status_code is not None:
            facts += (_fact("http_status", "HTTP status", acquisition_error.status_code),)
        if acquisition_error.run is not None:
            facts += (
                _fact("run_id", "Run", acquisition_error.run.run_id),
                _fact("run_attempt", "Attempt", acquisition_error.run.run_attempt),
            )
        p.assess(
            "ci", "CI dependency coverage", "investigation_inputs.prepare_ci_evidence",
            "acquisition_failed", acquisition_error.detail,
            reason=acquisition_error.reason, status="problem", strength="unresolved",
            proposition="CI dependency coverage remains unevaluated after acquisition stopped.",
            facts=facts, source_ids=(*run_refs, *definition_refs),
            limitations=("Referenced attempts contain fully acquired job lists. The investigation's CI inventory and coverage are incomplete.",),
            question="What would the missing exact CI evidence establish about dependency consumption?",
        )
    elif ci is None:
        p.not_evaluated("ci", "CI dependency coverage", "ci.dependency_exercise")
    else:
        unresolved = ci.state != "supported_runtime_correlated"
        p.assess(
            "ci",
            "CI dependency coverage",
            "ci.dependency_exercise",
            ci.state,
            ci.detail,
            reason=ci.reason,
            proposition="Static consumption and exact-attempt command correlation; not changed-version use or compatibility.",
            source_ids=tuple(run_refs),
            question="Was static dependency consumption correlated to successful exact-attempt execution?"
            if unresolved
            else None,
        )
        command_index = 0
        for i, workflow in enumerate(ci.workflows, 1):
            workflow_ref = p.source(
                "workflow_source",
                method="static workflow interpretation",
                locator=_repository_file_locator(
                    pull_request.repository,
                    pull_request.head_sha,
                    workflow.workflow_path,
                ),
                identity=(
                    _fact("path", "Workflow path", workflow.workflow_path),
                    _fact("revision", "Static revision", pull_request.head_sha),
                ),
            )
            workflow_input = workflow_inputs[i - 1] if workflow_inputs else None
            if workflow_input is not None and workflow_input.definition.path != workflow.workflow_path:
                raise ReportValidationError("CI report workflow path differs from its input.")
            scoped_sources = (workflow_ref, run_refs[i - 1]) if workflow_input is not None else ()
            instance_facts = (
                _project_scoped_ci_jobs(p, i, workflow, workflow_input, scoped_sources)
                if workflow_input is not None else {}
            )
            for candidate in workflow.direct_requirements_candidates:
                command_index += 1
                if candidate.job_instance in instance_facts:
                    command_scopes[command_index] = (
                        candidate, instance_facts[candidate.job_instance], scoped_sources,
                    )
            facts = [
                _fact(
                    "static_consumption",
                    "Static consumption",
                    workflow.consumption_state,
                ),
                _fact(
                    "static_exercise",
                    "Static direct exercise",
                    workflow.direct_exercise_state,
                ),
                _fact(
                    "runtime_consumption",
                    "Runtime consumption correlation",
                    workflow.runtime_consumption_state,
                ),
                _fact(
                    "runtime_exercise",
                    "Runtime direct exercise correlation",
                    workflow.runtime_direct_exercise_state,
                ),
            ]
            if isinstance(dependency_result, DependencyVersionChange):
                for j, request in enumerate(workflow.version_requests or (), 1):
                    pin = request.request
                    requested = canonicalize_version(pin.version)
                    matches = [
                        label for label, version in (
                            ("old", dependency_result.old_version),
                            ("proposed", dependency_result.proposed_version),
                        )
                        if requested == canonicalize_version(version)
                    ]
                    relation = (
                        f"matches the {' and '.join(matches)} PR version"
                        if matches else "differs from the old and proposed PR versions"
                    )
                    span = request.command_location.source_span
                    facts.append(_fact(
                        f"version_request_{j}",
                        "Static pip version request",
                        f"{pin.requirement_token} ({relation}) in job {request.job_key!r}, "
                        f"static step index {request.step_source_index}, "
                        f"command bytes {span.start_byte}–{span.end_byte}. "
                        "The declaration alone leaves execution, installed state and test use unverified.",
                    ))
            for j, consumption in enumerate(workflow.consumptions, 1):
                facts.extend(
                    (
                        _fact(
                            f"command_{j}", "Consumption command", consumption.command
                        ),
                        _fact(f"job_{j}", "Static job", consumption.job_key),
                        _fact(f"state_{j}", "Consumption state", consumption.state),
                        _fact(f"reason_{j}", "Consumption reason", consumption.reason),
                        _fact(f"detail_{j}", "Consumption detail", consumption.detail),
                        _fact(
                            f"witness_{j}",
                            "Reachability witness",
                            " -> ".join(consumption.witness_path),
                        ),
                    )
                )
                # These are retained diagnostics, not an unconditional witness or
                # evidence that the encountered conditions can hold together.
                if consumption.conditional_candidate_path:
                    facts.append(
                        _fact(
                            f"conditional_path_{j}",
                            "Conditional reachability candidate (diagnostic only)",
                            " -> ".join(consumption.conditional_candidate_path),
                        )
                    )
                facts.extend(
                    _fact(
                        f"unresolved_condition_{j}_{k}",
                        "Unevaluated reachability condition",
                        condition,
                    )
                    for k, condition in enumerate(consumption.unresolved_conditions, 1)
                )
            p.assess(
                f"ci-workflow-{i}",
                f"Dependency coverage workflow {workflow.workflow_name}",
                "ci.dependency_exercise",
                workflow.state,
                workflow.detail,
                reason=workflow.reason,
                proposition="Workflow-scoped static/runtime relationships only.",
                facts=tuple(facts),
                source_ids=(workflow_ref, *run_refs),
                limitations=(
                    workflow.consumption_detail,
                    workflow.direct_exercise_detail,
                    workflow.runtime_consumption_detail,
                    workflow.runtime_direct_exercise_detail,
                    *(
                        (workflow.runtime_correlation.detail,)
                        if workflow.runtime_correlation is not None
                        and workflow.runtime_correlation.state == "correlated_with_skipped_jobs"
                        else ()
                    ),
                ),
            )
    runtime = runtime_dependency_state_result
    if runtime is None:
        p.not_evaluated("runtime", "Runtime dependency state", "ci.dependency_state")
        return
    p.assess(
        "runtime",
        "Runtime dependency state",
        "ci.dependency_state",
        runtime.evaluation_state,
        runtime.detail,
        reason=runtime.reason,
        proposition="First admitted direct-requirements/pip command-completion family only.",
        question="Is the changed requirement satisfied at an admitted command-completion boundary?"
        if not runtime.assessments
        else None,
    )
    for i, assessment in enumerate(runtime.assessments, 1):
        c = assessment.consumption
        facts = [
            _fact("workflow", "Workflow", c.workflow_path),
            _fact("revision", "Workflow revision", c.workflow_revision),
            _fact("job", "Job", c.job_key),
            _fact("step_source_index", "Static step index", c.step_source_index),
            _fact("command", "Command", c.command),
        ]
        scope_sources = ()
        if i in command_scopes:
            candidate, scope_facts, scope_sources = command_scopes[i]
            if c != candidate:
                raise ReportValidationError("CI command assessment differs from its scoped candidate.")
            facts.extend(scope_facts)
        outcome = assessment.result
        positive = isinstance(outcome, RequirementSatisfiedAtCommandCompletion)
        if positive:
            facts.extend(
                (
                    _fact(
                        "observation_boundary",
                        "Observation boundary",
                        outcome.observation_boundary,
                    ),
                    _fact(
                        "execution_state", "Execution state", outcome.execution.state
                    ),
                    _fact(
                        "execution_basis", "Execution basis", outcome.execution.basis
                    ),
                    _fact(
                        "runtime_step_number",
                        "Runtime step number",
                        outcome.execution.runtime_step_number,
                    ),
                    _fact(
                        "runtime_status",
                        "Runtime status",
                        outcome.execution.runtime_status,
                    ),
                    _fact(
                        "runtime_conclusion",
                        "Runtime conclusion",
                        outcome.execution.runtime_conclusion,
                    ),
                )
            )
        else:
            facts.append(
                _fact(
                    "blocking_dimension",
                    "Blocking semantic dimension",
                    outcome.blocking_dimension,
                )
            )
        if not positive and assessment.execution is not None:
            execution = assessment.execution
            facts.extend((
                _fact("execution_state", "Exact command execution", execution.state),
                _fact("execution_basis", "Execution basis", execution.basis),
                _fact("execution_reason", "Execution reason", execution.reason),
                _fact("runtime_step_number", "Runtime step number", execution.runtime_step_number),
            ))
        if c.command_location is not None:
            location = c.command_location
            facts.extend(
                (
                    _fact(
                        "command_source_order",
                        "Command source order",
                        location.source_order,
                    ),
                    _fact(
                        "command_start_byte",
                        "Command start byte",
                        location.source_span.start_byte,
                    ),
                    _fact(
                        "command_end_byte",
                        "Command end byte",
                        location.source_span.end_byte,
                    ),
                )
            )
        if positive:
            for name, value in (
                ("manager_environment", outcome.semantics.manager_environment),
                (
                    "installation_destination",
                    outcome.semantics.installation_destination,
                ),
                ("package_mutation_mode", outcome.semantics.package_mutation_mode),
                (
                    "direct_requirement_handling",
                    outcome.semantics.direct_requirement_handling,
                ),
            ):
                facts.extend(_project_semantic_fact(name, value))
        elif outcome.blocking_semantic_evidence is not None:
            facts.extend(
                _project_semantic_fact(
                    "blocking_evidence", outcome.blocking_semantic_evidence
                )
            )
        source = p.source(
            "workflow_source",
            method="scoped command assessment",
            identity=tuple(facts),
            locator=_repository_file_locator(
                pull_request.repository, c.workflow_revision, c.workflow_path
            ),
        )
        p.assess(
            f"runtime-command-{i}",
            "Command-completion requirement state",
            "ci.dependency_state",
            "satisfied_at_command_completion" if positive else outcome.state,
            "The proposed direct requirement is satisfied at successful command completion."
            if positive
            else outcome.detail,
            reason="command_completion_witness" if positive else outcome.reason,
            status="available" if positive else "problem",
            strength="recorded_fact" if positive else "unresolved",
            proposition="Command-completion satisfaction only; fresh installation, later use and behavior are not established.",
            facts=tuple(facts),
            source_ids=(source, *(scope_sources or run_refs)),
            limitations=outcome.limitations if positive else (),
            question="What requirement state was established at this exact command?"
            if not positive
            else None,
        )


def _instance_facts(instance: WorkflowJobInstance) -> tuple[ReportFact, ...]:
    identity = instance.identity
    return (
        _fact("job_source_index", "Job source index", identity.job_source_index),
        _fact("job_kind", "Job context", identity.kind),
        _fact("expansion_slot", "Expansion slot", identity.expansion_slot),
        *(
            _fact(f"coordinate_{i}", item.name, f"{item.literal.spelling} ({item.literal.kind})")
            for i, item in enumerate(instance.coordinates, 1)
        ),
    )


def _reported_job_facts(job: WorkflowJob) -> tuple[ReportFact, ...]:
    return (
        _fact("runtime_job_id", "Reported job ID", job.job_id),
        _fact("runtime_job_name", "Reported job name", job.name),
        _fact("runtime_status", "Reported job status", job.status),
        _fact("runtime_conclusion", "Reported job conclusion", job.conclusion),
        _fact("runtime_start_phase", "Reported start phase", job.start_phase),
    )


def _project_scoped_ci_jobs(
    p: _ReportEvidence,
    workflow_index: int,
    workflow: WorkflowDependencyCoverageResult,
    workflow_input: WorkflowDependencyCoverageInput,
    sources: tuple[str, ...],
) -> dict[WorkflowJobInstanceIdentity, tuple[ReportFact, ...]]:
    prepared = workflow_input.prepared
    if prepared is None:
        return {}

    run = workflow_input.run
    attempt = (
        _fact("run_id", "Run", run.run_id),
        _fact("run_attempt", "Attempt", run.run_attempt),
    )
    correlation = workflow.runtime_correlation
    scoped = correlation.scoped if correlation is not None else None
    matches = {job.job_instance: job for job in correlation.jobs} if correlation else {}
    unmatched = {item.instance: item for item in scoped.unmatched_instances} if scoped else {}
    dependency_facts = defaultdict(list)
    for index, item in enumerate(workflow.consumptions, 1):
        dependency_facts[item.job_instance].append(_fact(
            f"consumption_{index}", "Static dependency consumption",
            f"{item.command} | {item.state} | {item.reason}",
        ))
    for index, item in enumerate(workflow.invocations, 1):
        dependency_facts[item.job_instance].append(_fact(
            f"invocation_{index}", "Static direct exercise candidate",
            f"{item.command} | {item.state} | {item.reason}",
        ))
    for index, item in enumerate(workflow.version_requests or (), 1):
        dependency_facts[item.job_instance].append(_fact(
            f"request_{index}", "Static version request", item.request.requirement_token,
        ))
    candidate_counts = Counter(item.job_instance for item in workflow.direct_requirements_candidates)
    identity_facts = {}
    excluded_prefixes: dict[int, str] = {}

    for job in prepared.jobs:
        if job.state != "complete":
            problem = job.problem or (job.expansion.problem if job.expansion else None)
            assert problem is not None
            p.assess(
                f"ci-job-instance-{workflow_index}-{job.source_index}-source",
                f"CI job declaration {job.job_key or job.source_index}",
                "ci.workflow_runtime_correlation", "unresolved", problem.detail,
                reason=problem.reason, status="problem", strength="unresolved",
                proposition="The declared job has unresolved instance scope.",
                facts=attempt, source_ids=sources,
            )
        for instance in job.instances:
            identity = instance.identity
            scope = (*attempt, *_instance_facts(instance))
            identity_facts[identity] = scope
            match = matches.get(identity)
            problem = unmatched.get(identity)
            facts = [
                *scope,
                _fact("static_job", "Declared job", identity.job_key),
                *dependency_facts[identity],
                _fact(
                    "requirements_candidates", "Runtime requirements assessments",
                    candidate_counts[identity] or "no admitted candidate",
                ),
            ]
            if match is not None and match.association is not None:
                basis = match.association
                facts.extend((
                    *_reported_job_facts(match.runtime_job),
                    _fact("explicit_name", "Source-defined job name", basis.explicit_job_name),
                    _fact("step_witnesses", "Ordered step witnesses",
                          ", ".join(map(str, basis.witness_step_numbers)) or "none"),
                    *(
                        _fact(f"step_{step.runtime_step.number}", "Matched reported step",
                              f"{step.runtime_step.number} {step.runtime_step.name} | "
                              f"{step.runtime_step.status} | {step.runtime_step.conclusion}")
                        for step in match.steps
                    ),
                    *(
                        _fact(f"step_problem_{i}", "Unresolved step",
                              f"static step {item.source_index} | {item.reason}")
                        for i, item in enumerate(basis.step_problems, 1)
                    ),
                ))
                for source_index in basis.excluded_source_job_indices:
                    definition = prepared.definition
                    assert isinstance(definition, WorkflowDefinition)
                    origin = definition.jobs[source_index]
                    assert isinstance(origin, StepsJobDefinition) and origin.name is not None
                    if source_index not in excluded_prefixes:
                        prefix = literal_job_name_prefix(origin.name.text)
                        assert prefix is not None
                        excluded_prefixes[source_index] = prefix
                    facts.append(_fact(
                        f"excluded_name_origin_{source_index}", "Excluded source job",
                        f"{origin.key!r}, source job index {source_index}, has prefix "
                        f"{excluded_prefixes[source_index]!r} "
                        f"which conflicts with reported name {match.runtime_job.name!r}.",
                    ))
                state, reason = "associated", "source_defined_job_correspondence"
                detail = "The reported job corresponds to this declared context."
            else:
                state = "unresolved"
                reason = (
                    problem.reason if problem is not None else
                    correlation.reason if correlation is not None else
                    "runtime_job_correspondence_unavailable"
                )
                detail = "No reported job is associated with this declared context."
                if problem is not None and problem.candidate_job_ids:
                    facts.append(_fact("candidate_job_ids", "Candidate reported jobs",
                                       ", ".join(map(str, problem.candidate_job_ids))))
            p.assess(
                f"ci-job-instance-{workflow_index}-{identity.job_source_index}-{identity.expansion_slot}",
                f"CI job instance {identity.job_key}", "ci.workflow_runtime_correlation",
                state, detail, reason=reason,
                status="available" if state == "associated" else "problem",
                strength="recorded_fact" if state == "associated" else "unresolved",
                proposition="Reported job and step evidence for one declared context.",
                facts=tuple(facts), source_ids=sources,
            )
    if prepared.problem is not None:
        p.assess(
            f"ci-job-instance-{workflow_index}-workflow",
            "CI workflow job declarations", "ci.workflow_runtime_correlation",
            "unresolved", prepared.problem.detail, reason=prepared.problem.reason,
            status="problem", strength="unresolved",
            proposition="The workflow has unresolved declared job scope.",
            facts=attempt, source_ids=sources,
        )
    for item in scoped.unassigned_jobs if scoped else ():
        p.assess(
            f"ci-job-instance-{workflow_index}-reported-{item.job.job_id}",
            "Unassigned reported CI job", "ci.workflow_runtime_correlation",
            "unassigned", "This reported job has unresolved declared context.",
            reason=item.reason, status="problem", strength="unresolved",
            proposition="Reported lifecycle evidence with unresolved origin.",
            facts=(
                *attempt, *_reported_job_facts(item.job),
                *(
                    _fact(f"candidate_{i}", "Candidate declared context",
                          f"{identity.job_key!r} | source index {identity.job_source_index} | "
                          f"expansion slot {identity.expansion_slot}")
                    for i, identity in enumerate(item.candidate_instances, 1)
                ),
            ),
            source_ids=sources,
        )
    return identity_facts


def _release_advisory_facts(package: PackageReleaseResult) -> tuple[ReportFact, ...]:
    if isinstance(package, PackageReleaseProblem):
        return (_fact(
            "release_advisory_status", "Release advisories", "Exact release response unavailable or unadmitted.",
        ),)
    if not isinstance(package, PackageReleaseEvidenceWithAdvisories):
        return ()
    observation = package.advisories
    status = {
        "entries_recorded": "Entries recorded by PyPI for this release.",
        "empty_list": "PyPI returned an explicit empty list for this release.",
        "field_missing": "PyPI did not include the advisory field in this response.",
        "malformed": "Advisory field was not admitted because its contents were malformed.",
        "conflicting_ids": "Advisory field was not admitted because an ID had conflicting withdrawal states.",
        "over_limit": "Advisory field exceeded the entry limit and was not admitted.",
    }[observation.state]
    return (
        _fact("release_advisory_status", "Release advisories", status),
        *(
            fact
            for index, entry in enumerate(observation.entries, 1)
            for fact in (
                _fact(f"release_advisory_entry_{index}_id", "PyPI advisory ID", entry.advisory_id),
                _fact(f"release_advisory_entry_{index}_state", "PyPI advisory state", entry.state),
            )
        ),
    )


def _project_packages(p: _ReportProjection) -> None:
    for key, topic, package, observations in (
        ("package", "Package evidence", p.result.package_result, p.result.proposed_file_python),
        ("old-package", "Old package artifact evidence", p.result.old_package_result, p.result.old_file_python),
    ):
        if package is None:
            p.not_evaluated(key, topic, "pypi.release")
            continue
        available = isinstance(package, PackageReleaseEvidence)
        facts = (
            _fact("requested_package", "Requested package", package.requested_package),
            _fact("requested_version", "Requested version", package.requested_version),
        )
        if available:
            facts += (
                _fact(
                    "published_package",
                    "Published package"
                    if key == "package"
                    else "Old published package",
                    f"{package.published_name}=={package.published_version}",
                ),
                _fact(
                    "distribution_count",
                    "Distribution files"
                    if key == "package"
                    else "Old distribution files",
                    package.distribution_file_count,
                ),
            )
        advisory_facts = _release_advisory_facts(package)
        constraints = {(row.filename, row.sha256): row.requires_python for row in observations or ()}
        limitation = "Selected metadata retained as identity facts; raw provider JSON is not retained."
        if advisory_facts:
            limitation += " PyPI release advisory metadata alone leaves target exposure and mitigation unverified."
        source = p.source(
            "package_metadata",
            locator=package.source_url,
            method="exact package-release metadata acquisition",
            identity=facts
            + (
                tuple(
                    fact
                    for i, f in enumerate(package.distribution_files, 1)
                    for fact in (
                        _fact(f"file_{i}_filename", "Distribution file", f.filename),
                        _fact(f"file_{i}_type", "Distribution type", f.package_type),
                        _fact(f"file_{i}_sha256", "Distribution SHA-256", f.sha256),
                        _fact(f"file_{i}_url", "Distribution URL", f.url),
                        *(
                            (_fact(f"file_{i}_requires_python", "File Requires-Python",
                                   constraints[f.filename, f.sha256]),)
                            if (f.filename, f.sha256) in constraints else ()
                        ),
                    )
                )
                if available
                else ()
            ) + advisory_facts,
            retrieved_at=package.retrieved_at.isoformat() if available else None,
            limitation=limitation,
        )
        p.assess(
            key,
            topic,
            "pypi.release",
            "available" if available else package.state,
            "Exact published package metadata is available."
            if available
            else package.detail,
            status="available" if available else "problem",
            strength="recorded_fact" if available else "unresolved",
            proposition="Published release metadata and files, not observed target installation.",
            facts=facts,
            source_ids=(source,),
            question="What exact published release evidence is available?"
            if not available
            else None,
        )


def _project_upstream(p: _ReportProjection) -> None:
    result = p.result
    repository = result.upstream_repository_result
    if repository is None:
        p.not_evaluated(
            "upstream-repository", "Upstream repository", "upstream.repository"
        )
    elif isinstance(repository, UpstreamRepositoryEvidence):
        provenance_refs = []
        for evidence in repository.provenance:
            facts = (
                _fact("package", "Package", evidence.package),
                _fact("version", "Version", evidence.version),
                _fact("filename", "Distribution file", evidence.filename),
                _fact("sha256", "Distribution SHA-256", evidence.sha256),
                _fact("api_version", "Provenance API version", evidence.api_version),
                _fact(
                    "attestation_count", "Attestation count", evidence.attestation_count
                ),
            )
            facts += tuple(
                fact
                for i, publisher in enumerate(evidence.publishers, 1)
                for fact in (
                    _fact(f"publisher_{i}_kind", "Publisher kind", publisher.kind),
                    _fact(
                        f"publisher_{i}_repository",
                        "Publisher repository",
                        publisher.repository,
                    ),
                    _fact(
                        f"publisher_{i}_workflow",
                        "Publisher workflow",
                        publisher.workflow,
                    ),
                )
            )
            provenance_refs.append(
                p.source(
                    "publisher_provenance",
                    locator=evidence.source_url,
                    retrieved_at=evidence.retrieved_at.isoformat(),
                    method="PyPI file publisher provenance acquisition",
                    identity=facts,
                    limitation="Selected publisher/file identity facts retained; full attestation input is not retained.",
                )
            )
        p.assess(
            "upstream-repository",
            "Upstream repository",
            "upstream.repository",
            "available",
            "Upstream repository identity was resolved from package provenance.",
            proposition="Resolved upstream source identity, not semantic correctness.",
            source_ids=tuple(provenance_refs),
            facts=(
                _fact(
                    "repository", "Upstream repository identity", repository.repository
                ),
                _fact(
                    "unavailable_files",
                    "Provenance unavailable files",
                    ", ".join(repository.provenance_unavailable_files) or "none",
                ),
            ),
        )
    else:
        p.assess(
            "upstream-repository",
            "Upstream repository",
            "upstream.repository",
            repository.state,
            repository.detail,
            status="problem",
            strength="unresolved",
            proposition="Repository identity remains unresolved.",
            question="Which upstream repository has applicable authority?",
        )
    # Preserve branch-stopping problems even when no interval/claim was produced. These
    # typed intermediate states explain why later authority could not be evaluated.
    for key, topic, owner, value in (
        (
            "release-index",
            "Package release index",
            "pypi.release",
            result.release_index_result,
        ),
        (
            "crossed-release",
            "Crossed release selection",
            "upstream.interval_evidence",
            result.crossed_release_result,
        ),
        ("tag", "Proposed-version tag", "github.tag", result.tag_commit_result),
        (
            "changelog-path",
            "Changelog discovery",
            "github.changelog",
            result.changelog_path_result,
        ),
        (
            "tagged-changelog",
            "Tagged changelog composition",
            "upstream.interval_evidence",
            result.tagged_changelog_result,
        ),
    ):
        # Successful intermediate records are represented by the authoritative interval;
        # typed problems carry state/detail and must remain independently inspectable.
        if isinstance(
            value,
            (
                PackageReleaseIndexProblem,
                CrossedReleaseIndexSelectionProblem,
                GitHubTagCommitProblem,
                ChangelogPathDiscoveryProblem,
                UpstreamAuthoritySourceProblem,
            ),
        ):
            p.assess(
                key,
                topic,
                owner,
                value.state,
                value.detail,
                status="problem",
                strength="unresolved",
                proposition="Recorded upstream acquisition/composition problem.",
                question=f"What establishes {topic.lower()}?",
            )

    problems = [
        a
        for a in p.assessments
        if a.status == "problem"
        and a.assessment_id
        in {
            "package",
            "upstream-repository",
            "release-index",
            "crossed-release",
            "tag",
            "changelog-path",
            "tagged-changelog",
        }
    ]
    prerequisite_detail = (
        (
            "Recorded upstream prerequisites are unavailable: "
            + "; ".join(f"{a.topic}: {a.state}: {a.detail}" for a in problems)
        )
        if problems
        else "This branch has no evaluated result in the recorded investigation."
    )
    prerequisite_refs = tuple(ref for a in problems for ref in a.source_ids)
    interval = result.upstream_interval_result
    authority_refs = []
    if isinstance(
        result.tagged_changelog_result, TaggedChangelogEvidence
    ) and not isinstance(interval, AuthoritativeUpstreamIntervalEvidence):
        source = result.tagged_changelog_result
        authority_refs.append(
            p.source(
                "tagged_changelog",
                method="exact proposed-tag text acquisition",
                locator=_repository_file_locator(
                    source.repository, source.resolved_commit_sha, source.path
                ),
                identity=(
                    _fact("repository", "Repository", source.repository),
                    _fact("revision", "Revision", source.resolved_commit_sha),
                    _fact("path", "Path", source.path),
                ),
                content=source.content,
                limitation="Retained exact source text; interval authority was not established.",
            )
        )
    if isinstance(interval, AuthoritativeUpstreamIntervalEvidence):
        if interval.tagged_changelog is not None:
            source = interval.tagged_changelog
            authority_refs.append(
                p.source(
                    "tagged_changelog",
                    method="exact tagged changelog authority",
                    locator=_repository_file_locator(
                        source.repository, source.resolved_commit_sha, source.path
                    ),
                    identity=(
                        _fact("repository", "Repository", source.repository),
                        _fact("revision", "Revision", source.resolved_commit_sha),
                        _fact("path", "Path", source.path),
                    ),
                    content=source.content,
                    limitation="Complete already-retained changelog text; no acquisition time was retained.",
                )
            )
        for source in interval.release_bodies:
            release = source.release
            authority_refs.append(
                p.source(
                    "github_release_body",
                    method="exact release authority",
                    locator=release.release_url,
                    content=release.body,
                    retrieved_at=release.retrieved_at.isoformat(),
                    identity=(
                        _fact("version", "Release version", source.release_version),
                        _fact("repository", "Repository", release.repository),
                        _fact("tag_ref", "Tag ref", release.tag_ref),
                        _fact("tag_object_sha", "Tag object", release.tag_object_sha),
                    ),
                    limitation="Retained release-body text when present; not a complete provider response.",
                )
            )
        for metadata in interval.package_metadata:
            authority_refs.append(
                p.source(
                    "package_metadata",
                    method="package metadata corroboration record",
                    locator=metadata.source_url,
                    retrieved_at=metadata.retrieved_at.isoformat(),
                    identity=(
                        _fact("package", "Package", metadata.package),
                        _fact("version", "Release version", metadata.release_version),
                        _fact(
                            "requires_python",
                            "Requires Python",
                            metadata.requires_python,
                        ),
                    ),
                    limitation="Selected metadata retained; metadata does not replace authoritative release text.",
                )
            )
        p.assess(
            "upstream-interval",
            "Upstream interval authority",
            "upstream.interval",
            "available",
            "An authoritative source covers the selected dependency release interval.",
            proposition="Source authority for the evaluated interval, not corroboration of model interpretation.",
            facts=(
                _fact(
                    "authority_basis",
                    "Upstream interval authority basis",
                    interval.authority_basis,
                ),
                _fact(
                    "crossed_versions",
                    "Crossed releases",
                    ", ".join(interval.crossed_releases.ordered_versions)
                    if interval.crossed_releases
                    else "not established",
                ),
            ),
            source_ids=tuple(authority_refs),
        )
    elif interval is None:
        p.not_evaluated(
            "upstream-interval",
            "Upstream interval authority",
            "upstream.interval",
            "not established",
            detail=prerequisite_detail,
            source_ids=prerequisite_refs,
        )
    else:
        p.assess(
            "upstream-interval",
            "Upstream interval authority",
            "upstream.interval",
            interval.state,
            interval.detail,
            status="problem",
            strength="unresolved",
            proposition="Interval authority remains unresolved.",
            source_ids=tuple(authority_refs),
            question="Which authoritative source covers this release interval?",
        )
    claim = result.upstream_support_drop_result
    if isinstance(claim, GroundedPythonSupportDropClaim):
        quotes = []
        refs = list(authority_refs)
        for i, evidence in enumerate(claim.source_evidence, 1):
            source = evidence.source
            if isinstance(source, TaggedChangelogEvidence):
                locator = _repository_file_locator(
                    source.repository, source.resolved_commit_sha, source.path
                )
            else:
                locator = source.release.release_url
            refs.append(
                p.source(
                    "grounded_quote",
                    locator=locator,
                    method="exact source-quote offset grounding",
                    content=evidence.source_quote,
                    identity=(
                        _fact("offset_unit", "Quote offset unit", "unicode_codepoints"),
                        _fact("quote_start", "Quote start", evidence.quote_start),
                        _fact("quote_end", "Quote end", evidence.quote_end),
                        _fact("source_kind", "Source kind", evidence.source_kind),
                        _fact(
                            "introduced_in_version",
                            "Introduced in release",
                            evidence.introduced_in_version,
                        ),
                    ),
                    limitation="Exact excerpt with source offsets; omitted context is not represented by this excerpt.",
                )
            )
            quotes.append(_fact(f"quote_{i}", "Grounded quote", evidence.source_quote))
        p.assess(
            "support-drop",
            "Upstream support-drop result",
            "upstream.claim",
            "grounded",
            "A proposed Python support-drop interpretation was grounded to exact authoritative source text.",
            strength="grounded_interpretation",
            proposition="Grounding establishes source correspondence, not independent semantic corroboration.",
            facts=(
                _fact("python_line", "Dropped Python line", claim.python_line),
                _fact(
                    "introduced_in_version",
                    "Introduced in upstream release",
                    claim.introduced_in_version,
                ),
                *quotes,
            ),
            source_ids=tuple(refs),
        )
    elif claim is None:
        prerequisite = next(
            a for a in p.assessments if a.assessment_id == "upstream-interval"
        )
        p.not_evaluated(
            "support-drop",
            "Upstream support-drop result",
            "upstream.claim",
            detail=prerequisite.detail,
            source_ids=prerequisite.source_ids,
        )
    else:
        p.assess(
            "support-drop",
            "Upstream support-drop result",
            "upstream.claim",
            claim.state,
            claim.detail,
            status="problem",
            strength="unresolved",
            proposition="Only the bounded Python-support-drop candidate horizon was evaluated; no global absence of impact follows.",
            source_ids=tuple(authority_refs),
            question="What Python-support-drop interpretation can be established in the evaluated interval?",
        )


def _project_artifact(p: _ReportProjection) -> None:
    result = p.result
    candidate = result.artifact_serviceability_candidate_result
    if candidate is None:
        compared = isinstance(
            result.package_result, PackageReleaseEvidence
        ) and isinstance(result.old_package_result, PackageReleaseEvidence)
        if compared:
            p.assess(
                "artifact-candidate",
                "Artifact serviceability candidate",
                "impact.artifact_serviceability",
                "not observed",
                "Exact old/proposed release comparison completed without a bounded published-wheel capability loss.",
                proposition="No candidate within the evaluated published-wheel capability horizon; source builds and all other impacts remain unproven.",
            )
        else:
            p.not_evaluated(
                "artifact-candidate",
                "Artifact serviceability candidate",
                "impact.artifact_serviceability",
            )
    elif isinstance(candidate, ArtifactServiceabilityEvidenceProblem):
        p.assess(
            "artifact-candidate",
            "Artifact serviceability candidate",
            "impact.artifact_serviceability",
            "evidence problem",
            candidate.detail,
            status="problem",
            strength="unresolved",
            proposition="Comparison failed; no absence-of-candidate conclusion follows.",
            facts=(
                _fact("problem_state", "Artifact candidate problem", candidate.state),
                _fact(
                    "release", "Artifact candidate release", candidate.release_version
                ),
                _fact("filename", "Artifact candidate file", candidate.filename),
            ),
            question="Can the published artifact capabilities be compared?",
        )
    else:
        assert isinstance(candidate, ArtifactServiceabilityImpactCandidate)
        capabilities = p.source(
            "artifact_capabilities",
            method="exact old/proposed published wheel capability comparison",
            identity=(
                _fact(
                    "old_version",
                    "Old version",
                    candidate.old_release.published_version,
                ),
                _fact(
                    "proposed_version",
                    "Proposed version",
                    candidate.proposed_release.published_version,
                ),
            )
            + tuple(
                _fact(f"removed_tag_{i}", "Removed wheel tag", str(tag))
                for i, tag in enumerate(
                    sorted(candidate.removed_wheel_tags, key=str), 1
                )
            )
            + tuple(
                _fact(f"added_tag_{i}", "Added wheel tag", str(tag))
                for i, tag in enumerate(sorted(candidate.added_wheel_tags, key=str), 1)
            ),
            limitation="Selected capability facts retained; target installation and source-build results are not established.",
        )
        p.assess(
            "artifact-candidate",
            "Artifact serviceability candidate",
            "impact.artifact_serviceability",
            "established",
            "Published wheel-tag capabilities were removed across the exact release transition.",
            strength="candidate",
            proposition="Published artifact capability change, not target installation failure.",
            facts=(
                _fact(
                    "removed_count",
                    "Removed published wheel-tag capabilities",
                    len(candidate.removed_wheel_tags),
                ),
                _fact(
                    "added_count",
                    "Added published wheel-tag capabilities",
                    len(candidate.added_wheel_tags),
                ),
                _fact(
                    "source_distribution",
                    "Proposed source distribution",
                    "available"
                    if candidate.proposed_source_distribution_available
                    else "unavailable",
                ),
            ),
            source_ids=(
                capabilities,
                *tuple(s.source_id for s in p.sources if s.kind == "package_metadata"),
            ),
        )
    if result.target_artifact_environment_results:
        p.assess(
            "artifact-environments",
            "Target artifact environments",
            "target.artifact_environment",
            str(len(result.target_artifact_environment_results)),
            "Scoped target environment associations are retained.",
            proposition="Association count does not establish exact wheel compatibility.",
        )
    if not result.target_artifact_environment_results:
        # An empty association result cannot mean the candidate branch was skipped.
        candidate_established = isinstance(
            candidate, ArtifactServiceabilityImpactCandidate
        )
        p.not_evaluated(
            "artifact-environments",
            "Target artifact environments",
            "target.artifact_environment",
            "not established" if candidate_established else "not activated",
            detail=(
                "An artifact capability-change candidate was established, but the "
                "investigation retains no supported target environment associations. "
                "Applicability to the target remains unresolved."
                if candidate_established
                else "This branch has no evaluated result in the recorded investigation."
            ),
        )
    for i, association in enumerate(result.target_artifact_environment_results, 1):
        target = association.target_environment
        available = isinstance(target, TargetArtifactEnvironmentEvidence)
        facts = (
            _fact(
                "dependency_source",
                f"Target artifact environment {i} source",
                association.dependency_source.source_path,
            ),
            _fact(
                "workflow", "Workflow", f"{target.workflow_path} @ {target.revision}"
            ),
            _fact("job", "Job", target.job),
        )
        if available:
            facts += (
                _fact(
                    "runner",
                    "Runner",
                    target.runner.value if target.runner else "unresolved",
                ),
                _fact(
                    "python",
                    "Python",
                    target.python_version.value
                    if target.python_version
                    else "unresolved",
                ),
                _fact(
                    "installation_declaration",
                    "Dependency installation declaration",
                    target.dependency_installation_declaration,
                ),
                _fact(
                    "wheel_compatibility",
                    "Exact wheel compatibility",
                    target.exact_wheel_compatibility_state,
                ),
            )
        if association.python_compatibility is not None and available and target.python_version:
            facts += (_fact("python_declaration_location", "Python declaration location",
                            target.python_version.source),)
        source = p.source(
            "workflow_source",
            method="static target environment interpretation",
            identity=facts,
            locator=_repository_file_locator(
                target.repository or result.pull_request.repository,
                target.revision,
                target.workflow_path,
            ),
        )
        p.assess(
            f"artifact-environment-{i}",
            f"Target artifact environment {i}",
            "target.artifact_environment",
            "available" if available else target.state,
            "Scoped static target environment evidence is available."
            if available
            else target.detail,
            status="available" if available else "problem",
            strength="recorded_fact" if available else "unresolved",
            proposition="Static target environment declaration, not observed installation or source-build success.",
            facts=facts,
            source_ids=(source,),
            limitations=target.limitations if available else (),
            question="Which exact target environment is applicable?"
            if not available
            else None,
        )
        if association.python_compatibility is not None:
            _project_artifact_python_compatibility(
                p, i, association.python_compatibility, facts, source,
            )
    impact = result.artifact_serviceability_impact_result
    if impact is None:
        p.not_evaluated(
            "artifact-impact",
            "Artifact applicability",
            "impact.artifact_serviceability",
        )
        return
    target = impact.target_evidence
    if isinstance(target, TargetWheelCompatibilityEvidence):
        facts = (
            _fact(
                "target_compatibility", "Exact target wheel compatibility", "available"
            ),
            _fact(
                "target_source",
                "Exact target wheel compatibility source",
                target.source,
            ),
            _fact(
                "supported_tags",
                "Supported target wheel-tag capabilities",
                len(target.supported_tags),
            ),
        )
    elif target is not None:
        facts = (
            _fact(
                "target_compatibility", "Exact target wheel compatibility", target.state
            ),
            _fact(
                "target_source",
                "Exact target wheel compatibility source",
                target.source,
            ),
            _fact(
                "target_detail",
                "Exact target wheel compatibility detail",
                target.detail,
            ),
        )
    else:
        facts = (
            _fact(
                "target_compatibility",
                "Exact target wheel compatibility",
                "not established",
            ),
        )
    p.assess(
        "artifact-impact",
        "Artifact applicability",
        "impact.artifact_serviceability",
        impact.applicability.state,
        impact.applicability.detail,
        proposition="Technical applicability only, not maintainer-action authority or installation outcome.",
        facts=facts,
        question="Is this artifact capability loss applicable to the exact target?"
        if impact.applicability.state in {"unresolved", "conflicted"}
        else None,
    )
    if (
        isinstance(candidate, ArtifactServiceabilityImpactCandidate)
        and candidate.proposed_source_distribution_available
    ):
        environments = result.target_artifact_environment_results
        has_declared_exclusion = any(
            item.python_compatibility is not None and item.python_compatibility.proposed.state == "excludes"
            for item in environments
        )
        p.unknowns.append(
            ReportUnknown(
                "artifact-impact",
                "Could the proposed source distribution build in an environment that meets its Python requirements?"
                if has_declared_exclusion
                else "Does building the proposed source distribution succeed in the target environment?",
                "A published source distribution is available, and a build in another environment was not observed."
                if has_declared_exclusion
                else "A published source distribution is available, but a target source-build outcome was not observed.",
                p.assessments[-1].source_ids,
                "Target installation success or failure through source fallback is not established.",
            )
        )


def _project_artifact_python_compatibility(
    p: _ReportProjection, index: int, comparison: DeclaredPythonReleaseCompatibility,
    environment_facts: tuple[ReportFact, ...], workflow_source: str,
) -> None:
    dependency = p.result.dependency_result
    assert isinstance(dependency, DependencyVersionChange)
    line = comparison.python_line
    proposed = f"{dependency.package} {dependency.proposed_version}"
    old = f"{dependency.package} {dependency.old_version}"
    if comparison.proposed.state == "excludes":
        source_count = comparison.proposed.source_distribution_count
        source_note = ""
        if source_count == 1:
            source_note = ", including the source distribution,"
        elif source_count:
            source_note = f", including all {source_count} source distributions,"
        if comparison.proposed.file_count == 1:
            file_scope = f"The sole published file for {proposed}{source_note} excludes"
        else:
            file_scope = f"All {comparison.proposed.file_count} published files for {proposed}{source_note} exclude"
        detail = f"{file_scope} stable Python {line} under the published Requires-Python metadata."
        if comparison.state == "new_exclusion":
            detail += f" At least one published file for {old} admits a stable version on that line."
        elif comparison.state == "both_excluded":
            detail += f" All published files for {old} also exclude that line."
        else:
            detail += f" Whether this exclusion is new remains unresolved for {old}."
    elif comparison.proposed.state == "overlaps":
        detail = f"At least one published file for {proposed} admits a stable version on Python {line}."
    else:
        detail = f"The published file evidence does not resolve Python {line} exclusion for {proposed}."

    facts = tuple(fact for fact in environment_facts if fact.name in {
        "workflow", "job", "dependency_source", "python_declaration_location",
    })
    facts += (_fact("python", "Declared Python line", line),)
    for role, version, result in (
        ("Old", dependency.old_version, comparison.old),
        ("Proposed", dependency.proposed_version, comparison.proposed),
    ):
        key = role.lower()
        facts += (
            _fact(f"{key}_version", f"{role} release", version),
            _fact(f"{key}_result", f"{role} Python line result", result.state),
            _fact(f"{key}_file_count", f"{role} published files", result.file_count),
            _fact(f"{key}_overlap_count", f"{role} files admitting a stable version", result.overlapping_files),
            _fact(f"{key}_excluded_count", f"{role} files excluding the line", result.excluding_files),
            _fact(f"{key}_unresolved_count", f"{role} unresolved files", result.unresolved_files),
        )
    for role, result in (("old", comparison.old), ("proposed", comparison.proposed)):
        # Bind each family to its own independently recorded exact release.
        package = next(a for a in p.assessments if a.assessment_id == (
            "old-package" if role == "old" else "package"
        ))
        metadata = tuple(s.source_id for s in p.sources
                         if s.kind == "package_metadata" and s.source_id in package.source_ids)
        facts += (_fact(f"{role}_family_source", f"{role.title()} family metadata source",
                        metadata[0] if len(metadata) == 1 else None),)
        for family in ("bdist_wheel", "sdist"):
            label = f"{role.title()} {'wheel' if family == 'bdist_wheel' else 'source distribution'}"
            key = f"{role}_{family}"
            result_family = next((f for f in result.families or () if f.family == family), None)
            if result_family is None:
                facts += (_fact(f"{key}_summary", label + " Python line", "unresolved; exact family inventory not established"),)
                continue
            facts += (_fact(
                f"{key}_summary", label + " Python line",
                f"{result_family.state}; {result_family.file_count} files "
                f"({result_family.overlapping_files} overlap, {result_family.excluding_files} exclude, "
                f"{result_family.unresolved_files} unresolved)",
            ),)
            for n, group in enumerate(result_family.groups, 1):
                constraint = repr(group.constraint) if group.constraint is not None else "missing or unadmitted"
                group_detail = f"{constraint}: {group.file_count} file(s), {group.state}"
                if group.limitation:
                    group_detail += f" ({group.limitation})"
                facts += (_fact(f"{key}_constraint_{n}", label + " Requires-Python group", group_detail),)
    p.assess(
        f"artifact-python-compatibility-{index}",
        "Declared Python release compatibility", "impact.artifact_python_compatibility",
        comparison.state, detail,
        status="problem" if comparison.state == "unresolved" else "available",
        strength="unresolved" if comparison.state == "unresolved" else "recorded_fact",
        proposition=(
            "Published file constraints apply if installation runs under the declared Python line. "
            "Installation and runtime outcomes require separate evidence."
        ),
        facts=facts,
        source_ids=(workflow_source, *(s.source_id for s in p.sources if s.kind == "package_metadata")),
        limitations=tuple(
            f"{role} release: {item}"
            for role, result in (("Old", comparison.old), ("Proposed", comparison.proposed))
            for item in result.limitations
        ),
        question="Does the proposed release exclude the declared Python line?"
        if comparison.state == "unresolved" else None,
    )


def _project_python_target(p: _ReportProjection) -> None:
    result = p.result
    target = result.target_python_result
    if target is None:
        p.not_evaluated(
            "target-python",
            "Target Python declaration",
            "target.python",
            "not activated",
        )
    else:
        available = isinstance(target, TargetPythonDeclaration)
        facts = (
            _fact(
                "source", "Target Python source", f"{target.path} @ {target.revision}"
            ),
        )
        if available:
            facts += (
                _fact(
                    "requires_python", "Target requires-python", target.requires_python
                ),
            )
        source = p.source(
            "target_source",
            method="target Python declaration interpretation",
            identity=facts,
            locator=_repository_file_locator(
                result.pull_request.repository, target.revision, target.path
            ),
        )
        p.assess(
            "target-python",
            "Target Python declaration",
            "target.python",
            "available" if available else target.state,
            "A static target Python declaration is available."
            if available
            else target.detail,
            status="available" if available else "problem",
            strength="recorded_fact" if available else "unresolved",
            proposition="Declared Python support, not execution or installation.",
            facts=facts,
            source_ids=(source,),
            question="Which Python versions does the exact target declare?"
            if not available
            else None,
        )
    relevance = result.target_python_relevance_result
    if relevance is None:
        p.not_evaluated(
            "python-relevance", "Target Python relevance", "target.relevance"
        )
    else:
        p.assess(
            "python-relevance",
            "Target Python relevance",
            "target.relevance",
            relevance.state,
            relevance.detail,
            strength="grounded_interpretation"
            if isinstance(
                result.upstream_support_drop_result, GroundedPythonSupportDropClaim
            )
            else "recorded_fact",
            source_ids=tuple(
                ref
                for a in p.assessments
                if a.assessment_id in {"support-drop", "target-python"}
                for ref in a.source_ids
            ),
            proposition="Target declaration overlap with the recorded support-drop interpretation.",
            question="Is the dropped Python line relevant to this target?"
            if relevance.state
            not in {"declared_python_overlap", "outside_declared_python_range"}
            else None,
        )
    impact = result.python_support_drop_impact_result
    if impact is not None:
        p.assess(
            "python-impact",
            "Python support-drop applicability",
            "impact.python_support",
            impact.applicability.state,
            impact.applicability.detail,
            strength="grounded_interpretation",
            source_ids=tuple(
                ref
                for a in p.assessments
                if a.assessment_id
                in {"support-drop", "target-python", "python-relevance"}
                for ref in a.source_ids
            ),
            proposition="Applicability of a grounded interpretation, not independent corroboration or permission to block or merge.",
            question="Is the support-drop interpretation applicable to this target?"
            if impact.applicability.state in {"unresolved", "conflicted"}
            else None,
        )


def _project_semantic_fact(name: str, value: object) -> tuple[ReportFact, ...]:
    """Preserve the selected semantic state at the command scope; do not resolve it again."""
    if isinstance(value, ManagerEnvironmentSelectionFact):
        detail = f"{value.environment.kind}: {value.environment.value}"
    elif isinstance(value, InstallationDestinationFact):
        detail = f"{value.destination.kind}: {value.destination.value}"
    elif isinstance(value, PackageMutationModeFact):
        detail = value.mode
    elif isinstance(value, DirectRequirementHandlingFact):
        detail = value.handling
    else:
        from .dependency.package_manager_semantics import PackageManagerSemanticProblem

        assert isinstance(value, PackageManagerSemanticProblem)
        return (
            _fact(name + "_state", name + " state", value.state),
            _fact(name + "_reason", name + " reason", value.reason),
            _fact(name + "_detail", name + " detail", value.detail),
        )
    return (
        _fact(name, name.replace("_", " ").capitalize(), detail),
        _fact(
            name + "_source", name + " winning source", value.provenance.winning_source
        ),
    )


def _repository_file_locator(repository: str, revision: str, path: str) -> str:
    """Preserve exact file identity when GitHub paths contain URL-significant characters."""
    return f"https://github.com/{repository}/blob/{revision}/{quote(path, safe='/')}"


def project_caller_signature_report(
    boundary: CapturedNativeBoundary, *, auth_mode: str = "anonymous",
    now: datetime | None = None,
) -> InvestigationReport:
    """Deliver recorded source comparisons with their exact text and unresolved premises.

    Native reconstruction owns source/result integrity. This mapping groups witnesses
    by their recorded root identities without discovering new paths or comparing
    arguments. Newly generated action remains owned by the abstention-only synthesis.
    Recovery decodes the retained report instead of calling this function.
    """
    if auth_mode not in {"anonymous", "token-env"}:
        raise ValueError("unsupported declared authentication mode")
    produced = now or datetime.now(UTC)
    if produced.tzinfo is None or produced.utcoffset() is None:
        raise ValueError("report generation time must be timezone-aware")
    native = reconstruct_caller_signature_projection(boundary, expected_target=boundary.target)
    ci_log = reconstruct_ci_job_log_diagnostic(
        boundary, expected_target=boundary.target
    )
    p = _ReportEvidence()
    inputs = native.inputs
    description = reconstruct_pull_request_description(boundary, expected_target=boundary.target)
    pr_source = p.source(
        "pull_request", locator=f"https://github.com/{inputs.pull_request.repository}/pull/{inputs.pull_request.number}",
        identity=(
            _fact("description_state", "Description observation state", description.state),
            _fact("description_sha256", "Description SHA-256", description.content_sha256),
            _fact("description_bytes", "Description UTF-8 bytes", description.utf8_bytes),
        ) if description else (),
        method="initial exact PR observation",
        content=description.text if description else None,
        retrieved_at=description.observed_at.isoformat() if description else None,
        limitation="PR-authored context is unverified and later edits are not refreshed.",
    )
    dependency = inputs.dependency_result
    supported = isinstance(dependency, DependencyVersionChange)
    p.assess(
        "dependency", "Dependency change", "dependency.change",
        "supported" if supported else "unsupported",
        "One exact dependency transition was recorded." if supported else dependency.detail,
        status="available" if supported else "problem",
        reason="recorded_owner_result" if supported else dependency.reason,
        strength="recorded_fact" if supported else "unresolved",
        proposition="The dependency change describes source declarations, not installed state.",
        source_ids=(pr_source,),
        facts=tuple(_fact(name, name.replace("_", " ").capitalize(), getattr(dependency, name))
                    for name in ("package", "normalized_package", "old_version", "proposed_version")) if supported else (),
    )
    for identity, topic in (
        ("ci", "CI dependency coverage"), ("runtime", "Runtime dependency state"),
        ("package", "Package evidence"), ("old-package", "Old package artifact evidence"),
        ("upstream-repository", "Upstream repository"), ("upstream-interval", "Upstream interval"),
        ("support-drop", "Python support drop"), ("artifact-candidate", "Artifact serviceability candidate"),
        ("artifact-impact", "Artifact applicability"), ("target-python", "Target Python declaration"),
        ("python-relevance", "Python relevance"),
    ):
        p.not_evaluated(identity, topic, "caller-signature profile",
                        detail=f"The full {topic.lower()} branch was not evaluated by this source-only profile. "
                        "Source association receipts may retain separate package/repository premises.")

    file_sources, producer_sources = _project_caller_signature_text(p, boundary, native)
    refs = producer_sources or (pr_source,)
    _project_caller_signature_coverage(p, native.sources, refs, file_sources)
    if native.sources is not None and native.sources.adapter_calls is not None:
        _project_adapter_call_acquisition(p, native.sources, native.comparison, refs, file_sources)
    _project_caller_signature_analysis(p, native.comparison, refs, file_sources)
    if native.sources is not None and native.sources.sample_python is not None:
        _project_caller_signature_sample_python(p, native.sources, refs, file_sources)
    if ci_log is not None:
        _project_selected_ci_log(p, ci_log)
    synthesis = synthesize_maintainer_action(native)
    try:
        product_version = version("upgradepilot")
    except PackageNotFoundError:
        product_version = None
    return InvestigationReport(
        str(uuid4()), produced.astimezone(UTC).isoformat(), "3", product_version, auth_mode,
        (("Explicit caller-signature source evidence and one selected CI log were recorded."
          if ci_log is not None else
          "Explicit caller-signature profile uses bounded static source evidence."),
         "Full CI dependency coverage/runtime-state, loaded-module identity and "
         "upgrade-counterfactual causality were not evaluated by this invocation."
         if ci_log is not None else
         "CI/runtime-state, semantic interpretation and runtime applicability were not evaluated by this invocation."
         if native.sources is not None and native.sources.sample_python is not None else
         "CI/runtime-state, semantic interpretation and applicability were not evaluated by this invocation."),
        _pull_request_identity(inputs.pull_request), tuple(p.assessments), tuple(p.findings), tuple(p.unknowns),
        ReportAction(synthesis.action, synthesis.decisive_reasons, synthesis.residual_uncertainty,
                     synthesis.limitations, synthesis.claim_limits), tuple(p.sources),
        ("Only admitted original source text is retained. Omitted or unavailable files cannot be opened.",
         "The native producer sources preserve full receipts, costs, paths, traces, gaps and admission limits.",
         "Report delivery and original source text do not establish installed behavior or authorize a maintainer action."),
    )


def _project_adapter_call_acquisition(p, sources, run, refs, file_sources):
    observed = sources.adapter_calls
    locations = tuple(dict.fromkeys(
        file_sources[file_id] for path in observed.paths for file_id in (path.target_file, path.adapter_file)
    ))
    facts = [_fact("call_paths", "Conditional call paths considered", len(observed.paths))]
    if observed.preliminary_input_sha256 is not None:
        facts.extend((
            _fact("preliminary_input_sha256", "Preliminary analysis input", observed.preliminary_input_sha256),
            _fact("preliminary_seconds", "Preliminary analysis seconds (exact float)", observed.preliminary_elapsed.seconds_hex),
        ))
    if observed.module is not None:
        facts.append(_fact("selected_module", "Selected changed module", observed.module))
        target = sources.catalog.target
        for row in sources.acquisition.module_requests:
            question = row.request
            if (question.package, question.module) != (target.normalized_package, observed.module):
                continue
            status = row.problem.reason if row.problem else row.state
            facts.append(_fact(question.version_basis, question.version_basis.replace("_", " ").capitalize(),
                               f"{question.version}: {status}"))

    details = {
        "source_preparation_pending": "Source preparation is pending.",
        "source_context_unavailable": "Exact target source context is unavailable.",
        "adapter_source_unavailable": "No adapter source sample was available for preliminary analysis.",
        "insufficient_pair_reserve": "The shared acquisition allowance has fewer than two remaining reads.",
        "insufficient_analysis_file_capacity": "The remaining source work could exceed the retained analysis file limit.",
        "preliminary_analysis_unavailable": "The preliminary analysis did not complete.",
        "analysis_time_exhausted": "Preliminary analysis used the available analysis time.",
        "call_path_limit": "The preliminary call-path evidence reached its retention limit.",
        "multiple_changed_modules": "The retained paths suggest more than one changed module.",
        "no_reached_changed_call": "No examined adapter body justified a new changed-module question.",
        "paired_acquisition_pending": f"Examining both exact versions of {observed.module}.",
        "incomplete_exact_pair": f"Exact source acquisition for {observed.module} is incomplete.",
        "both_versions_examined": f"Examined both exact versions of {observed.module}.",
    }
    detail = details[observed.reason]
    if observed.module and run is not None and run.result is not None:
        origins = {
            (fact_identity("call", path.target_file, path.target_span),
             fact_identity("call", path.adapter_file, path.adapter_span))
            for path in observed.paths
        }
        signatures = {sig.fact_id: sig for unit in run.result.units if unit.facts
                      for sig in unit.facts.signatures}
        paired = defaultdict(list)
        versioned_witnesses = 0
        roles = {"old_dependency", "proposed_dependency"}
        for witness in run.result.candidates:
            call = (witness.root_call_id, witness.comparison.call_id)
            callee = witness.callee_role
            if callee.role not in roles:
                continue
            versioned_witnesses += 1
            if call in origins and callee.module == observed.module:
                signature = signatures[witness.comparison.signature_id]
                paired[call, signature.qualified_name].append(witness)
        target_calls = {call[0] for (call, _), rows in paired.items()
                        if {w.callee_role.role for w in rows} == roles}
        count = len(target_calls)
        facts.append(_fact("paired_calls", "Target calls with both version witnesses", count))
        if count:
            detail += f" Conditional comparisons cover {count} target {'call' if count == 1 else 'calls'}."
        if (observed.state == "examined" and 1 < count == len(origins) == len(paired)
                and versioned_witnesses == 2 * count):
            overview, signature_sources = _shared_adapter_call_facts(
                run.result, paired.values(), signatures, file_sources, sources.catalog.target,
            )
            facts.extend(overview)
            locations += signature_sources
    p.assess(
        "caller-signature-adapter-calls", "Adapter call source acquisition", "caller_signature.acquisition",
        observed.state, detail, reason=observed.reason,
        status="available" if observed.state == "examined" else "problem",
        strength="recorded_fact" if observed.state == "examined" else "unresolved",
        proposition="A reached adapter declaration and an import trace justify an exact changed-module question.",
        facts=tuple(facts), source_ids=locations + refs,
        limitations=("The result applies to admitted static paths and preserves their runtime conditions.",),
        question="Which exact module sources or conditional comparisons were obtained?",
    )


def _shared_adapter_call_facts(result, pairs, signatures, file_sources, target):
    """Project one common, complete result for all versioned witnesses, if proven."""
    calls = {call.fact_id: call for unit in result.units if unit.facts for call in unit.facts.calls}
    versions = {"old_dependency": target.old_version, "proposed_dependency": target.proposed_version}
    common: dict[str, SourceComparisonCandidate] = {}
    roots = []
    for rows in pairs:
        root = calls[rows[0].root_call_id]
        roots.append(root)
        for witness in rows:
            role = witness.callee_role.role
            comparison = witness.comparison
            if (witness.callee_role.version != versions[role]
                    or comparison.outcome != "bound" or not comparison.checks_complete
                    or witness.import_fallback is not None
                    or "execution_reaches_selected_body_and_branch" not in witness.premises):
                return (), ()
            exemplar = common.setdefault(role, witness)
            binding = root.binding
            original_binding = calls[exemplar.root_call_id].binding
            # Scope and trace describe each root's location and history. The
            # shared fit still requires the same binding state and reasons.
            if (comparison != exemplar.comparison or witness.premises != exemplar.premises
                    or (binding is None) != (original_binding is None)
                    or (binding and replace(binding, scope=original_binding.scope,
                                            trace=original_binding.trace) != original_binding)):
                return (), ()

    old, proposed = (common[role] for role in versions)
    old_fit, proposed_fit = old.comparison, proposed.comparison
    if (replace(old_fit, signature_id=proposed_fit.signature_id) != proposed_fit
            or old.premises != proposed.premises):
        return (), ()

    def location(fact, label):
        return f"{file_sources[fact.unit_id]} L{fact.span.line}:{fact.span.column} {label}"

    compared = calls[old_fit.call_id]
    old_signature, proposed_signature = (signatures[fit.signature_id] for fit in (old_fit, proposed_fit))
    roots.sort(key=lambda root: (file_sources[root.unit_id], root.span.line, root.span.column))
    shown_roots = roots[:8]
    target_locations = ", ".join(location(root, root.expression) for root in shown_roots)
    if len(roots) > len(shown_roots):
        target_locations += f" and {len(roots) - len(shown_roots)} more in detailed witnesses"
    facts = (
        _fact("shared_target_calls", "Target calls in the shared comparison", target_locations),
        _fact("shared_compared_call", "Shared compared call", location(compared, compared.expression)),
        _fact("shared_old_signature", "Shared old signature", location(old_signature, old_signature.qualified_name)),
        _fact("shared_proposed_signature", "Shared proposed signature",
              location(proposed_signature, proposed_signature.qualified_name)),
    )
    named_keywords = ", ".join(k.name for k in old_fit.keyword_reception if k.outcome == "named_parameter")
    if named_keywords:
        facts += (_fact("shared_named_keywords", "Shared named keywords", named_keywords),)
    return facts, (file_sources[old_signature.unit_id], file_sources[proposed_signature.unit_id])


def _project_caller_signature_sample_python(p, sources, refs, file_sources):
    scenario = sources.sample_python
    workflow_ref = p.source(
        "target_source",
        locator=_repository_file_locator(scenario.repository, scenario.revision, scenario.selection.workflow_path),
        method="Explicit workflow selection at the exact PR head",
        content=scenario.workflow_text,
        identity=(_fact("repository", "Repository", scenario.repository),
                  _fact("revision", "Revision", scenario.revision),
                  _fact("path", "Workflow", scenario.selection.workflow_path)),
        limitation="A selected static workflow job does not establish execution or installed state.",
    )
    ready = scenario.python_line is not None
    p.assess(
        "caller-signature-sample-python", "Declared Python for adapter samples", "caller_signature.sample_python",
        "declared" if ready else "unresolved",
        f"Selected workflow job declares Python {scenario.python_line}."
        if ready else "The selected job did not establish a supported Python declaration for the dependency.",
        reason=scenario.reason, status="available" if ready else "problem",
        strength="grounded_interpretation" if ready else "unresolved",
        proposition="One selected workflow declaration scopes the adapter metadata comparison.",
        source_ids=(workflow_ref, *refs),
        facts=(_fact("job", "Selected workflow job", scenario.selection.job),
               _fact("workflow", "Workflow file", scenario.selection.workflow_path),
               _fact("workflow_source", "Workflow source", workflow_ref),
               _fact("dependency_file", "Dependency file", scenario.dependency_path),
               _fact("python_line", "Declared Python line", scenario.python_line),
               _fact("python_location", "Declaration location", scenario.python_location),
               *((_fact("sampling_mode", "Adapter sample selection", "ranked"),)
                 if scenario.selection.rank_adapters else ())),
    )
    sample_refs_by_release = {}
    if sources.catalog is not None:
        modules = {(module.source_id, module.path): module for module in sources.modules}
        for file in sources.catalog.files:
            module = modules.get((file.source_id, file.path))
            if module is not None and module.role == "constraint_sample":
                source_ref = file_sources[sources.catalog.descriptor(file)["file_id"]]
                sample_refs_by_release.setdefault((module.package, module.version), []).append(source_ref)
    if scenario.selection.rank_adapters:
        _project_adapter_rank_decisions(p, scenario, workflow_ref, refs, sample_refs_by_release)
    if not scenario.releases:
        return
    observed = {(row.request.package, row.request.version): row.association.release
                for row in sources.acquisition.module_requests if row.association is not None}
    for release in scenario.releases:
        key = release.package, release.version
        snapshot = observed.get(key)
        metadata = p.source(
            "package_metadata", locator=snapshot.source_url if snapshot else None,
            method="Exact published file declarations from the source release observation",
            identity=(_fact("package", "Package", release.package), _fact("version", "Release", release.version),
                      _fact("python_line", "Selected Python line", scenario.python_line), *(
                          _fact(f"file_{i}", item.file.filename,
                                f"SHA-256 {item.file.sha256}, Requires-Python {item.file.requires_python!r}, "
                                f"yanked {item.file.yanked}, {item.state}"
                                + (f", stable patch {item.witness_patch}" if item.witness_patch else ""))
                          for i, item in enumerate(release.files)
                      )),
            retrieved_at=snapshot.retrieved_at.isoformat() if snapshot else None,
            limitation="Selected metadata fields only. Platform, resolver choice and installation are unobserved.",
        )
        sample_refs = sample_refs_by_release.get(key, ())
        statements = {
            "overlaps": "A published non-yanked file declares an overlap with the selected Python line.",
            "excludes": "All checked non-yanked files exclude the selected Python line.",
            "unknown": "Published file declarations did not establish overlap or complete exclusion.",
        }
        p.assess(
            "caller-signature-sample-python-" + sha256(("\0".join(key)).encode()).hexdigest(),
            "Published Python requirements for sampled adapter", "caller_signature.sample_python", release.state,
            statements[release.state],
            strength="grounded_interpretation" if release.state != "unknown" else "recorded_fact",
            proposition="Published Requires-Python comparison for the selected workflow declaration.",
            facts=(_fact("package", "Sampled package", release.package),
                   _fact("version", "Sampled release", release.version),
                   _fact("python_line", "Selected Python line", scenario.python_line),
                   _fact("metadata_source", "Published file metadata source", metadata)),
            source_ids=(workflow_ref, metadata, *sample_refs, *refs),
        )


def _project_adapter_rank_decisions(p, scenario, workflow_ref, refs, sample_refs_by_release):
    index_refs = {}
    for decision in scenario.rank_decisions:
        index = decision.index
        if index is not None and index not in index_refs:
            index_refs[index] = p.source(
                "package_metadata", locator=index.source_url, method="Bounded PyPI Simple Index JSON",
                identity=(_fact("serial", "Index serial", index.serial),
                          _fact("sha256", "Index response SHA-256", index.sha256),
                          _fact("file_count", "Index file entries", index.file_count)),
                retrieved_at=index.observed_at.isoformat(),
                limitation="Selected index identity and recorded decisions. The full index body is not retained here.",
            )
        index_ref = index_refs.get(index)
        sample_refs = sample_refs_by_release.get((decision.package, decision.version), ())
        accepted = decision.state == "confirmed"
        file = decision.file
        facts = (
            _fact("package", "Adapter package", decision.package),
            _fact("constraint", "Visible version constraint", decision.constraint or "(unconstrained)"),
            _fact("python_line", "Declared Python line", scenario.python_line),
            _fact("index_source", "Index source", index_ref),
            _fact("checked_versions", "Versions checked in descending order", decision.checked_versions),
            _fact("unclassified_files", "Unclassifiable filenames", decision.unclassified_files),
            _fact("version", "Index-selected version", decision.version),
            _fact("blocked_version", "Unclassified candidate version", decision.blocked_version),
            _fact("source_retained", "Ranked adapter source retained", bool(sample_refs)),
        )
        if file is not None:
            facts += (_fact("file", "Index-selected file", file.file.filename),
                      _fact("index_file_sha256", "Index file SHA-256", file.file.sha256),
                      _fact("index_requires_python", "Index file Requires-Python", file.file.requires_python),
                      _fact("patch_witness", "Overlapping stable Python patch", file.witness_patch))
        if decision.exact_file is not None:
            facts += (_fact("release_file_sha256", "Exact-release file SHA-256", decision.exact_file.sha256),
                      _fact("release_requires_python", "Exact-release file Requires-Python", decision.exact_file.requires_python),
                      _fact("release_file_yanked", "Exact-release file yanked", decision.exact_file.yanked))
        p.assess(
            "caller-signature-adapter-rank-" + sha256(("\0".join((decision.package, decision.constraint))).encode()).hexdigest(),
            "Ranked adapter sample", "caller_signature.sample_python",
            "confirmed" if accepted else "unresolved",
            "The ranked index file matched the exact published release."
            if accepted else "A ranked adapter sample could not be established.",
            reason=decision.reason, status="available" if accepted else "problem",
            strength="grounded_interpretation" if accepted else "unresolved",
            proposition="An exact published file supports the selected adapter source sample for the declared Python line.",
            source_ids=(workflow_ref, *((index_ref,) if index_ref is not None else ()), *sample_refs, *refs),
            facts=facts,
        )


def _project_selected_ci_log(p: _ReportEvidence, observation: CIJobLogDiagnostic) -> None:
    """Project only the recorded exact job text finding, never reparse a full log."""
    observed = observation.state == "observed_keyword_error"
    source_ref = p.source(
        "ci_job_log_excerpt", locator=observation.source_url,
        method="ci.job_log_diagnostic.acquire_selected_ci_diagnostic",
        identity=tuple(
            _fact(name, name.replace("_", " ").capitalize(), getattr(observation, name))
            for name in (
                "repository", "head_sha", "run_id", "run_attempt", "job_id",
                "log_bytes", "log_sha256", "error_line", "install_line",
            )
        ),
        content=observation.error_excerpt if observed else None,
        limitation=(
            "Only the selected error substring is retained, not the complete "
            "untrusted CI job log. The full-log digest does not recover its bytes. "
            "The signed storage redirect and authentication token are never retained."
        ),
    )
    if observed:
        detail = (
            f"Historical selected job log contains {observation.error_excerpt}. "
            "This is an observed log-text exception, not a confirmed imported "
            "module identity, upgrade-caused regression, or whole-run cause."
        )
    elif observation.state == "unclassified_log":
        detail = (
            "The bounded selected job log was acquired, but no single admitted "
            "Python unexpected-keyword exception text was established."
        )
    else:
        detail = (
            f"Selected exact job-log acquisition was unavailable: {observation.reason}."
        )
    p.assess(
        "ci-job-log", "Selected historical CI job-log observation",
        "ci.job_log_diagnostic", observation.state, detail,
        status="available" if observed else "problem",
        reason=observation.reason,
        strength="recorded_fact" if observed else "unresolved",
        proposition=(
            "One exact-job log text observation only; no source-to-loaded-runtime "
            "identity, test-regression counterfactual or maintainer permission."
        ),
        facts=tuple(
            _fact(name, name.replace("_", " ").capitalize(), getattr(observation, name))
            for name in (
                "run_id", "run_attempt", "job_id", "head_sha", "log_bytes",
                "log_sha256", "error_line", "error_excerpt", "rejected_keyword",
                "compared_callee", "install_token", "install_line",
            )
        ),
        source_ids=(source_ref,),
        limitations=(
            "Full original CI log is not retained; only a selected admitted excerpt.",
            "A pip installation summary is not same-process imported-module proof.",
            "Matching a keyword in two sources does not prove the upgrade caused CI failure.",
        ),
        question=(
            "Which exact module file/version and callable were imported inside pytest, "
            "and does a controlled comparison establish the dependency upgrade caused the error?"
        ),
    )


def _project_caller_signature_text(p: _ReportEvidence, boundary: CapturedNativeBoundary,
                                 native: CallerSignatureNativeProjection) -> tuple[dict[str, str], tuple[str, ...]]:
    # Exact native receipts/results are producer sources, with original text kept in
    # separate source entries. This preserves full costs, traces and gap details even
    # where the human summary is intentionally shorter than the native representation.
    producer_sources = tuple(
        p.source("producer_assessment", method=record.producer_method or record.owner,
                 content=record.payload.decode("utf-8"),
                 identity=(_fact("family", "Native family", record.family),
                           _fact("record_id", "Native record", record.record_id)),
                 limitation="Recorded native producer evidence, including its original limits and gaps.")
        for record in boundary.records
        if record.family in {"caller_signature_sources", "caller_signature_comparison"}
        and record.outcome == "recorded"
    )
    sources = native.sources
    file_sources: dict[str, str] = {}
    if sources and sources.catalog:
        catalog = sources.catalog
        scopes = {scope.source_id: scope for scope in catalog.scopes}
        modules = {(m.source_id, m.path): m for m in sources.modules}
        for file in catalog.files:
            descriptor = catalog.descriptor(file)
            scope = scopes[file.source_id]
            module = modules.get((file.source_id, file.path))
            file_sources[descriptor["file_id"]] = p.source(
                "target_source" if scope.repository == boundary.target.repository else "dependency_source",
                locator=_repository_file_locator(scope.repository, scope.revision, file.path),
                identity=tuple(_fact(name, label, value) for name, label, value in (
                    ("file_id", "File identity", descriptor["file_id"]),
                    ("source_id", "Catalog scope", file.source_id),
                    ("repository", "Repository", scope.repository), ("revision", "Revision", scope.revision),
                    ("path", "Path", file.path), ("sha256", "Content SHA-256", descriptor["content_sha256"]),
                    ("role", "Source role", module.role if module else "retained_non_python"),
                    ("package", "Package", module.package if module else None),
                    ("version", "Version", module.version if module else None),
                    ("coverage", "Coverage", scope.coverage_limit),
                    ("acquisition_snapshot_at", "Acquisition snapshot time",
                     sources.acquisition.observed_at.isoformat() if sources.acquisition.observed_at else None),
                )),
                method=scope.capture_basis, content=file.content,
                retrieved_at=None,
                limitation=scope.coverage_limit + " Retained text does not prove examination or runtime binding.",
            )
    return file_sources, producer_sources


def _project_caller_signature_coverage(p: _ReportEvidence, sources: CallerSignatureSources | None,
                                     refs: tuple[str, ...], file_sources: dict[str, str]) -> None:
    if sources is None:
        p.not_evaluated("caller-signature-coverage", "Caller/signature source coverage", "caller_signature.acquisition")
    else:
        receipt = sources.acquisition
        coverage_facts = [
            _fact("source_files", "Retained source files", len(file_sources)),
            _fact("module_receipts", "Module source receipts", len(receipt.module_requests)),
            _fact("unexamined_modules", "Unexamined acquisition modules", len(receipt.unexamined_modules)),
            _fact("material_omissions", "Material omissions", len(receipt.material_omissions)),
        ]
        if receipt.transport:
            transport = receipt.transport
            coverage_facts.extend((
                _fact("github_requests", "GitHub requests", transport.github_requests),
                _fact("provider_requests", "All-provider requests", transport.provider_requests),
                _fact("body_bytes", "Received body bytes", transport.decoded_body_bytes),
                _fact("elapsed_hex", "Acquisition seconds (exact float)", transport.elapsed.seconds_hex),
            ))
        moves = {m.repository_move.redirect: m.repository_move for m in receipt.module_requests
                 if m.repository_move is not None}
        for index, move in enumerate(moves.values(), start=1):
            redirect = move.redirect
            detail = (f"{redirect.repository} → {move.canonical_repository} verified as public GitHub repository "
                      f"ID {redirect.repository_id}" if move.verified else
                      f"{redirect.repository} redirected to GitHub repository ID {redirect.repository_id}; verification incomplete")
            coverage_facts.append(_fact(f"repository_move_{index}", "Declared library repository move",
                                        f"{detail} (tag request {redirect.requested_tag})."))
        p.assess("caller-signature-coverage", "Caller/signature source coverage", "caller_signature.acquisition",
                 receipt.state, "Coverage applies only to the admitted retained acquisition horizon.",
                 status="problem" if receipt.state == "failed" else "available",
                 proposition="Captured material and acquisition omissions are recorded, not exhaustive repository coverage.",
                 facts=tuple(coverage_facts), source_ids=refs,
                 limitations=receipt.retention_gaps + receipt.adapter_limitations,
                 question="Which omitted or unexamined source could change the candidate horizon?")


def _project_caller_signature_analysis(p: _ReportEvidence, run: SourceAnalysisRun | None,
                                     refs: tuple[str, ...], file_sources: dict[str, str]) -> None:
    if run is None:
        p.not_evaluated("caller-signature-analysis", "Caller/signature analysis", "caller_signature.worker")
    else:
        result = run.result
        facts = [_fact("elapsed_hex", "Worker seconds (exact float)", run.elapsed.seconds_hex),
                 _fact("input_sha256", "Exact analysis input", run.input_sha256)]
        if result:
            facts.extend((
                _fact("distinct_roots", "Distinct target roots", len({c.root_call_id for c in result.candidates})),
                _fact("witnesses", "Conditional comparison witnesses", len(result.candidates)),
                _fact("unexamined_units", "Unexamined retained units", sum(u.coverage == "unexamined" for u in result.units)),
                _fact("gaps", "Discovery gaps", len(result.gaps)),
                _fact("source_bytes", "Analyzed source bytes", result.work.source_bytes),
                _fact("states_examined", "Correspondence states examined", result.work.states_examined),
                _fact("gaps_omitted", "Omitted gap diagnostics", result.work.gaps_omitted),
            ))
        p.assess("caller-signature-analysis", "Caller/signature analysis", "caller_signature.worker",
                 run.state, run.problem_detail or "Recorded bounded source analysis completed with its original coverage.",
                 reason=run.reason or "recorded_owner_result", status="available" if result else "problem",
                 proposition="Completion records producer execution, independently of coverage or compatibility.",
                 facts=tuple(facts), source_ids=refs,
                 limitations=("Unexamined retained text and no candidates are not absence-of-exposure proof.",),
                 question="What installed version, import binding and runtime dispatch make these conditional witnesses applicable?")
        if result:
            _project_caller_signature_witnesses(p, result, refs, file_sources)


def _project_caller_signature_witnesses(p: _ReportEvidence, result: SourceAnalysisResult,
                                      refs: tuple[str, ...], file_sources: dict[str, str]) -> None:
    calls = {c.fact_id: c for u in result.units if u.facts for c in u.facts.calls}
    signatures = {s.fact_id: s for u in result.units if u.facts for s in u.facts.signatures}
    for candidate in result.candidates:
        comparison = candidate.comparison
        root, call, signature = calls[candidate.root_call_id], calls[comparison.call_id], signatures[comparison.signature_id]
        path_units = tuple(dict.fromkeys((root.unit_id, call.unit_id, signature.unit_id,
                                          *(step.unit_id for step in candidate.steps))))
        candidate_refs = tuple(file_sources[uid] for uid in path_units)
        witness = candidate.callee_role
        detail = (f"Root {candidate.root_call_id}, witness {candidate.candidate_id}: "
                  f"{witness.role} {witness.package}=={witness.version} receives {call.expression} "
                  f"at {signature.qualified_name}: {comparison.outcome}. Conditional source evidence.")
        candidate_facts = [
            _fact("root_call_id", "Target root", candidate.root_call_id),
            _fact("root_location", "Target root source", f"{file_sources[root.unit_id]} L{root.span.line} {root.expression}"),
            _fact("witness_id", "Witness", candidate.candidate_id),
            _fact("caller", "Compared call", f"{file_sources[call.unit_id]} L{call.span.line} {call.expression}"),
            _fact("callee", "Selected signature", f"{file_sources[signature.unit_id]} L{signature.span.line} {signature.qualified_name}"),
            _fact("role", "Callee role", witness.role), _fact("version", "Callee version", witness.version),
            _fact("receiver", "Receiver assumption", comparison.receiver_mode),
            _fact("checks_complete", "Local checks complete", comparison.checks_complete),
        ]
        if root.binding:
            binding = root.binding
            candidate_facts.extend((
                _fact("root_binding", "Root binding state", binding.state),
                _fact("root_origins", "Possible imported origins", ", ".join(binding.possible_imports)),
                _fact("root_unknown", "Unknown binding possible", binding.unknown_possible),
                _fact("root_unbound", "Unbound possible", binding.unbound_possible),
            ))
        fallback = candidate.import_fallback
        if fallback is not None:
            source_id = file_sources[fallback.unit_id]
            candidate_facts.extend((
                _fact("import_fallback_source", "Fallback import source", source_id),
                _fact("import_fallback_binding", "Shared import binding", fallback.binding),
            ))
            for name, label, value, span in (
                ("preferred", "Preferred module", fallback.preferred_module, fallback.preferred_span),
                ("exception", "Fallback condition", fallback.exception_name, fallback.exception_span),
                ("selected", "Fallback module", fallback.fallback_module, fallback.fallback_span),
            ):
                candidate_facts.extend((
                    _fact(f"import_fallback_{name}", label, value),
                    _fact(f"import_fallback_{name}_span", f"{label} span",
                          f"L{span.line}:{span.column}-L{span.end_line}:{span.end_column}"),
                ))
        candidate_facts.extend(_fact(f"path_{i}", "Path step",
            f"{file_sources[step.unit_id]} L{step.span.line}:{step.span.column} "
            f"{step.operation} {step.expression}") for i, step in enumerate(candidate.steps))
        candidate_facts.extend(_fact(f"keyword_{i}", "Keyword reception", f"{k.name}: {k.outcome}")
                               for i, k in enumerate(comparison.keyword_reception))
        candidate_facts.extend(_fact(f"violation_{i}", "Local violation", f"{v.reason}: {v.parameter}")
                               for i, v in enumerate(comparison.violations))
        p.assess("caller-signature-comparison-" + sha256(candidate.candidate_id.encode()).hexdigest(),
                 "Conditional caller/signature witness", "caller_signature.analysis", comparison.outcome,
                 detail, proposition="Only the selected source-level argument reception is established under recorded premises.",
                 facts=tuple(candidate_facts), source_ids=refs + candidate_refs,
                 limitations=candidate.premises + comparison.remaining_premises + comparison.unresolved_checks)
