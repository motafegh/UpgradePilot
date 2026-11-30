"""Establish bounded lock-backed reachability from explicitly selected uv roots.

R4 narrows the former selected-environment membership proposition to the fact the
implementation can actually prove:

    changed package from exact uv.lock
    + admitted explicit uv selector/scope
    + admitted exact lock structure
    -> is the changed package reachable from one selected lock root?

This module deliberately does not claim complete uv environment formation, lock
currentness, resolver satisfiability, command execution, installation success, runtime
version observation, direct package exercise, or behavioral compatibility.

``environment_selection.py`` owns the static uv selector and bounded package scope.
``uv_lock_structure.py`` owns shared external uv.lock structural admission. This module owns
the reachability-specific projection of the admitted lock records as well as the public R4
proposition. It remains distinct from the shared structural parser so transition comparison
and selected-root reachability do not duplicate external lock-format admission.

A positive result is existential: one unconditional selected-root witness is enough.
For a named group in workspace-wide sync, the exact root manifest and lock can also
establish a witness through a declared member. A missing workspace-wide witness
remains ``unresolved``. Only the bound-project scope can exhaust its represented roots
and return ``not_established``.

R4 also preserves a diagnostic conditional candidate when a deterministic structural path
to the changed package exists but one or more marker/resolution conditions are unevaluated.
That diagnostic never promotes the state beyond ``unresolved`` and does not claim the
conditions are mutually satisfiable.
"""

from __future__ import annotations

import posixpath
import re
import tomllib
from collections import defaultdict, deque
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Literal

from packaging.utils import canonicalize_name

from ..github.repository import (
    RepositoryFileEvidence,
    RepositoryTextFile,
    UnavailableRepositoryFile,
)
from ..package_identity import normalize_package_name
from ..repository_path import repository_relative_parts
from .environment import UvLockDependencyContext
from .environment_selection import (
    AllDependencyGroupsSelector,
    AllOptionalExtrasSelector,
    DependencyGroupSelector,
    OptionalExtraSelector,
    ProjectEnvironmentSelectionDeclaration,
    ProjectEnvironmentSelector,
)
from .uv_lock_structure import (
    UvLockPackageRecord,
    UvLockStructure,
    UvLockStructureProblem,
    parse_uv_lock_structure,
)


type UvSelectedRootReachabilityState = Literal[
    "reachable",
    "not_established",
    "unresolved",
]
type UvReachabilityKind = Literal["direct", "transitive"]

_MAX_VISITED_STATES = 10_000
_MAX_PATH_DEPTH = 100
_DISTRIBUTION_NAME_PATTERN = re.compile(
    r"^[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?$"
)


@dataclass(frozen=True, slots=True)
class _ReachabilityEdge:
    """One admitted lock dependency edge projected for bounded reachability."""

    package: str
    normalized_package: str
    version: str | None
    source: object | None
    marker: str | None
    extras: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _ReachabilityPackage:
    """Reachability fields projected from one shared admitted package record."""

    record: UvLockPackageRecord
    resolution_markers: tuple[str, ...]
    dependencies: tuple[_ReachabilityEdge, ...]
    optional_dependencies: Mapping[str, tuple[_ReachabilityEdge, ...]]
    dev_dependencies: Mapping[str, tuple[_ReachabilityEdge, ...]]

    @property
    def index(self) -> int:
        return self.record.index

    @property
    def normalized_package(self) -> str:
        return self.record.normalized_package


@dataclass(frozen=True, slots=True)
class _ReachabilityLock:
    by_name: Mapping[str, tuple[_ReachabilityPackage, ...]]
    local_packages_by_path: Mapping[str, tuple[_ReachabilityPackage, ...]]
    workspace_members: frozenset[str] | None


