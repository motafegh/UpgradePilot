"""Shared dependency/CI preparation for normal investigation and bounded consumers.

``acquire_dependency_inputs`` validates the provider's complete PR change set before the
existing dependency owner runs. ``prepare_ci_evidence`` supplies actual workflow inputs to
the CI owners once. No upstream interpretation, model, synthesis or target execution occurs.
Provider failure propagates with any completed attempt observations so the ordinary
investigation can preserve them when it delivers a partial report.
"""

from __future__ import annotations

import posixpath
from dataclasses import dataclass

from .ci.dependency_exercise import (
    DependencyCICoverageResult,
    WorkflowDependencyCoverageInput,
    evaluate_dependency_ci_coverage,
)
from .ci.dependency_state import (
    RuntimeDependencyStateResult,
    evaluate_runtime_dependency_state,
)
from .ci.workflow_commands import WorkflowProjectEnvironmentSource
from .dependency.analysis import DependencyChangeAnalysis, analyze_dependency_change
from .dependency.change import DependencyChangeProblem, DependencyVersionChange
from .dependency.environment import (
    DependencySourceContext,
    PyprojectDependencyGroupContext,
    PyprojectOptionalExtraDependencyContext,
    UvLockDependencyContext,
)
from .github.actions import GitHubActionsClient, WorkflowJob, WorkflowRun
from .github.api import GitHubAcquisitionError
from .github.pull_request import (
    ChangedFile,
    GitHubPullRequestClient,
    PullRequestIdentity,
    PullRequestDescriptionObservation,
)
from .github.repository import GitHubRepositoryClient, RepositoryTextFile
from .github.workflow_specialization import prepare_matrix_workflow_job_instances


@dataclass(frozen=True, slots=True)
class AcquiredDependencyInputs:
    identity: PullRequestIdentity
    changed_files: tuple[ChangedFile, ...]
    dependency: DependencyVersionChange | DependencyChangeProblem
    source_contexts: tuple[DependencySourceContext, ...]
    description: PullRequestDescriptionObservation
    head_uv_lock: RepositoryTextFile | None = None


@dataclass(frozen=True, slots=True)
class PreparedCIEvidence:
    workflow_evidence: tuple[tuple[WorkflowRun, tuple[WorkflowJob, ...]], ...]
    inputs: tuple[WorkflowDependencyCoverageInput, ...]
    coverage: DependencyCICoverageResult
    runtime: RuntimeDependencyStateResult


class CIAcquisitionError(GitHubAcquisitionError):
    """CI acquisition stopped. Only fully acquired attempt job sets are observable."""

    def __init__(
        self,
        error: GitHubAcquisitionError,
        operation: str,
        run: WorkflowRun | None,
        observed_attempts: tuple[tuple[WorkflowRun, tuple[WorkflowJob, ...]], ...],
        observed_definitions: tuple[RepositoryTextFile, ...],
    ) -> None:
        super().__init__(
            str(error), reason=error.reason, status_code=error.status_code,
            redirect_location=error.redirect_location,
        )
        self.operation = operation
        self.run = run
        self.observed_attempts = observed_attempts
        self.observed_definitions = observed_definitions

    @property
    def detail(self) -> str:
        scope = f" for run {self.run.run_id}, attempt {self.run.run_attempt}" if self.run else ""
        status = f", HTTP {self.status_code}" if self.status_code is not None else ""
        return f"GitHub CI acquisition stopped while {self.operation}{scope} ({self.reason}{status})."


class PullRequestRevisionMismatch(ValueError):
    """The first PR observation disagrees with a requested immutable revision."""

    # Preserve the existing source-profile delivery reason.
    reason = "ValueError"


