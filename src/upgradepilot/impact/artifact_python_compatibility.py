"""Evaluate published file constraints against a declared stable Python line.

The ordinary investigation supplies the exact workflow scope and release observation.
These results describe publication metadata, independently of wheel tags and execution.
"""

from dataclasses import dataclass
from typing import Literal

from ..pypi.release import (
    MAX_FILE_PYTHON_DECLARATIONS,
    MAX_REQUIRES_PYTHON_TEXT,
    PackageReleaseEvidence,
    PublishedFileRequiresPython,
)
from ..target.python_specifier import (
    PythonLineSpecifierProblem,
    evaluate_python_line_specifier,
)


type FilePythonDeclarations = tuple[PublishedFileRequiresPython, ...]
type ReleasePythonCompatibilityState = Literal["overlaps", "excludes", "unresolved"]
type PythonCompatibilityTransitionState = Literal[
    "new_exclusion", "both_excluded", "proposed_excluded", "overlaps", "unresolved",
]


@dataclass(frozen=True, slots=True)
class ReleasePythonCompatibility:
    state: ReleasePythonCompatibilityState
    file_count: int | None
    overlapping_files: int
    excluding_files: int
    unresolved_files: int | None
    source_distribution_count: int | None
    limitations: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class DeclaredPythonReleaseCompatibility:
    python_line: str
    old: ReleasePythonCompatibility
    proposed: ReleasePythonCompatibility

    @property
    def state(self) -> PythonCompatibilityTransitionState:
        if self.proposed.state != "excludes":
            return self.proposed.state
        if self.old.state == "overlaps":
            return "new_exclusion"
        if self.old.state == "excludes":
            return "both_excluded"
        return "proposed_excluded"


def evaluate_release_python_compatibility(
    python_line: str,
    release: PackageReleaseEvidence | None,
    declarations: FilePythonDeclarations | None,
) -> ReleasePythonCompatibility:
    """Require exact inventory coverage before interpreting its per-file declarations."""
    if release is None:
        return _unresolved(None, None, "Exact release inventory unavailable.")

    files = release.distribution_files
    source_count = sum(file.package_type == "sdist" for file in files)
    if not files:
        return _unresolved(0, 0, "The exact release lists no published files.")
    if len(files) > MAX_FILE_PYTHON_DECLARATIONS:
        return _unresolved(len(files), source_count, "Published file inventory exceeds the observation limit.")
    if declarations is None:
        return _unresolved(len(files), source_count, "File Requires-Python observations unavailable.")

    inventory = {(file.filename, file.sha256) for file in files}
    observed = {(row.filename, row.sha256) for row in declarations}
    if len(inventory) != len(files) or len(observed) != len(declarations) or observed != inventory:
        return _unresolved(len(files), source_count, "Observed files do not uniquely match the exact inventory.")
    if any(file.package_type not in {"bdist_wheel", "sdist"} for file in files):
        return _unresolved(len(files), source_count, "The inventory contains an unsupported artifact type.")

    # Repeated constraints are common. Evaluate each distinct constraint once per line.
    constraints: dict[str | None, tuple[ReleasePythonCompatibilityState, str | None]] = {}
    overlapping = excluding = 0
    limitations: set[str] = set()
    for row in declarations:
        if row.requires_python not in constraints:
            constraints[row.requires_python] = _evaluate_constraint(python_line, row.requires_python)
        state, limitation = constraints[row.requires_python]
        overlapping += state == "overlaps"
        excluding += state == "excludes"
        if limitation is not None:
            limitations.add(limitation)

    state = "overlaps" if overlapping else "excludes" if excluding == len(files) else "unresolved"
    return ReleasePythonCompatibility(
        state, len(files), overlapping, excluding, len(files) - overlapping - excluding,
        source_count, tuple(sorted(limitations)),
    )


def _evaluate_constraint(
    python_line: str, constraint: str | None,
) -> tuple[ReleasePythonCompatibilityState, str | None]:
    # Yank status does not remove a file from this publication-wide comparison.
    if not constraint or len(constraint) > MAX_REQUIRES_PYTHON_TEXT:
        return "unresolved", "Some file constraints were missing or unadmitted."
    result = evaluate_python_line_specifier(python_line, constraint)
    if isinstance(result, PythonLineSpecifierProblem):
        return "unresolved", result.state
    return ("overlaps" if result.contains_stable_release else "excludes"), None


def _unresolved(file_count: int | None, source_count: int | None, reason: str) -> ReleasePythonCompatibility:
    return ReleasePythonCompatibility("unresolved", file_count, 0, 0, file_count, source_count, (reason,))