@dataclass(frozen=True, slots=True)
class UvSelectedRootReachability:
    """Static exact-lock evidence for one explicit selected-root reachability proposition.

    ``reachable`` means at least one admitted selected root has one unconditional,
    deterministically resolved lock-backed path to the changed package.

    ``not_established`` means the complete root domain represented by this bounded result
    was traversed without a witness. It is not a repository-wide, runtime, or complete
    command-environment absence claim.

    ``unresolved`` means the available evidence cannot safely establish either result,
    for example because of marker/fork ambiguity, resource bounds, unsupported binding,
    or an unexhausted all-workspace package scope.

    ``conditional_candidate_path`` is diagnostic only. When populated, it records one
    deterministic structural path that reaches the changed package after traversing
    unevaluated marker/resolution conditions. ``unresolved_conditions`` records those raw
    blockers. The collection does not assert conjunction, satisfiability, or target-specific
    applicability, and therefore never upgrades an ``unresolved`` result to ``reachable``.
    """

    state: UvSelectedRootReachabilityState
    reason: str
    detail: str
    normalized_package: str
    project_root: str | None
    lock_file_path: str
    selectors: tuple[ProjectEnvironmentSelector, ...]
    reachability_kind: UvReachabilityKind | None = None
    witness_root: str | None = None
    witness_path: tuple[str, ...] = ()
    conditional_candidate_root: str | None = None
    conditional_candidate_path: tuple[str, ...] = ()
    unresolved_conditions: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class _ReachabilityTraversalState:
    package: _ReachabilityPackage
    activated_extras: tuple[str, ...]
    path: tuple[str, ...]
    root: str
    unresolved_conditions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _ConditionalCandidate:
    root: str
    path: tuple[str, ...]
    unresolved_conditions: tuple[str, ...]


@dataclass(slots=True)
class _TraversalBudget:
    """Share visits across the bound project and every attempted member."""

    remaining_visits: int


# ---------------------------------------------------------------------------
# Reachability-specific projection of admitted lock records
# ---------------------------------------------------------------------------


def _build_reachability_lock(structure: UvLockStructure) -> _ReachabilityLock | str:
    """Project graph/root fields from already admitted package records.

    Package name/version/source admission is intentionally absent here: the shared structural
    owner has already established those facts. This stage validates only fields whose meaning is
    needed by explicit-root reachability.
    """

    by_name: dict[str, list[_ReachabilityPackage]] = defaultdict(list)
    local_packages_by_path: dict[str, list[_ReachabilityPackage]] = defaultdict(list)
    for record in structure.packages:
        parsed = _parse_reachability_package(record)
        if isinstance(parsed, str):
            return parsed
        by_name[record.normalized_package].append(parsed)
        path = _workspace_source_path(record.source)
        if path is not None:
            local_packages_by_path[path].append(parsed)

    return _ReachabilityLock(
        by_name={name: tuple(records) for name, records in by_name.items()},
        local_packages_by_path={
            path: tuple(records) for path, records in local_packages_by_path.items()
        },
        workspace_members=structure.workspace_members,
    )


def _parse_reachability_package(record: UvLockPackageRecord) -> _ReachabilityPackage | str:
    raw = record.record_data
    owner = f"package {record.package!r}"

    resolution_markers = _parse_resolution_markers(
        raw.get("resolution-markers", []),
        owner=owner,
    )
    if isinstance(resolution_markers, str):
        return resolution_markers

    dependencies = _parse_edges(raw.get("dependencies", []), owner=owner)
    if isinstance(dependencies, str):
        return dependencies

    optional = _parse_edge_mapping(
        raw.get("optional-dependencies", {}),
        owner=f"{owner} optional-dependencies",
    )
    if isinstance(optional, str):
        return optional

    dev = _parse_edge_mapping(
        raw.get("dev-dependencies", {}),
        owner=f"{owner} dev-dependencies",
    )
    if isinstance(dev, str):
        return dev

    return _ReachabilityPackage(
        record=record,
        resolution_markers=resolution_markers,
        dependencies=dependencies,
        optional_dependencies=optional,
        dev_dependencies=dev,
    )


