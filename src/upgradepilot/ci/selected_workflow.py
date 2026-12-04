"""One explicitly selected exact-head workflow declaration, outside runtime CI inference.

Only a direct literal requirements-file install in one static job is admitted.
The shared shell and dependency parsers own declaration recognition; no command is run.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime

from ..dependency.change import DependencyVersionChange
from ..dependency.direct_install import observe_direct_installation_declaration
from ..dependency.environment import DependencySourceContext, RequirementsFileDependencyContext
from ..dependency.package_manager_operation import (
    PackageManagerOperationDeclaration, parse_package_manager_operations,
)
from ..github.api import GitHubAcquisitionError, GitHubResponseError
from ..github.pull_request import PullRequestIdentity
from ..github.repository import GitHubRepositoryClient, RepositoryTextFile
from ..github.workflow_command_analysis import analyze_run_step_commands
from ..github.workflow_definition import (
    RunStepDefinition, SelectedWorkflowJob, StepProblem, StepsJobDefinition,
    WorkflowDefinition, parse_workflow_definition,
)

WORKFLOW_TEXT_LIMIT = 128 * 1024

# This delivery admits an intentionally small argument shape. Unknown options
# can consume a following token, so the shared observer's literal -r match
# alone is not enough to distinguish a requirement option from another operand.
_LITERAL_INSTALL_SWITCHES = frozenset({
    "--disable-pip-version-check", "--no-warn-script-location", "--no-cache-dir",
    "--no-input", "--require-hashes", "--no-deps", "--upgrade", "-U",
    "--quiet", "-q", "--verbose", "-v",
})


def _unambiguous_requirements_operation(operation: PackageManagerOperationDeclaration) -> bool:
    """Admit one requirements operand and known valueless switches; not full pip grammar."""
    if operation.manager_global_arguments:
        return False
    if any(atom.state != "literal" or atom.literal_value is None
           for atom in operation.operation_arguments):
        return False
    arguments = iter(atom.literal_value for atom in operation.operation_arguments)
    count = 0
    for token in arguments:
        if token in _LITERAL_INSTALL_SWITCHES:
            continue
        if token in {"-r", "--requirement"}:
            value = next(arguments, None)
        elif token.startswith(("-r=", "--requirement=")):
            value = token.split("=", 1)[1]
        else:
            return False
        if not value or value.startswith("-"):
            return False
        count += 1
    return count == 1


@dataclass(frozen=True, slots=True)
class DeclaredInstall:
    source_path: str
    step_index: int
    run_line: int
    command_order: int
    command_start_row: int
    command_end_row: int
    command: str
    working_directory: str


@dataclass(frozen=True, slots=True)
class SelectedWorkflowObservation:
    selection: SelectedWorkflowJob
    repository: str
    revision: str
    reason: str
    workflow: RepositoryTextFile | None = None
    retrieved_at: str | None = None
    declaration: DeclaredInstall | None = None


def inspect_selected_workflow(
    selection: SelectedWorkflowJob,
    identity: PullRequestIdentity,
    dependency: DependencyVersionChange,
    source_contexts: tuple[DependencySourceContext, ...],
    repository_client: GitHubRepositoryClient,
) -> SelectedWorkflowObservation:
    """Read at most one file; never treat a selected source as an executed workflow."""
    result = SelectedWorkflowObservation(
        selection, identity.repository, identity.head_sha, "dependency_source_unsupported",
    )
    if len(source_contexts) != 1:
        return replace(result, reason="ambiguous_dependency_source")
    context = source_contexts[0]
    if (not isinstance(context, RequirementsFileDependencyContext)
            or (context.repository, context.revision, context.normalized_package)
            != (identity.repository, identity.head_sha, dependency.normalized_package)):
        return result

    try:
        source = repository_client.get_exact_head_text_file(identity, selection.workflow_path)
    except GitHubAcquisitionError as error:
        return replace(result, reason=error.reason)
    except GitHubResponseError:
        return replace(result, reason="malformed_workflow_response")
    if (source.repository, source.path, source.revision) != (
        identity.repository, selection.workflow_path, identity.head_sha,
    ):
        return replace(result, reason="workflow_identity_mismatch")
    if not isinstance(source, RepositoryTextFile):
        return replace(result, reason=source.reason)
    if len(source.content.encode("utf-8")) > WORKFLOW_TEXT_LIMIT:
        return replace(result, reason="workflow_retention_limit")
    result = replace(result, workflow=source, retrieved_at=datetime.now(UTC).isoformat())

    definition = parse_workflow_definition(source)
    if not isinstance(definition, WorkflowDefinition):
        return replace(result, reason="workflow_definition_unreadable")
    jobs = tuple(job for job in definition.jobs if job.key == selection.job)
    if len(jobs) != 1 or not isinstance(jobs[0], StepsJobDefinition):
        return replace(result, reason="selected_job_unestablished")
    job = jobs[0]
    if job.strategy is not None or any(isinstance(step, StepProblem) for step in job.steps):
        return replace(result, reason="selected_job_structure_unresolved")

    declarations = []
    unresolved = False
    for step in job.steps:
        if not isinstance(step, RunStepDefinition):
            continue
        analysis = analyze_run_step_commands(definition, job, step)
        operations = parse_package_manager_operations(analysis)
        if analysis.state != "analyzable":
            unresolved = True
            continue
        # The existing observer returns the first matching operation. Supply each
        # operation individually so distinct declarations cannot silently collapse.
        for operation in operations:
            observation = observe_direct_installation_declaration(
                step, dependency_source_path=context.source_path,
                command_analysis=analysis, package_operations=(operation,),
                workflow_defaults=definition.run_defaults, job_defaults=job.run_defaults,
            )
            if observation.state == "unresolved":
                unresolved = True
            if observation.state != "observed" or observation.command_location is None:
                continue
            if not isinstance(operation, PackageManagerOperationDeclaration) or not _unambiguous_requirements_operation(operation):
                unresolved = True
                continue
            location = observation.command_location
            occurrences = tuple(
                item for item in analysis.command_occurrences
                if item.source_order == location.source_order and item.source_span == location.source_span
            )
            if len(occurrences) != 1:
                unresolved = True
                continue
            declarations.append(DeclaredInstall(
                context.source_path, step.source_index, step.command.span.start_line,
                location.source_order, location.source_span.start_line,
                location.source_span.end_line, occurrences[0].raw_source,
                observation.working_directory.path or ".",
            ))
    if len(declarations) > 1:
        return replace(result, reason="multiple_install_declarations")
    if unresolved:
        return replace(result, reason="install_declaration_unresolved")
    if not declarations:
        return replace(result, reason="install_declaration_not_observed")
    return replace(result, reason="direct_requirements_install_declared", declaration=declarations[0])
