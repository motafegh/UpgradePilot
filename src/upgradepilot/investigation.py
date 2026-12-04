"""Application orchestration for one read-only public pull-request investigation.

The application boundary coordinates already-defined provider/domain modules and returns
typed evidence for presentation. The normal CI branch now supplies exact project-environment
source bundles to the coverage/static-evidence owner so one workflow parse/traversal derives
direct requirements, project-environment consumption, and direct invocation together.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

from .caller_signature.acquisition import AcquisitionSession
from .caller_signature.sample_python import SelectedSamplePythonJob
from .caller_signature.source_evidence import CallerSignatureSources
from .caller_signature.source_progress import collect_source_progress
from .caller_signature.worker import run_source_analysis
from .ci.dependency_exercise import (
    DependencyCICoverageResult,
    WorkflowDependencyCoverageInput,
)
from .ci.selected_workflow import SelectedWorkflowObservation, inspect_selected_workflow
from .github.workflow_definition import SelectedWorkflowJob
from .ci.dependency_state import (
    RuntimeDependencyStateResult,
)
from .dependency.change import DependencyChangeProblem, DependencyVersionChange
from .ci.job_log_diagnostic import (
    SelectedCIJob, acquire_selected_ci_diagnostic,
)
from .dependency.environment import (
    DependencySourceContext,
    RequirementsFileDependencyContext,
)
from .github.actions import GitHubActionsClient, WorkflowJob, WorkflowRun
from .github.changelog import (
    ChangelogPathDiscoveryResult,
    DiscoveredChangelogPath,
    GitHubChangelogPathClient,
)
from .github.pull_request import (
    ChangedFile,
    GitHubPullRequestClient,
    PullRequestIdentity,
)
from .github.repository import GitHubRepositoryClient
from .github.tag import (
    GitHubTagCommitClient,
    GitHubTagCommitEvidence,
    GitHubTagCommitProblem,
    GitHubTagCommitResult,
)
from .impact.artifact_python_compatibility import (
    DeclaredPythonReleaseCompatibility,
    FilePythonDeclarations,
    evaluate_release_python_compatibility,
)
from .impact.artifact_serviceability import (
    ArtifactServiceabilityCandidateResult,
    ArtifactServiceabilityImpactAssessment,
    ArtifactServiceabilityImpactCandidate,
    build_artifact_serviceability_impact_candidate,
    evaluate_artifact_serviceability_impact,
)
from .impact.python_support import (
    PythonSupportDropImpactAssessment,
    PythonSupportDropInvestigationSelection,
    build_python_support_drop_impact_candidate,
    evaluate_python_support_drop_impact,
    select_python_support_drop_investigation,
)
from .investigation_inputs import CIAcquisitionError, acquire_dependency_inputs, prepare_ci_evidence
from .pypi.release import (
    PackageReleaseEvidence,
    PackageReleaseIndexEvidence,
    PackageReleaseIndexResult,
    PackageReleaseResult,
    PyPIReleaseClient,
    PyPIReleaseIndexClient,
)
from .target.artifact_environment import (
    TargetArtifactEnvironmentEvidence,
    TargetArtifactEnvironmentResult,
    interpret_target_artifact_environment,
)
from .target.python import TargetPythonEvidence, interpret_target_python_declaration
from .target.relevance import (
    TargetPythonRelevanceResult,
    evaluate_target_python_relevance,
)
from .upstream.claim import (
    GroundedPythonSupportDropClaim,
    UpstreamSupportDropClaimResult,
)
from .upstream.interval import (
    AuthoritativeUpstreamIntervalEvidence,
    TaggedChangelogEvidence,
    UpstreamAuthoritySourceProblem,
    UpstreamIntervalAuthorityResult,
    assemble_upstream_interval_authority,
    release_interval_from_dependency_change,
)
from .upstream.interval_evidence import (
    CrossedReleaseIndexSelectionResult,
    SelectedCrossedReleaseIndex,
    TaggedChangelogCompositionResult,
    build_tagged_changelog_evidence,
    select_crossed_release_index,
)
from .upstream.repository import (
    UpstreamRepositoryEvidence,
    UpstreamRepositoryResolver,
    UpstreamRepositoryResult,
)
from .upstream.support_drop import evaluate_support_drop_runtime
from .workspace.checkpoint_revision import CheckpointRevision
from .workspace.lifecycle_host import (
    CapabilityResult, ExecutionAuthority, HostCapability, InvestigationWorkspaceHost,
)
from .workspace.lifecycle_records import (
    InvestigationNeed,
    LifecycleMethodIdentity,
    RequestAdmission,
)
from .workspace.material_validity import native_material_closure
from .workspace.native_capture import NativeInvestigationCapture
from .workspace.repository_read_capability import (
    REPOSITORY_READ_CAPABILITY,
    repository_read_capability,
)

SupportDropEvaluator = Callable[
    [AuthoritativeUpstreamIntervalEvidence],
    UpstreamSupportDropClaimResult,
]


@dataclass(frozen=True, slots=True)
class DependencySourceArtifactEnvironmentResult:
    """Associate one dependency source with one static target-environment result."""

    dependency_source: DependencySourceContext
    target_environment: TargetArtifactEnvironmentResult
    python_compatibility: DeclaredPythonReleaseCompatibility | None = None


@dataclass(frozen=True, slots=True)
class PublicPullRequestInvestigation:
    """Typed result of the current read-only evidence and reasoning sequence."""

    pull_request: PullRequestIdentity
    changed_files: tuple[ChangedFile, ...]
    dependency_result: DependencyVersionChange | DependencyChangeProblem
    target_python_result: TargetPythonEvidence | None
    workflow_evidence: tuple[tuple[WorkflowRun, tuple[WorkflowJob, ...]], ...]
    ci_coverage_result: DependencyCICoverageResult | None
    runtime_dependency_state_result: RuntimeDependencyStateResult | None
    package_result: PackageReleaseResult | None
    upstream_repository_result: UpstreamRepositoryResult | None
    release_index_result: PackageReleaseIndexResult | None = None
    crossed_release_result: CrossedReleaseIndexSelectionResult | None = None
    tag_commit_result: GitHubTagCommitResult | None = None
    changelog_path_result: ChangelogPathDiscoveryResult | None = None
    tagged_changelog_result: TaggedChangelogCompositionResult | None = None
    upstream_interval_result: UpstreamIntervalAuthorityResult | None = None
    upstream_support_drop_result: UpstreamSupportDropClaimResult | None = None
    target_python_relevance_result: TargetPythonRelevanceResult | None = None
    python_support_drop_pre_investigation_result: (
        PythonSupportDropImpactAssessment | None
    ) = None
    python_support_drop_investigation_selection: (
        PythonSupportDropInvestigationSelection | None
    ) = None
    python_support_drop_impact_result: PythonSupportDropImpactAssessment | None = None
    old_package_result: PackageReleaseResult | None = None
    artifact_serviceability_candidate_result: ArtifactServiceabilityCandidateResult = (
        None
    )
    target_artifact_environment_results: tuple[
        DependencySourceArtifactEnvironmentResult, ...
    ] = ()
    artifact_serviceability_impact_result: (
        ArtifactServiceabilityImpactAssessment | None
    ) = None
    workspace_revision: CheckpointRevision | None = None
    ci_workflow_inputs: tuple[WorkflowDependencyCoverageInput, ...] = ()
    proposed_file_python: FilePythonDeclarations | None = None
    old_file_python: FilePythonDeclarations | None = None
    ci_acquisition_error: CIAcquisitionError | None = None
    selected_workflow: SelectedWorkflowObservation | None = None


def investigate_public_pull_request(
    repository: str,
    pull_number: int,
    *,
    token: str | None = None,
    expected_base: str | None = None,
    expected_head: str | None = None,
    pull_client: GitHubPullRequestClient | None = None,
    actions_client: GitHubActionsClient | None = None,
    repository_client: GitHubRepositoryClient | None = None,
    package_client: PyPIReleaseClient | None = None,
    release_index_client: PyPIReleaseIndexClient | None = None,
    upstream_repository_resolver: UpstreamRepositoryResolver | None = None,
    tag_client: GitHubTagCommitClient | None = None,
    changelog_client: GitHubChangelogPathClient | None = None,
    support_drop_evaluator: SupportDropEvaluator | None = None,
    native_capture: NativeInvestigationCapture | None = None,
    workspace_host: InvestigationWorkspaceHost | None = None,
    selected_workflow_job: SelectedWorkflowJob | None = None,
) -> PublicPullRequestInvestigation:
    """Run the current evidence graph without presentation or exit-policy logic.

    Optional revision guards stop at the first PR observation before further acquisition.
    Native owners run once. A generic synchronous Workspace host publishes coherent native
    progress and selected-capability lifecycle; supply a host with a schema-2 store for
    durable publication. Default publication is volatile and chooses no filesystem location.
    The legacy report fields remain during later consumer migration; workspace_revision is
    the immutable canonical boundary, not a new evaluation or a resumable report.
    """

    pull_client = pull_client or GitHubPullRequestClient(token=token)
    actions_client = actions_client or GitHubActionsClient(token=token)
    repository_client = repository_client or GitHubRepositoryClient(token=token)
    observed_file_python: dict[int, FilePythonDeclarations] = {}

    def remember_file_python(release: PackageReleaseEvidence, rows: FilePythonDeclarations) -> None:
        # The observer runs on the same release object the client returns to this investigation.
        observed_file_python[id(release)] = rows

    package_client = package_client or PyPIReleaseClient(
        retain_advisories=True, observe_file_python=remember_file_python,
    )
    release_index_client = release_index_client or PyPIReleaseIndexClient()
    upstream_repository_resolver = (
        upstream_repository_resolver or UpstreamRepositoryResolver()
    )
    tag_client = tag_client or GitHubTagCommitClient(token=token)
    changelog_client = changelog_client or GitHubChangelogPathClient(token=token)
    support_drop_evaluator = support_drop_evaluator or evaluate_support_drop_runtime

    acquired_inputs = acquire_dependency_inputs(
        repository, pull_number, pull_client, repository_client,
        expected_base=expected_base, expected_head=expected_head,
        retain_head_uv_lock=True,
    )
    pull_request = acquired_inputs.identity
    changed_files = acquired_inputs.changed_files
    dependency_result = acquired_inputs.dependency
    source_contexts = acquired_inputs.source_contexts

    native_capture = native_capture or NativeInvestigationCapture()
    workspace_host = workspace_host or InvestigationWorkspaceHost()
    native_capture.start(
        pull_request, changed_files, dependency_result, source_contexts,
        description=acquired_inputs.description,
    )
    initial_boundary = native_capture.partial_snapshot()
    native_evaluation_method = LifecycleMethodIdentity(
        "impact.python_support",
        "impact.python_support.evaluate_python_support_drop_impact",
        None,
        None,
        "native-python-impact-caller/1",
        None,
        ("producer_version_unavailable",),
    )
    native_selection_method = LifecycleMethodIdentity(
        "impact.python_support",
        "impact.python_support.select_python_support_drop_investigation",
        None,
        None,
        "native-investigation-selection/1",
        None,
        ("producer_version_unavailable",),
    )
    workspace_host.bind_native_callers(
        authority=ExecutionAuthority(
            initial_boundary.target,
            frozenset({REPOSITORY_READ_CAPABILITY}),
            frozenset({"repository_read"}),
        ),
        capabilities=(repository_read_capability(pull_request, repository_client),),
        methods=(native_evaluation_method, native_selection_method),
    )
    workspace_host.initialize(initial_boundary)

    target_python_result: TargetPythonEvidence | None = None
    workflow_evidence: tuple[tuple[WorkflowRun, tuple[WorkflowJob, ...]], ...] = ()
    coverage_inputs: tuple[WorkflowDependencyCoverageInput, ...] = ()
    ci_acquisition_error: CIAcquisitionError | None = None
    ci_coverage_result: DependencyCICoverageResult | None = None
    runtime_dependency_state_result: RuntimeDependencyStateResult | None = None
    package_result: PackageReleaseResult | None = None
    old_package_result: PackageReleaseResult | None = None
    proposed_file_python: FilePythonDeclarations | None = None
    old_file_python: FilePythonDeclarations | None = None
    artifact_serviceability_candidate_result: ArtifactServiceabilityCandidateResult = (
        None
    )
    target_artifact_environment_results: tuple[
        DependencySourceArtifactEnvironmentResult, ...
    ] = ()
    artifact_serviceability_impact_result: (
        ArtifactServiceabilityImpactAssessment | None
    ) = None
    upstream_repository_result: UpstreamRepositoryResult | None = None
    release_index_result: PackageReleaseIndexResult | None = None
    crossed_release_result: CrossedReleaseIndexSelectionResult | None = None
    tag_commit_result: GitHubTagCommitResult | None = None
    changelog_path_result: ChangelogPathDiscoveryResult | None = None
    tagged_changelog_result: TaggedChangelogCompositionResult | None = None
    upstream_interval_result: UpstreamIntervalAuthorityResult | None = None
    upstream_support_drop_result: UpstreamSupportDropClaimResult | None = None
    target_python_relevance_result: TargetPythonRelevanceResult | None = None
    python_support_drop_pre_investigation_result: (
        PythonSupportDropImpactAssessment | None
    ) = None
    python_support_drop_investigation_selection: (
        PythonSupportDropInvestigationSelection | None
    ) = None
    python_support_drop_impact_result: PythonSupportDropImpactAssessment | None = None

    selected_workflow = None
    if isinstance(dependency_result, DependencyVersionChange):
        try:
            prepared_ci = prepare_ci_evidence(
                acquired_inputs, actions_client, repository_client
            )
        except CIAcquisitionError as error:
            ci_acquisition_error = error
            workflow_evidence = error.observed_attempts
        else:
            workflow_evidence = prepared_ci.workflow_evidence
            coverage_inputs = prepared_ci.inputs
            ci_coverage_result = prepared_ci.coverage
            runtime_dependency_state_result = prepared_ci.runtime
            native_capture.capture_ci(
                prepared_ci.inputs, ci_coverage_result, runtime_dependency_state_result
            )

        if selected_workflow_job is not None:
            # Do not replace or augment observed CI with an independently selected source.
            if ci_coverage_result is not None and ci_coverage_result.reason == "no_exact_head_workflows":
                selected_workflow = inspect_selected_workflow(
                    selected_workflow_job, pull_request, dependency_result,
                    source_contexts, repository_client,
                )
            else:
                selected_workflow = SelectedWorkflowObservation(
                    selected_workflow_job, pull_request.repository, pull_request.head_sha,
                    "exact_head_ci_present" if ci_coverage_result is not None
                    else "ci_inventory_unresolved",
                )

        package_result = package_client.get_release(
            dependency_result.package,
            dependency_result.proposed_version,
        )
        if isinstance(package_result, PackageReleaseEvidence):
            proposed_file_python = observed_file_python.get(id(package_result))
            old_package_result = package_client.get_release(
                dependency_result.package,
                dependency_result.old_version,
            )
            if isinstance(old_package_result, PackageReleaseEvidence):
                old_file_python = observed_file_python.get(id(old_package_result))
                artifact_serviceability_candidate_result = (
                    build_artifact_serviceability_impact_candidate(
                        pull_request,
                        dependency_result,
                        old_package_result,
                        package_result,
                    )
                )
                if isinstance(
                    artifact_serviceability_candidate_result,
                    ArtifactServiceabilityImpactCandidate,
                ):
                    artifact_serviceability_impact_result = (
                        evaluate_artifact_serviceability_impact(
                            artifact_serviceability_candidate_result
                        )
                    )

            wheel_candidate = isinstance(
                artifact_serviceability_candidate_result, ArtifactServiceabilityImpactCandidate,
            )
            if ci_coverage_result is not None and (wheel_candidate or proposed_file_python is not None):
                environments = _compose_target_artifact_environments(
                    ci_coverage_result, coverage_inputs, source_contexts,
                )
                if proposed_file_python is not None:
                    environments = _evaluate_declared_python_environments(
                        environments, old_package_result, old_file_python,
                        package_result, proposed_file_python,
                    )
                target_artifact_environment_results = tuple(
                    item for item in environments if wheel_candidate or item.python_compatibility is not None
                )

            # Exact release lookups are independent of GitHub. End the degraded
            # branch there so another GitHub-dependent path cannot erase the report.
            if ci_acquisition_error is None:
                upstream_repository_result = upstream_repository_resolver.resolve(
                    package_result
                )

        if isinstance(upstream_repository_result, UpstreamRepositoryEvidence):
            interval = release_interval_from_dependency_change(dependency_result)
            release_index_result = release_index_client.get_release_index(
                dependency_result.package
            )

            if isinstance(release_index_result, PackageReleaseIndexEvidence):
                crossed_release_result = select_crossed_release_index(
                    interval,
                    upstream_repository_result.repository,
                    release_index_result,
                )

            if isinstance(crossed_release_result, SelectedCrossedReleaseIndex):
                tag_commit_result = _resolve_proposed_version_tag(
                    tag_client,
                    upstream_repository_result.repository,
                    dependency_result.proposed_version,
                )

            if isinstance(tag_commit_result, GitHubTagCommitEvidence):
                changelog_path_result = changelog_client.discover(
                    upstream_repository_result.repository,
                    tag_commit_result.resolved_commit_sha,
                )

            if isinstance(tag_commit_result, GitHubTagCommitEvidence) and isinstance(
                changelog_path_result, DiscoveredChangelogPath
            ):
                changelog_file = repository_client.get_exact_commit_text_file(
                    upstream_repository_result.repository,
                    tag_commit_result.resolved_commit_sha,
                    changelog_path_result.path,
                )
                tagged_changelog_result = build_tagged_changelog_evidence(
                    interval,
                    tag_commit_result,
                    changelog_file,
                )

                assert isinstance(crossed_release_result, SelectedCrossedReleaseIndex)
                if isinstance(tagged_changelog_result, TaggedChangelogEvidence):
                    upstream_interval_result = assemble_upstream_interval_authority(
                        interval,
                        upstream_repository_result.repository,
                        crossed_releases=crossed_release_result.evidence,
                        tagged_changelogs=(tagged_changelog_result,),
                    )
                else:
                    assert isinstance(
                        tagged_changelog_result,
                        UpstreamAuthoritySourceProblem,
                    )
                    upstream_interval_result = assemble_upstream_interval_authority(
                        interval,
                        upstream_repository_result.repository,
                        crossed_releases=crossed_release_result.evidence,
                        source_problems=(tagged_changelog_result,),
                    )

            if upstream_interval_result is not None:
                native_capture.capture_upstream_authority(upstream_interval_result)

            if isinstance(
                upstream_interval_result,
                AuthoritativeUpstreamIntervalEvidence,
            ):
                upstream_support_drop_result = support_drop_evaluator(
                    upstream_interval_result
                )
                native_capture.capture_upstream_claim(
                    upstream_support_drop_result, support_drop_evaluator
                )

                if isinstance(
                    upstream_support_drop_result,
                    GroundedPythonSupportDropClaim,
                ):
                    impact_candidate = build_python_support_drop_impact_candidate(
                        pull_request,
                        dependency_result,
                        upstream_support_drop_result,
                    )
                    python_support_drop_pre_investigation_result = (
                        evaluate_python_support_drop_impact(impact_candidate)
                    )
                    python_support_drop_investigation_selection = (
                        select_python_support_drop_investigation(
                            python_support_drop_pre_investigation_result
                        )
                    )
                    python_support_drop_impact_result = (
                        python_support_drop_pre_investigation_result
                    )
                    native_capture.capture_python_pre(
                        python_support_drop_pre_investigation_result,
                        python_support_drop_investigation_selection,
                    )

                    if python_support_drop_investigation_selection is not None:
                        if (
                            python_support_drop_investigation_selection.repository
                            != pull_request.repository
                            or python_support_drop_investigation_selection.revision
                            != pull_request.head_sha
                        ):
                            raise ValueError(
                                "selected Python-support investigation must preserve the "
                                "exact pull-request repository and head revision."
                            )

                        basis = native_capture.partial_snapshot()
                        workspace_host.publish_native_progress(basis)
                        selection_record = next(
                            record
                            for record in basis.records
                            if record.family == "python_support_selection"
                        )
                        need_id = workspace_host.add_purpose(
                            InvestigationNeed(
                                python_support_drop_investigation_selection.proposition_key,
                                python_support_drop_investigation_selection.detail,
                                python_support_drop_investigation_selection.path,
                            ),
                            native_record_ids=native_material_closure(
                                basis, (selection_record.record_id,)
                            ),
                            method=native_selection_method,
                        )
                        request_id = workspace_host.request_capability(
                            need_id,
                            REPOSITORY_READ_CAPABILITY,
                            python_support_drop_investigation_selection.path,
                        )
                        admission_id = workspace_host.admit_request(request_id)
                        admission = workspace_host.lifecycle_value(admission_id)
                        assert isinstance(admission, RequestAdmission)
                        if admission.outcome == "admitted":
                            observation_id, acquisition = (
                                workspace_host.execute_admission(admission_id)
                            )

                            # The generic host retains the actual provider response first.
                            # This existing native owner receives its full inputs, not a
                            # model's proposal/citation subset or a host interpretation.
                            def reassess_native():
                                nonlocal target_python_result
                                nonlocal target_python_relevance_result
                                nonlocal python_support_drop_impact_result
                                target_python_source = acquisition.value
                                target_python_result = (
                                    interpret_target_python_declaration(
                                        target_python_source
                                    )
                                )
                                native_capture.capture_target(
                                    target_python_source, target_python_result
                                )
                                target_python_relevance_result = (
                                    evaluate_target_python_relevance(
                                        upstream_support_drop_result,
                                        target_python_result,
                                    )
                                )
                                native_capture.capture_relevance(
                                    target_python_relevance_result
                                )
                                python_support_drop_impact_result = (
                                    evaluate_python_support_drop_impact(
                                        impact_candidate,
                                        target_python_relevance_result,
                                    )
                                )
                                native_capture.capture_python_post(
                                    python_support_drop_impact_result, reevaluated=True
                                )
                                boundary = native_capture.partial_snapshot()
                                assessment = next(
                                    record
                                    for record in boundary.records
                                    if record.family == "python_support_post_assessment"
                                )
                                return boundary, assessment.record_id

                            workspace_host.evaluate_native(
                                observation_id,
                                method=native_evaluation_method,
                                evaluate=reassess_native,
                            )
                    if (
                        target_python_relevance_result is not None
                        and python_support_drop_investigation_selection is None
                    ):
                        native_capture.capture_relevance(target_python_relevance_result)
                    if target_python_relevance_result is None:
                        native_capture.capture_python_post(
                            python_support_drop_impact_result, reevaluated=False
                        )
                else:
                    target_python_relevance_result = evaluate_target_python_relevance(
                        upstream_support_drop_result,
                        None,
                    )
                    native_capture.capture_relevance(target_python_relevance_result)

    if selected_workflow_job is not None and selected_workflow is None:
        selected_workflow = SelectedWorkflowObservation(
            selected_workflow_job, pull_request.repository, pull_request.head_sha,
            "dependency_change_unsupported",
        )
    if selected_workflow is not None:
        native_capture.capture_selected_workflow(selected_workflow)
    if ci_acquisition_error is None:
        native_capture.complete()
        workspace_host.publish_native_progress(native_capture.snapshot())
    elif selected_workflow is not None:
        # Publish only actual staged progress; the failed CI branch stays unperformed.
        workspace_host.publish_native_progress(native_capture.partial_snapshot())
    workspace_host.terminate(
        workspace_host.lineage_id,
        "completed" if ci_acquisition_error is None else "failed",
        "Normal procedural completion; investigation adequacy is not established."
        if ci_acquisition_error is None else ci_acquisition_error.detail,
    )
    return PublicPullRequestInvestigation(
        workspace_revision=workspace_host.current,
        pull_request=pull_request,
        changed_files=changed_files,
        dependency_result=dependency_result,
        target_python_result=target_python_result,
        workflow_evidence=workflow_evidence,
        ci_coverage_result=ci_coverage_result,
        ci_acquisition_error=ci_acquisition_error,
        selected_workflow=selected_workflow,
        ci_workflow_inputs=coverage_inputs,
        runtime_dependency_state_result=runtime_dependency_state_result,
        package_result=package_result,
        upstream_repository_result=upstream_repository_result,
        release_index_result=release_index_result,
        crossed_release_result=crossed_release_result,
        tag_commit_result=tag_commit_result,
        changelog_path_result=changelog_path_result,
        tagged_changelog_result=tagged_changelog_result,
        upstream_interval_result=upstream_interval_result,
        upstream_support_drop_result=upstream_support_drop_result,
        target_python_relevance_result=target_python_relevance_result,
        python_support_drop_pre_investigation_result=(
            python_support_drop_pre_investigation_result
        ),
        python_support_drop_investigation_selection=(
            python_support_drop_investigation_selection
        ),
        python_support_drop_impact_result=python_support_drop_impact_result,
        old_package_result=old_package_result,
        artifact_serviceability_candidate_result=(
            artifact_serviceability_candidate_result
        ),
        target_artifact_environment_results=target_artifact_environment_results,
        artifact_serviceability_impact_result=artifact_serviceability_impact_result,
        proposed_file_python=proposed_file_python,
        old_file_python=old_file_python,
    )


def _evaluate_declared_python_environments(
    environments: tuple[DependencySourceArtifactEnvironmentResult, ...],
    old: PackageReleaseResult | None,
    old_rows: FilePythonDeclarations | None,
    proposed: PackageReleaseEvidence,
    proposed_rows: FilePythonDeclarations,
) -> tuple[DependencySourceArtifactEnvironmentResult, ...]:
    """Compare each admitted static scope without assuming a job executed in that environment."""
    results = []
    comparisons: dict[str, DeclaredPythonReleaseCompatibility] = {}
    old_release = old if isinstance(old, PackageReleaseEvidence) else None
    for association in environments:
        target = association.target_environment
        if (
            isinstance(target, TargetArtifactEnvironmentEvidence)
            and target.python_version is not None
            and target.dependency_installation_declaration == "observed"
            and not {"strategy_context_not_interpreted", "container_context_not_interpreted"}.intersection(
                target.limitations
            )
        ):
            line = target.python_version.value
            if line not in comparisons:
                comparisons[line] = DeclaredPythonReleaseCompatibility(
                    line,
                    evaluate_release_python_compatibility(line, old_release, old_rows),
                    evaluate_release_python_compatibility(line, proposed, proposed_rows),
                )
            association = replace(association, python_compatibility=comparisons[line])
        results.append(association)
    return tuple(results)


def _compose_target_artifact_environments(
    ci_coverage_result: DependencyCICoverageResult,
    coverage_inputs: tuple[WorkflowDependencyCoverageInput, ...],
    source_contexts: tuple[DependencySourceContext, ...],
) -> tuple[DependencySourceArtifactEnvironmentResult, ...]:
    """Interpret only CI-supported direct-requirements source/workflow/job relationships."""

    if len(ci_coverage_result.workflows) != len(coverage_inputs):
        raise ValueError(
            "CI workflow results must preserve one-to-one ordering with coverage inputs"
        )

    results: list[DependencySourceArtifactEnvironmentResult] = []
    seen_relationships: set[tuple[str, str, str, str]] = set()

    for workflow_result, workflow_input in zip(
        ci_coverage_result.workflows,
        coverage_inputs,
        strict=True,
    ):
        definition = workflow_input.definition
        if workflow_result.workflow_path != definition.path:
            raise ValueError(
                "CI workflow result path does not match its exact workflow definition"
            )

        for consumption in workflow_result.consumptions:
            if (
                consumption.state != "supported"
                or consumption.mechanism != "direct_requirements"
                or consumption.source_path is None
            ):
                continue
            if (
                consumption.workflow_path != definition.path
                or consumption.workflow_revision != definition.revision
            ):
                raise ValueError(
                    "supported CI consumption does not match exact workflow identity"
                )
            if not consumption.job_key:
                raise ValueError(
                    "supported CI consumption must identify one consuming job"
                )

            matching_contexts = tuple(
                context
                for context in source_contexts
                if isinstance(context, RequirementsFileDependencyContext)
                and context.repository == definition.repository
                and context.source_path == consumption.source_path
                and context.revision == consumption.workflow_revision
                and context.normalized_package == consumption.normalized_package
            )
            if len(matching_contexts) != 1:
                raise ValueError(
                    "supported direct-requirements consumption must map to one exact "
                    "dependency source context"
                )
            source_context = matching_contexts[0]

            relationship = (
                consumption.workflow_revision,
                consumption.workflow_path,
                source_context.source_path,
                consumption.job_key,
            )
            if relationship in seen_relationships:
                continue
            seen_relationships.add(relationship)

            target_result = interpret_target_artifact_environment(
                definition,
                dependency_source_file=source_context.source_path,
                consuming_job_key=consumption.job_key,
            )
            if target_result.job != consumption.job_key:
                raise ValueError("Target result must retain the exact CI consuming job")
            results.append(
                DependencySourceArtifactEnvironmentResult(
                    dependency_source=source_context,
                    target_environment=target_result,
                )
            )

    return tuple(results)


def _resolve_proposed_version_tag(
    client: GitHubTagCommitClient,
    repository: str,
    proposed_version: str,
) -> GitHubTagCommitResult:
    """Resolve one of the two admitted canonical version-tag spellings."""

    direct = client.resolve_tag_to_commit(repository, proposed_version)
    if isinstance(direct, GitHubTagCommitEvidence):
        return direct
    if direct.state != "source_unavailable":
        return direct

    prefixed_tag = f"v{proposed_version}"
    prefixed = client.resolve_tag_to_commit(repository, prefixed_tag)
    if isinstance(prefixed, GitHubTagCommitEvidence):
        return prefixed
    if prefixed.state != "source_unavailable":
        return prefixed

    return GitHubTagCommitProblem(
        state="source_unavailable",
        repository=repository,
        requested_tag=proposed_version,
        detail=(
            "Neither admitted canonical proposed-version tag spelling was available: "
            f"{proposed_version!r} or {prefixed_tag!r}."
        ),
    )


__all__ = (
    "DependencySourceArtifactEnvironmentResult",
    "PublicPullRequestInvestigation",
    "SupportDropEvaluator",
    "investigate_public_pull_request",
)


def investigate_caller_signature_progress(
    repository: str,
    pull_number: int,
    *,
    session: AcquisitionSession,
    workspace_host: InvestigationWorkspaceHost,
    expected_base: str | None = None,
    expected_head: str | None = None,
    selected_ci_job: SelectedCIJob | None = None,
    ci_actions_client: GitHubActionsClient | None = None,
    selected_sample_python_job: SelectedSamplePythonJob | None = None,
    follow_adapter_calls: bool = False,
) -> CheckpointRevision:
    """Run the source profile, optionally acquiring *one* exact CI job observation."""
    repository_client = GitHubRepositoryClient(session=session, reuse_exact_files=follow_adapter_calls)
    with session.stage("native_inputs"):
        inputs = acquire_dependency_inputs(
            repository, pull_number, GitHubPullRequestClient(session=session),
            repository_client,
            expected_base=expected_base, expected_head=expected_head,
        )
    capture = NativeInvestigationCapture()
    capture.start(inputs.identity, inputs.changed_files, inputs.dependency,
                  inputs.source_contexts, description=inputs.description)
    initial = capture.partial_snapshot()
    scope = initial.target.head_sha

    def publish_sources(sources):
        capture.capture_caller_signature_sources(sources)
        workspace_host.publish_native_progress(capture.partial_snapshot())

    def acquire(_request):
        sources = collect_source_progress(inputs, session, publish_sources,
                                          selected_sample_python_job=selected_sample_python_job,
                                          follow_adapter_calls=follow_adapter_calls,
                                          target_files=repository_client if follow_adapter_calls else None)
        return CapabilityResult(
            "problem" if sources.acquisition.state == "failed" else "observed",
            "Source acquisition disposition: " + sources.acquisition.state, sources,
        )

    analysis_input = None
    preliminary_seconds = None

    def analyze(_request):
        if analysis_input is None:
            raise ValueError("No admitted source analysis input.")
        run = (run_source_analysis(analysis_input) if preliminary_seconds is None else
               run_source_analysis(analysis_input, previous_seconds=preliminary_seconds))
        capture.capture_caller_signature_comparison(run)
        workspace_host.publish_native_progress(capture.partial_snapshot())
        return CapabilityResult(
            "observed" if run.state == "completed" else "problem",
            "Source analysis disposition: " + run.state, run,
        )

    acquisition_effects = {"repository_read", "registry_read"}
    if follow_adapter_calls:
        acquisition_effects.add("bounded_static_analysis")
    acquisition = HostCapability(
        "caller_signature_source_acquisition",
        LifecycleMethodIdentity("caller_signature.acquisition",
                                "caller_signature.source_progress.collect_source_progress",
                                "1", None, "caller-signature-source-acquisition/1", None, ()),
        frozenset(acquisition_effects), lambda value: value == scope, acquire,
    )
    analysis = HostCapability(
        "caller_signature_source_analysis",
        LifecycleMethodIdentity("caller_signature.analysis",
                                "caller_signature.worker.run_source_analysis",
                                "1", None, "caller-signature-source-analysis/1", None, ()),
        frozenset({"bounded_static_analysis"}), lambda value: value == scope, analyze,
    )
    selected_ci = None
    if selected_ci_job is not None:
        if ci_actions_client is None:
            raise ValueError("Selected CI diagnostic requires a distinct configured CI client.")

        def acquire_ci(_request):
            assert isinstance(inputs.dependency, DependencyVersionChange)
            observation = acquire_selected_ci_diagnostic(
                inputs.identity, inputs.dependency, selected_ci_job, ci_actions_client
            )
            capture.capture_ci_job_log(observation)
            workspace_host.publish_native_progress(capture.partial_snapshot())
            return CapabilityResult(
                "problem" if observation.state == "unavailable" else "observed",
                "Exact selected CI log: " + observation.state, observation,
            )

        selected_ci = HostCapability(
            "selected_ci_job_diagnostic",
            LifecycleMethodIdentity(
                "ci.job_log_diagnostic",
                "ci.job_log_diagnostic.acquire_selected_ci_diagnostic",
                "1", None, "selected-ci-job-diagnostic/1", None, (),
            ),
            frozenset({"repository_read"}), lambda value: value == scope,
            acquire_ci,
        )

    capabilities = (acquisition, analysis) + ((selected_ci,) if selected_ci else ())
    workspace_host.bind_native_callers(
        authority=ExecutionAuthority(
            initial.target, frozenset(cap.name for cap in capabilities),
            frozenset().union(*(cap.effects for cap in capabilities)),
        ),
        capabilities=capabilities,
        methods=(),
    )
    workspace_host.initialize(initial)

    def execute(capability, family, discriminator):
        current = workspace_host.current
        assert current is not None
        boundary = current.boundary
        record = next(record for record in boundary.records if record.family == family)
        purpose = workspace_host.add_purpose(
            InvestigationNeed(capability.name, discriminator, scope),
            native_record_ids=native_material_closure(boundary, (record.record_id,)),
        )
        request = workspace_host.request_capability(purpose, capability.name, scope)
        admission = workspace_host.admit_request(request)
        return workspace_host.execute_admission(admission)[1]

    if isinstance(inputs.dependency, DependencyVersionChange):
        result = execute(acquisition, "investigation_inputs", "Acquire exact retained source material.")
        sources = result.value
        assert isinstance(sources, CallerSignatureSources)
        if sources.acquisition.state != "failed":
            analysis_input = sources.analysis_input()
            if sources.adapter_calls is not None and sources.adapter_calls.preliminary_elapsed is not None:
                preliminary_seconds = sources.adapter_calls.preliminary_elapsed.seconds
            if analysis_input is not None:
                execute(analysis, "caller_signature_sources", "Analyze the published source material.")
        if selected_ci is not None:
            execute(selected_ci, "investigation_inputs", "Acquire one exact failed CI job log.")
    revision = workspace_host.current
    assert revision is not None
    return revision