def _parse_resolution_markers(raw: object, *, owner: str) -> tuple[str, ...] | str:
    if not isinstance(raw, list) or not all(
        isinstance(marker, str) and marker.strip() for marker in raw
    ):
        return f"{owner} resolution-markers must be an array of non-empty strings."
    return tuple(raw)


def _parse_edge_mapping(
    raw: object,
    *,
    owner: str,
) -> Mapping[str, tuple[_ReachabilityEdge, ...]] | str:
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        return f"{owner} must be a TOML table."

    parsed: dict[str, tuple[_ReachabilityEdge, ...]] = {}
    for raw_name, raw_edges in raw.items():
        if not isinstance(raw_name, str) or not raw_name.strip():
            return f"{owner} contains an invalid environment name."
        normalized = str(canonicalize_name(raw_name))
        if normalized in parsed:
            return f"{owner} contains colliding normalized environment names."
        edges = _parse_edges(raw_edges, owner=f"{owner} {raw_name!r}")
        if isinstance(edges, str):
            return edges
        parsed[normalized] = edges
    return parsed


def _parse_edges(raw: object, *, owner: str) -> tuple[_ReachabilityEdge, ...] | str:
    if not isinstance(raw, list):
        return f"{owner} dependency entries must be an array."

    edges: list[_ReachabilityEdge] = []
    for index, raw_edge in enumerate(raw):
        if not isinstance(raw_edge, Mapping):
            return f"{owner} dependency entry {index} is not a TOML table."
        name = raw_edge.get("name")
        if not _valid_distribution_name(name):
            return f"{owner} dependency entry {index} has an invalid package name."
        assert isinstance(name, str)

        version = raw_edge.get("version")
        if version is not None and (not isinstance(version, str) or not version.strip()):
            return f"{owner} dependency entry {index} has an invalid version discriminator."

        marker = raw_edge.get("marker")
        if marker is not None and (not isinstance(marker, str) or not marker.strip()):
            return f"{owner} dependency entry {index} has an invalid marker."

        raw_extras = raw_edge.get("extra", [])
        if not isinstance(raw_extras, list) or not all(
            isinstance(extra, str) and extra.strip() for extra in raw_extras
        ):
            return f"{owner} dependency entry {index} has invalid activated extras."
        extras = tuple(str(canonicalize_name(extra)) for extra in raw_extras)
        if len(set(extras)) != len(extras):
            return f"{owner} dependency entry {index} has duplicate normalized extras."

        edges.append(
            _ReachabilityEdge(
                package=name,
                normalized_package=normalize_package_name(name),
                version=version,
                source=raw_edge.get("source"),
                marker=marker,
                extras=extras,
            )
        )
    return tuple(edges)


def evaluate_uv_selected_root_reachability(
    context: UvLockDependencyContext,
    declaration: ProjectEnvironmentSelectionDeclaration,
    *,
    lock_file: RepositoryFileEvidence,
    workspace_project_file: RepositoryTextFile | None = None,
) -> UvSelectedRootReachability:
    """Evaluate explicit uv group/extra roots against one admitted exact universal lock.

    The declaration binds the current project. Its explicit roots come from the lock.
    The optional exact workspace manifest can establish scope for a positive member
    witness. Group roots and edges still come from the lock, with lock currentness and
    runtime installation left open.
    """

    lock_path = lock_file.path
    source_problem = _validate_reachability_inputs(
        context,
        declaration,
        lock_file=lock_file,
    )
    if source_problem is not None:
        return _result(
            context,
            declaration,
            lock_path=lock_path,
            state="unresolved",
            reason="uv_selected_root_source_identity_unresolved",
            detail=source_problem,
        )

    assert isinstance(lock_file, RepositoryTextFile)

    structural_lock = parse_uv_lock_structure(lock_file.content)
    if isinstance(structural_lock, UvLockStructureProblem):
        return _result(
            context,
            declaration,
            lock_path=lock_file.path,
            state="unresolved",
            reason="uv_selected_root_lock_structure_unresolved",
            detail=structural_lock.detail,
        )

    lock = _build_reachability_lock(structural_lock)
    if isinstance(lock, str):
        return _result(
            context,
            declaration,
            lock_path=lock_file.path,
            state="unresolved",
            reason="uv_selected_root_lock_structure_unresolved",
            detail=lock,
        )

    bound_package = _bind_selected_project_root(
        lock,
        project_root=declaration.project_root,
        lock_path=lock_file.path,
    )
    if isinstance(bound_package, str):
        return _result(
            context,
            declaration,
            lock_path=lock_file.path,
            state="unresolved",
            reason="uv_selected_root_project_binding_unresolved",
            detail=bound_package,
        )

    budget = _TraversalBudget(_MAX_VISITED_STATES)
    bound_result = _evaluate_bound_roots(
        context, declaration, lock_path, lock, bound_package, budget,
    )
    if (
        bound_result.state != "unresolved"
        or budget.remaining_visits == 0
        or bound_result.reason == "uv_selected_root_traversal_bound_exceeded"
        or workspace_project_file is None
    ):
        return bound_result
    member_result = _evaluate_workspace_member_group(
        context, declaration, lock_path, lock, workspace_project_file, budget,
    )
    return member_result if member_result is not None else bound_result