def acquire_dependency_inputs(
    repository: str,
    pull_number: int,
    pull_client: GitHubPullRequestClient,
    repository_client: GitHubRepositoryClient,
    *,
    expected_base: str | None = None,
    expected_head: str | None = None,
    retain_head_uv_lock: bool = False,
) -> AcquiredDependencyInputs:
    observation = pull_client.get_pull_request_observation(repository, pull_number)
    identity = observation.identity
    if (expected_base is not None and identity.base_sha != expected_base) or (
        expected_head is not None and identity.head_sha != expected_head
    ):
        raise PullRequestRevisionMismatch("Pull request differs from the frozen base/head.")
    changed = pull_client.get_changed_files(identity)
    analysis = analyze_dependency_change(
        identity, changed, repository_client, retain_head_uv_lock=retain_head_uv_lock,
    )
    if isinstance(analysis, DependencyChangeAnalysis):
        return AcquiredDependencyInputs(
            identity, changed, analysis.dependency, analysis.source_contexts,
            observation.description, head_uv_lock=analysis.head_uv_lock,
        )
    return AcquiredDependencyInputs(identity, changed, analysis, (), observation.description)


def prepare_ci_evidence(
    inputs: AcquiredDependencyInputs,
    actions_client: GitHubActionsClient,
    repository_client: GitHubRepositoryClient,
) -> PreparedCIEvidence:
    if not isinstance(inputs.dependency, DependencyVersionChange):
        raise TypeError(
            "CI preparation requires an established native dependency transition."
        )
    identity = inputs.identity
    evidence = []
    definitions = []
    run = None
    operation = "listing workflow runs"
    try:
        runs = actions_client.get_exact_head_workflow_runs(identity)
        operation = "listing workflow jobs"
        for run in runs:
            evidence.append((run, actions_client.get_workflow_jobs(identity, run)))
        run = None
        operation = "reading CI project files"
        sources = (
            _acquire_project_environment_sources(
                identity, inputs.source_contexts, repository_client, inputs.head_uv_lock,
            )
            if evidence
            else ()
        )
        operation = "reading a workflow definition"
        workflows = []
        for run, jobs in evidence:
            definition = repository_client.get_exact_head_workflow_file(identity, run)
            prepared = None
            if isinstance(definition, RepositoryTextFile) and definition.revision == run.head_sha:
                definitions.append(definition)
                prepared = prepare_matrix_workflow_job_instances(definition)
            workflows.append(WorkflowDependencyCoverageInput(
                run, jobs, definition, sources, prepared=prepared,
            ))
    except GitHubAcquisitionError as error:
        raise CIAcquisitionError(error, operation, run, tuple(evidence), tuple(definitions)) from error
    workflow_inputs = tuple(workflows)
    coverage = evaluate_dependency_ci_coverage(
        inputs.dependency, workflow_inputs, source_contexts=inputs.source_contexts
    )
    runtime = evaluate_runtime_dependency_state(
        inputs.dependency,
        workflow_inputs,
        coverage,
        source_contexts=inputs.source_contexts,
    )
    return PreparedCIEvidence(tuple(evidence), workflow_inputs, coverage, runtime)


def _acquire_project_environment_sources(
    identity: PullRequestIdentity,
    source_contexts: tuple[DependencySourceContext, ...],
    repository_client: GitHubRepositoryClient,
    head_uv_lock: RepositoryTextFile | None,
) -> tuple[WorkflowProjectEnvironmentSource, ...]:
    """Acquire exact files needed to derive project-selection consumption in CI."""

    sources: list[WorkflowProjectEnvironmentSource] = []
    for context in source_contexts:
        if isinstance(context, UvLockDependencyContext):
            lock_root = posixpath.dirname(context.source_path)
            project_path = (
                f"{lock_root}/pyproject.toml" if lock_root else "pyproject.toml"
            )
            project_file = repository_client.get_exact_head_text_file(identity, project_path)
            if head_uv_lock is not None and (
                head_uv_lock.repository, head_uv_lock.revision, head_uv_lock.path
            ) == (identity.repository, identity.head_sha, context.source_path):
                lock_file = head_uv_lock
            else:
                lock_file = repository_client.get_exact_head_text_file(
                    identity, context.source_path,
                )
            sources.append(
                WorkflowProjectEnvironmentSource(
                    context=context,
                    project_file=project_file,
                    lock_file=lock_file,
                )
            )
            continue

        if isinstance(
            context,
            (PyprojectOptionalExtraDependencyContext, PyprojectDependencyGroupContext),
        ):
            sources.append(
                WorkflowProjectEnvironmentSource(
                    context=context,
                    project_file=repository_client.get_exact_head_text_file(
                        identity,
                        context.source_path,
                    ),
                )
            )

    return tuple(sources)
