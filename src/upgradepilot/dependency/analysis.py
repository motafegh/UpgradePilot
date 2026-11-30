"""Coordinate PR-wide dependency evidence across admitted source formats.

This is the integration boundary between complete GitHub changed-file records and the
format-independent ``DependencyVersionChange`` consumed downstream. Source discovery,
source-specific extraction, and PR-wide comparison remain explicit so unsupported or
ambiguous evidence stops rather than being guessed.

The analysis result also preserves dependency-owned source context for later environment
selection/consumption reasoning. That context is still source evidence: it does not claim
that a workflow selected, executed, or successfully formed an environment.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..github.pull_request import ChangedFile, PullRequestIdentity
from ..github.repository import GitHubRepositoryClient, RepositoryTextFile
from ..repository_path import repository_relative_parts
from .change import (
    DependencyChangeExtractionResult,
    DependencyChangeProblem,
    DependencyChangeSourceEvidence,
    DependencyVersionChange,
    ExtractedDependencyVersionChange,
    compare_extracted_dependency_changes,
)
from .environment import (
    ConstraintsFileDependencyContext,
    DependencySourceContext,
    PyprojectOptionalExtraDependencyContext,
    RequirementsFileDependencyContext,
    UvLockDependencyContext,
)
from .pyproject import (
    ExtractedPyprojectOptionalExtraChange,
    PyprojectOptionalExtraNoChange,
    extract_pyproject_optional_extra_change,
    is_modified_pyproject_file,
)
from .requirements import (
    extract_exact_requirement_changes,
    is_admitted_requirements_file,
    is_exact_requirement_file,
)
from .uv_lock import extract_uv_lock_changes, is_modified_uv_lock_file


@dataclass(frozen=True, slots=True)
class DependencyChangeAnalysis:
    """Trusted dependency identity plus dependency-owned exact source contexts.

    ``source_contexts`` is the source of truth for downstream dependency-environment and
    direct-requirements CI reasoning. Each typed context preserves its own source semantics;
    no single-path compatibility projection is needed by the current coverage route.
    ``head_uv_lock`` optionally hands one already observed file to CI preparation.
    """

    dependency: DependencyVersionChange
    source_contexts: tuple[DependencySourceContext, ...]
    head_uv_lock: RepositoryTextFile | None = None


type DependencyChangeAnalysisResult = DependencyChangeAnalysis | DependencyChangeProblem


def is_uv_lock_file(changed_file: ChangedFile) -> bool:
    """Return whether a changed-file path names exact lowercase ``uv.lock``."""

    parts = repository_relative_parts(changed_file.filename)
    return parts is not None and parts[-1] == "uv.lock"


def is_pyproject_file(changed_file: ChangedFile) -> bool:
    """Return whether a changed-file path names exact lowercase ``pyproject.toml``."""

    parts = repository_relative_parts(changed_file.filename)
    return parts is not None and parts[-1] == "pyproject.toml"


def analyze_dependency_change(
    identity: PullRequestIdentity,
    changed_files: Sequence[ChangedFile],
    repository_client: GitHubRepositoryClient,
    *,
    retain_head_uv_lock: bool = False,
) -> DependencyChangeAnalysisResult:
    """Establish at most one trusted dependency transition across the whole PR."""

    extraction_results: list[DependencyChangeExtractionResult] = []
    pyproject_changes: dict[
        DependencyChangeSourceEvidence, ExtractedPyprojectOptionalExtraChange
    ] = {}
    head_uv_lock: RepositoryTextFile | None = None

    for changed_file in changed_files:
        if is_exact_requirement_file(changed_file.filename):
            extraction_results.append(extract_exact_requirement_changes(changed_file))
            continue

        if is_pyproject_file(changed_file):
            if not is_modified_pyproject_file(changed_file):
                extraction_results.append(
                    DependencyChangeProblem(
                        reason="unsupported_dependency_file_status",
                        detail=(
                            f"The pyproject.toml file status was {changed_file.status!r}; "
                            "the first optional-extra rule supports only an in-place "
                            "modified file."
                        ),
                    )
                )
                continue

            base_file = repository_client.get_pull_request_base_file(
                identity,
                changed_file.filename,
            )
            head_file = repository_client.get_pull_request_head_file(
                identity,
                changed_file.filename,
            )
            pyproject_result = extract_pyproject_optional_extra_change(
                base_file,
                head_file,
            )
            if isinstance(pyproject_result, ExtractedPyprojectOptionalExtraChange):
                extraction_results.append(pyproject_result.change)
                pyproject_changes[pyproject_result.change.source_evidence] = (
                    pyproject_result
                )
            elif isinstance(pyproject_result, PyprojectOptionalExtraNoChange):
                # pyproject.toml is a broad project file. An unrelated metadata edit is
                # neutral to dependency analysis and must not block another admitted
                # dependency source in the same PR.
                pass
            else:
                extraction_results.append(pyproject_result)
            continue

        if not is_uv_lock_file(changed_file):
            continue

        if not is_modified_uv_lock_file(changed_file):
            extraction_results.append(
                DependencyChangeProblem(
                    reason="unsupported_dependency_file_status",
                    detail=(
                        f"The uv.lock file status was {changed_file.status!r}; the "
                        "first structured-lockfile rule supports only an in-place "
                        "modified file."
                    ),
                )
            )
            continue

        base_file = repository_client.get_pull_request_base_file(
            identity,
            changed_file.filename,
        )
        head_file = repository_client.get_pull_request_head_file(
            identity,
            changed_file.filename,
        )
        extracted = extract_uv_lock_changes(base_file, head_file)
        extraction_results.append(extracted)
        if (
            retain_head_uv_lock
            and head_uv_lock is None
            and isinstance(extracted, ExtractedDependencyVersionChange)
        ):
            assert isinstance(head_file, RepositoryTextFile)
            # One successful head file is sufficient to reuse evidence without
            # retaining every lockfile read during PR-wide change analysis.
            head_uv_lock = head_file

    comparison = compare_extracted_dependency_changes(extraction_results)
    if isinstance(comparison, DependencyChangeProblem):
        return comparison

    return DependencyChangeAnalysis(
        dependency=comparison,
        source_contexts=_source_contexts(
            identity,
            comparison,
            pyproject_changes=pyproject_changes,
        ),
        head_uv_lock=head_uv_lock,
    )


def _source_contexts(
    identity: PullRequestIdentity,
    dependency: DependencyVersionChange,
    *,
    pyproject_changes: dict[
        DependencyChangeSourceEvidence, ExtractedPyprojectOptionalExtraChange
    ],
) -> tuple[DependencySourceContext, ...]:
    """Translate trusted change provenance into source-scoped dependency contexts.

    Only source facts already established by extraction are translated here. In
    particular, an optional-extra name comes from exact pyproject evidence, not workflow
    text; a uv-lock context does not invent a project group/extra; and a constraints file
    does not become a directly installable requirements environment.
    """

    contexts: list[DependencySourceContext] = []
    for evidence in dependency.source_evidence:
        common = {
            "repository": identity.repository,
            "revision": identity.head_sha,
            "normalized_package": dependency.normalized_package,
            "source_evidence": evidence,
        }

        if evidence.file_format == "uv_lock":
            contexts.append(UvLockDependencyContext(**common))
            continue

        if evidence.file_format == "pyproject_optional_extra":
            extracted = pyproject_changes.get(evidence)
            if extracted is None:
                raise RuntimeError(
                    "trusted pyproject optional-extra evidence lost its source scope"
                )
            contexts.append(
                PyprojectOptionalExtraDependencyContext(
                    extra=extracted.extra,
                    requirement_marker=extracted.requirement_marker,
                    requirement_extras=extracted.requirement_extras,
                    **common,
                )
            )
            continue

        if is_admitted_requirements_file(evidence.path):
            contexts.append(RequirementsFileDependencyContext(**common))
        else:
            contexts.append(ConstraintsFileDependencyContext(**common))

    return tuple(contexts)


__all__ = (
    "DependencyChangeAnalysis",
    "DependencyChangeAnalysisResult",
    "analyze_dependency_change",
    "is_pyproject_file",
    "is_uv_lock_file",
)