def _evaluate_bound_roots(
    context: UvLockDependencyContext,
    declaration: ProjectEnvironmentSelectionDeclaration,
    lock_path: str,
    lock: _ReachabilityLock,
    bound_package: _ReachabilityPackage,
    budget: _TraversalBudget,
) -> UvSelectedRootReachability:
    roots = _selected_lock_roots(bound_package, declaration.selectors)
    if isinstance(roots, str):
        return _result(
            context,
            declaration,
            lock_path=lock_path,
            state="unresolved",
            reason="uv_selected_root_selection_unresolved",
            detail=roots,
        )
    if not roots:
        return _result(
            context,
            declaration,
            lock_path=lock_path,
            state="unresolved",
            reason="uv_selected_root_no_explicit_roots",
            detail=(
                "The admitted uv declaration did not resolve to any explicit optional-extra "
                "or dependency-group roots in the bound lock package."
            ),
        )

    return _traverse_selected_roots(
        context,
        declaration,
        lock_path=lock_path,
        lock=lock,
        roots=roots,
        initial_conditions=_package_resolution_conditions(bound_package),
        budget=budget,
    )


def _evaluate_workspace_member_group(
    context: UvLockDependencyContext,
    declaration: ProjectEnvironmentSelectionDeclaration,
    lock_path: str,
    lock: _ReachabilityLock,
    project_file: RepositoryTextFile,
    budget: _TraversalBudget,
) -> UvSelectedRootReachability | None:
    """Find one positive path from a named group in a corroborated literal member."""

    workspace_root = posixpath.dirname(lock_path)
    if (
        declaration.operation != "sync"
        or declaration.package_scope != "all_workspace_packages"
        or declaration.project_root != (workspace_root or None)
        or declaration.has_dynamic_uv_arguments
        or not lock.workspace_members
        or (project_file.repository, project_file.revision, project_file.path)
        != (context.repository, context.revision, posixpath.join(workspace_root, "pyproject.toml"))
    ):
        return None

    group_selectors = tuple(
        selector for selector in declaration.selectors
        if isinstance(selector, (DependencyGroupSelector, AllDependencyGroupsSelector))
    )
    if len(group_selectors) != 1:
        return None
    group = group_selectors[0]
    if not isinstance(group, DependencyGroupSelector) or group.mode != "include":
        return None

    for member_path in _literal_workspace_member_paths(project_file.content):
        if budget.remaining_visits == 0:
            break
        matches = lock.local_packages_by_path.get(member_path, ())
        if len(matches) != 1:
            continue
        member = matches[0]
        if (
            member.normalized_package not in lock.workspace_members
            or member.record.source not in ({"editable": member_path}, {"virtual": member_path})
        ):
            continue
        roots = member.dev_dependencies.get(group.normalized_name)
        if not roots:
            continue

        witness = _traverse_selected_roots(
            context,
            declaration,
            lock_path=lock_path,
            lock=lock,
            roots=roots,
            initial_conditions=_package_resolution_conditions(member),
            budget=budget,
        )
        if witness.state == "reachable":
            member_root = posixpath.join(workspace_root, member_path)
            return replace(
                witness,
                reason="uv_declared_workspace_member_group_reachability",
                detail=(
                    f"The declared workspace member {member_root!r} in {project_file.path!r} "
                    f"has a path from group {group.name!r} to the changed dependency in "
                    f"{lock_path!r}."
                ),
            )
    return None


def _literal_workspace_member_paths(content: str) -> tuple[str, ...]:
    """Read workspace paths only when includes and exclusions are directory literals."""

    try:
        document = tomllib.loads(content)
    except (tomllib.TOMLDecodeError, RecursionError):
        return ()

    tool = document.get("tool")
    uv = tool.get("uv") if isinstance(tool, dict) else None
    if not isinstance(uv, dict) or "conflicts" in uv:
        return ()
    workspace = uv.get("workspace")
    if not isinstance(workspace, dict):
        return ()

    members = workspace.get("members")
    excludes = workspace.get("exclude", [])
    if not isinstance(members, list) or not isinstance(excludes, list):
        return ()
    if not all(_is_literal_member_path(path) for path in (*members, *excludes)):
        return ()
    member_set = set(members)
    if len(member_set) != len(members):
        return ()
    return tuple(sorted(member_set.difference(excludes)))


def _is_literal_member_path(path: object) -> bool:
    return (
        isinstance(path, str)
        and path == path.strip()
        and repository_relative_parts(path) is not None
        and all(char.isprintable() and char not in "*?[]{}:" for char in path)
    )


def _validate_reachability_inputs(
    context: UvLockDependencyContext,
    declaration: ProjectEnvironmentSelectionDeclaration,
    *,
    lock_file: RepositoryFileEvidence,
) -> str | None:
    """Validate only relations needed by the selected-root lock proposition."""

    if declaration.manager != "uv":
        return "Selected-root reachability requires a uv selection declaration."
    if not declaration.selectors:
        return "The uv declaration contains no explicit positive environment selectors."
    if declaration.package_scope not in {"bound_project", "all_workspace_packages"}:
        return "The uv declaration contains a package scope outside the admitted rule."

    if isinstance(lock_file, UnavailableRepositoryFile):
        return (
            f"Exact lock source {lock_file.path!r} was unavailable at revision "
            f"{lock_file.revision!r}: {lock_file.detail}"
        )

    assert isinstance(lock_file, RepositoryTextFile)
    if lock_file.repository != context.repository or lock_file.revision != context.revision:
        return "Exact lock repository/revision identity does not match the dependency context."
    if lock_file.path != context.source_evidence.path:
        return "The supplied lock source does not match the dependency-change source path."
    return None


def _bind_selected_project_root(
    lock: _ReachabilityLock,
    *,
    project_root: str | None,
    lock_path: str,
) -> _ReachabilityPackage | str:
    """Bind the declaration's project root directly to one local package in the lock.

    R4 removes the former project-name cross-check because it did not establish lock
    currentness and was not needed for this narrow reachability proposition. The material
    relation is the selected project root to the lock package's exact editable/virtual
    source path.

    Resolution markers on the bound package do not prevent structural binding. They are
    carried into traversal as unresolved conditions so a candidate path can be reported
    without being misrepresented as unconditional reachability.
    """

    selected_root = project_root or "."
    lock_root = posixpath.dirname(lock_path) or "."
    relative = posixpath.relpath(selected_root, lock_root)
    if relative == ".." or relative.startswith("../"):
        return "The selected project root is outside the uv.lock workspace root."

    expected_source = _normalize_source_path(relative)
    matches = lock.local_packages_by_path.get(expected_source, ())
    if len(matches) != 1:
        return (
            "The exact uv.lock did not identify exactly one local workspace package matching "
            "the selected project root."
        )
    return matches[0]


def _selected_lock_roots(
    workspace: _ReachabilityPackage,
    selectors: tuple[ProjectEnvironmentSelector, ...],
) -> tuple[_ReachabilityEdge, ...] | str:
    """Resolve explicit selector names directly against roots materialized in uv.lock.

    ``include`` versus ``only`` remains preserved by the declaration, but this narrow
    proposition asks only whether the explicitly named roots reach the changed package;
    it does not model the rest of the command-selected environment.
    """

    roots: list[_ReachabilityEdge] = []
    for selector in selectors:
        if isinstance(selector, OptionalExtraSelector):
            selected = workspace.optional_dependencies.get(selector.normalized_name)
            if selected is None:
                return (
                    f"Selected optional extra {selector.name!r} is absent from the bound "
                    "uv lock package."
                )
            roots.extend(selected)
            continue

        if isinstance(selector, DependencyGroupSelector):
            selected = workspace.dev_dependencies.get(selector.normalized_name)
            if selected is None:
                return (
                    f"Selected dependency group {selector.name!r} is absent from the bound "
                    "uv lock package."
                )
            roots.extend(selected)
            continue

        if isinstance(selector, AllOptionalExtrasSelector):
            for name in sorted(workspace.optional_dependencies):
                roots.extend(workspace.optional_dependencies[name])
            continue

        if isinstance(selector, AllDependencyGroupsSelector):
            for name in sorted(workspace.dev_dependencies):
                roots.extend(workspace.dev_dependencies[name])
            continue

        return "The uv declaration contains a selector outside the admitted reachability rule."

    unique: list[_ReachabilityEdge] = []
    for edge in roots:
        if edge not in unique:
            unique.append(edge)
    return tuple(unique)


def _traverse_selected_roots(
    context: UvLockDependencyContext,
    declaration: ProjectEnvironmentSelectionDeclaration,
    *,
    lock_path: str,
    lock: _ReachabilityLock,
    roots: tuple[_ReachabilityEdge, ...],
    initial_conditions: tuple[str, ...],
    budget: _TraversalBudget,
) -> UvSelectedRootReachability:
    """Traverse unconditional and conditional structural paths without conflating proof.

    States with no unresolved conditions can establish ``reachable``. States carrying raw
    marker/resolution conditions are traversed only to preserve one deterministic diagnostic
    candidate; they cannot establish reachability.
    """

    target = context.normalized_package
    queue: deque[_ReachabilityTraversalState] = deque()
    ambiguous_branch_seen = False
    conditional_candidate: _ConditionalCandidate | None = None

    for edge in roots:
        resolved = _resolve_edge(lock, edge)
        if not isinstance(resolved, _ReachabilityPackage):
            ambiguous_branch_seen = True
            continue

        conditions = _merge_conditions(
            initial_conditions,
            _edge_marker_conditions(edge),
            _package_resolution_conditions(resolved),
        )
        path = (resolved.normalized_package,)

        if resolved.normalized_package == target:
            if not conditions:
                return _result(
                    context,
                    declaration,
                    lock_path=lock_path,
                    state="reachable",
                    reason="uv_selected_root_direct_reachability",
                    detail="The changed package is itself one explicit selected lock root.",
                    reachability_kind="direct",
                    witness_root=resolved.normalized_package,
                    witness_path=path,
                )
            conditional_candidate = _prefer_candidate(
                conditional_candidate,
                _ConditionalCandidate(
                    root=resolved.normalized_package,
                    path=path,
                    unresolved_conditions=conditions,
                ),
            )
            continue

        queue.append(
            _ReachabilityTraversalState(
                package=resolved,
                activated_extras=edge.extras,
                path=path,
                root=resolved.normalized_package,
                unresolved_conditions=conditions,
            )
        )

    visited: set[tuple[int, tuple[str, ...], tuple[str, ...]]] = set()
    while queue:
        state = queue.popleft()
        state_key = (
            state.package.index,
            state.activated_extras,
            state.unresolved_conditions,
        )
        if state_key in visited:
            continue
        if budget.remaining_visits == 0 or len(state.path) > _MAX_PATH_DEPTH:
            return _result(
                context,
                declaration,
                lock_path=lock_path,
                state="unresolved",
                reason="uv_selected_root_traversal_bound_exceeded",
                detail="The bounded uv selected-root traversal exceeded its safety limit.",
                conditional_candidate=conditional_candidate,
            )
        visited.add(state_key)
        budget.remaining_visits -= 1

        outgoing = list(state.package.dependencies)
        for extra in state.activated_extras:
            extra_edges = state.package.optional_dependencies.get(extra)
            if extra_edges is None:
                ambiguous_branch_seen = True
                continue
            outgoing.extend(extra_edges)

        for edge in outgoing:
            resolved = _resolve_edge(lock, edge)
            if not isinstance(resolved, _ReachabilityPackage):
                ambiguous_branch_seen = True
                continue

            conditions = _merge_conditions(
                state.unresolved_conditions,
                _edge_marker_conditions(edge),
                _package_resolution_conditions(resolved),
            )
            path = (*state.path, resolved.normalized_package)

            if resolved.normalized_package == target:
                if not conditions:
                    return _result(
                        context,
                        declaration,
                        lock_path=lock_path,
                        state="reachable",
                        reason="uv_selected_root_transitive_reachability",
                        detail=(
                            "The changed package is transitively reachable from one explicit "
                            "selected root through exact lock dependency edges."
                        ),
                        reachability_kind="transitive",
                        witness_root=state.root,
                        witness_path=path,
                    )
                conditional_candidate = _prefer_candidate(
                    conditional_candidate,
                    _ConditionalCandidate(
                        root=state.root,
                        path=path,
                        unresolved_conditions=conditions,
                    ),
                )
                continue

            queue.append(
                _ReachabilityTraversalState(
                    package=resolved,
                    activated_extras=edge.extras,
                    path=path,
                    root=state.root,
                    unresolved_conditions=conditions,
                )
            )

    if conditional_candidate is not None:
        return _result(
            context,
            declaration,
            lock_path=lock_path,
            state="unresolved",
            reason="uv_selected_root_conditional_candidate_unresolved",
            detail=(
                "A deterministic structural path reaches the changed package only through "
                "unevaluated marker/resolution conditions. The candidate is diagnostic only; "
                "the conditions have not been evaluated for compatibility or target "
                "applicability."
            ),
            conditional_candidate=conditional_candidate,
        )

    if ambiguous_branch_seen:
        return _result(
            context,
            declaration,
            lock_path=lock_path,
            state="unresolved",
            reason="uv_selected_root_conditional_or_forked_path_unresolved",
            detail=(
                "No unconditional witness reached the changed package, and one or more "
                "selected branches contained missing lock edges, unresolved extras, or "
                "ambiguous repeated records that prevented deterministic traversal."
            ),
        )

    if declaration.package_scope == "all_workspace_packages":
        return _result(
            context,
            declaration,
            lock_path=lock_path,
            state="unresolved",
            reason="uv_selected_root_workspace_scope_not_exhausted",
            detail=(
                "The explicit roots of the bound lock package were traversed without a "
                "witness, but the uv command applies those selectors to all workspace "
                "packages. The complete in-scope workspace root domain was not exhausted."
            ),
        )

    return _result(
        context,
        declaration,
        lock_path=lock_path,
        state="not_established",
        reason="uv_selected_root_reachability_not_established",
        detail=(
            "The complete bounded selected-root domain was traversed without an exact "
            "lock-backed path to the changed package. This is not a runtime, repository-wide, "
            "or complete command-environment absence claim."
        ),
    )


def _resolve_edge(
    lock: _ReachabilityLock,
    edge: _ReachabilityEdge,
) -> _ReachabilityPackage | str | None:
    candidates = list(lock.by_name.get(edge.normalized_package, ()))
    if edge.version is not None:
        candidates = [
            candidate
            for candidate in candidates
            if candidate.record.version == edge.version
        ]
    if edge.source is not None:
        candidates = [
            candidate
            for candidate in candidates
            if candidate.record.source == edge.source
        ]

    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]
    return (
        f"Dependency edge for {edge.normalized_package!r} maps to several lock records "
        "without enough version/source identity to choose one deterministically."
    )


def _workspace_source_path(source: object | None) -> str | None:
    if not isinstance(source, Mapping):
        return None
    for key in ("editable", "virtual"):
        value = source.get(key)
        if isinstance(value, str):
            return _normalize_source_path(value)
    return None


def _normalize_source_path(value: str) -> str:
    normalized = value.strip().replace("\\", "/")
    if normalized in {"", ".", "./"}:
        return "."
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return posixpath.normpath(normalized)


def _valid_distribution_name(value: object) -> bool:
    return (
        isinstance(value, str)
        and bool(value)
        and value == value.strip()
        and _DISTRIBUTION_NAME_PATTERN.fullmatch(value) is not None
    )


def _edge_marker_conditions(edge: _ReachabilityEdge) -> tuple[str, ...]:
    if edge.marker is None:
        return ()
    return (f"edge marker to {edge.normalized_package!r}: {edge.marker}",)


def _package_resolution_conditions(package: _ReachabilityPackage) -> tuple[str, ...]:
    return tuple(
        f"package resolution marker for {package.normalized_package!r}: {marker}"
        for marker in package.resolution_markers
    )


def _merge_conditions(*groups: tuple[str, ...]) -> tuple[str, ...]:
    """Preserve encountered marker diagnostics deterministically without logical evaluation."""

    merged: list[str] = []
    for group in groups:
        for condition in group:
            if condition not in merged:
                merged.append(condition)
    return tuple(merged)


def _prefer_candidate(
    current: _ConditionalCandidate | None,
    candidate: _ConditionalCandidate,
) -> _ConditionalCandidate:
    """Choose one deterministic diagnostic candidate without implying it is satisfiable."""

    if current is None:
        return candidate
    current_key = (
        len(current.unresolved_conditions),
        len(current.path),
        current.path,
        current.unresolved_conditions,
    )
    candidate_key = (
        len(candidate.unresolved_conditions),
        len(candidate.path),
        candidate.path,
        candidate.unresolved_conditions,
    )
    return candidate if candidate_key < current_key else current


def _result(
    context: UvLockDependencyContext,
    declaration: ProjectEnvironmentSelectionDeclaration,
    *,
    lock_path: str,
    state: UvSelectedRootReachabilityState,
    reason: str,
    detail: str,
    reachability_kind: UvReachabilityKind | None = None,
    witness_root: str | None = None,
    witness_path: tuple[str, ...] = (),
    conditional_candidate: _ConditionalCandidate | None = None,
) -> UvSelectedRootReachability:
    return UvSelectedRootReachability(
        state=state,
        reason=reason,
        detail=detail,
        normalized_package=context.normalized_package,
        project_root=declaration.project_root,
        lock_file_path=lock_path,
        selectors=declaration.selectors,
        reachability_kind=reachability_kind,
        witness_root=witness_root,
        witness_path=witness_path,
        conditional_candidate_root=(
            conditional_candidate.root if conditional_candidate is not None else None
        ),
        conditional_candidate_path=(
            conditional_candidate.path if conditional_candidate is not None else ()
        ),
        unresolved_conditions=(
            conditional_candidate.unresolved_conditions
            if conditional_candidate is not None
            else ()
        ),
    )


__all__ = (
    "UvReachabilityKind",
    "UvSelectedRootReachability",
    "UvSelectedRootReachabilityState",
    "evaluate_uv_selected_root_reachability",
)
