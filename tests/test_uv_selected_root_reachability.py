"""Test R4 lock-backed reachability from explicit uv selected roots."""

from __future__ import annotations

import unittest
from dataclasses import replace
from unittest.mock import patch

from upgradepilot.dependency.change import DependencyChangeSourceEvidence
from upgradepilot.dependency.environment import UvLockDependencyContext
from upgradepilot.dependency.environment_selection import (
    AllDependencyGroupsSelector,
    AllOptionalExtrasSelector,
    DependencyGroupSelector,
    OptionalExtraSelector,
    ProjectEnvironmentSelectionDeclaration,
)
from upgradepilot.dependency.uv_reachability import evaluate_uv_selected_root_reachability
from upgradepilot.github.repository import RepositoryTextFile, UnavailableRepositoryFile

_REPOSITORY = "example/project"
_HEAD_SHA = "a" * 40
_OTHER_SHA = "b" * 40


def _lock(content: str, *, path: str = "uv.lock", revision: str = _HEAD_SHA) -> RepositoryTextFile:
    return RepositoryTextFile(
        repository=_REPOSITORY,
        path=path,
        revision=revision,
        content=content,
    )


def _context(
    lock_file: RepositoryTextFile,
    *,
    package: str = "soupsieve",
    repository: str = _REPOSITORY,
    revision: str = _HEAD_SHA,
    source_path: str | None = None,
) -> UvLockDependencyContext:
    return UvLockDependencyContext(
        repository=repository,
        revision=revision,
        normalized_package=package,
        source_evidence=DependencyChangeSourceEvidence(
            path=lock_file.path if source_path is None else source_path,
            file_format="uv_lock",
            extraction_method="exact_base_head_files",
        ),
    )


def _declaration(
    *selectors: object,
    project_root: str | None = None,
    package_scope: str = "bound_project",
) -> ProjectEnvironmentSelectionDeclaration:
    return ProjectEnvironmentSelectionDeclaration(
        manager="uv",
        operation="sync",
        project_root=project_root,
        selectors=selectors,  # type: ignore[arg-type]
        package_scope=package_scope,  # type: ignore[arg-type]
    )


def _s001_lock(*, marker: str = "") -> str:
    marker_text = f', marker = "{marker}"' if marker else ""
    return f'''version = 1
revision = 3

[[package]]
name = "demo"
source = {{ editable = "." }}
[package.dev-dependencies]
docs = [{{ name = "mkdocs-llmstxt" }}]

[[package]]
name = "mkdocs-llmstxt"
version = "0.2.0"
source = {{ registry = "https://pypi.org/simple" }}
dependencies = [{{ name = "beautifulsoup4" }}]

[[package]]
name = "beautifulsoup4"
version = "4.14.2"
source = {{ registry = "https://pypi.org/simple" }}
dependencies = [{{ name = "soupsieve"{marker_text} }}]

[[package]]
name = "soupsieve"
version = "2.8.4"
source = {{ registry = "https://pypi.org/simple" }}
'''


_WORKSPACE_MEMBER_LOCK = '''version = 1
revision = 3
[manifest]
members = ["demo", "workspace_docs", "legacy"]

[[package]]
name = "demo"
source = { editable = "." }
[package.dev-dependencies]
docs = [{ name = "pytest" }]

[[package]]
name = "workspace-docs"
source = { virtual = "packages/docs" }
[package.dev-dependencies]
docs = [{ name = "beautifulsoup4" }]

[[package]]
name = "legacy"
source = { editable = "packages/legacy" }
[package.dev-dependencies]
docs = [{ name = "soupsieve" }]

[[package]]
name = "pytest"
version = "9.0"
source = { registry = "https://pypi.org/simple" }

[[package]]
name = "beautifulsoup4"
version = "4.14.2"
source = { registry = "https://pypi.org/simple" }
dependencies = [{ name = "soupsieve" }]

[[package]]
name = "soupsieve"
version = "2.8.4"
source = { registry = "https://pypi.org/simple" }
'''


def _workspace_file(*, project_root: str | None = None) -> RepositoryTextFile:
    path = f"{project_root}/pyproject.toml" if project_root else "pyproject.toml"
    return RepositoryTextFile(
        repository=_REPOSITORY,
        path=path,
        revision=_HEAD_SHA,
        content='[tool.uv.workspace]\nmembers = ["packages/docs"]\n',
    )


class UvSelectedRootReachabilityTests(unittest.TestCase):
    def test_s001_shape_establishes_transitive_selected_root_reachability_without_pyproject(self) -> None:
        lock_file = _lock(_s001_lock())

        result = evaluate_uv_selected_root_reachability(
            _context(lock_file),
            _declaration(DependencyGroupSelector("docs")),
            lock_file=lock_file,
        )

        self.assertEqual(result.state, "reachable")
        self.assertEqual(result.reachability_kind, "transitive")
        self.assertEqual(result.witness_root, "mkdocs-llmstxt")
        self.assertEqual(
            result.witness_path,
            ("mkdocs-llmstxt", "beautifulsoup4", "soupsieve"),
        )
        self.assertEqual(result.conditional_candidate_path, ())
        self.assertEqual(result.unresolved_conditions, ())

    def test_direct_selected_root_is_reachable(self) -> None:
        lock_file = _lock(
            '''version = 1
revision = 1
[[package]]
name = "demo"
source = { editable = "." }
[package.dev-dependencies]
docs = [{ name = "soupsieve" }]
[[package]]
name = "soupsieve"
version = "2.8.4"
source = { registry = "https://pypi.org/simple" }
'''
        )

        result = evaluate_uv_selected_root_reachability(
            _context(lock_file),
            _declaration(DependencyGroupSelector("docs")),
            lock_file=lock_file,
        )

        self.assertEqual(result.state, "reachable")
        self.assertEqual(result.reachability_kind, "direct")
        self.assertEqual(result.witness_path, ("soupsieve",))

    def test_complete_bound_project_roots_without_target_are_not_established(self) -> None:
        lock_file = _lock(_s001_lock())

        result = evaluate_uv_selected_root_reachability(
            _context(lock_file, package="other-package"),
            _declaration(DependencyGroupSelector("docs")),
            lock_file=lock_file,
        )

        self.assertEqual(result.state, "not_established")
        self.assertEqual(result.reason, "uv_selected_root_reachability_not_established")
        self.assertIn("complete bounded selected-root domain", result.detail)

    def test_all_workspace_scope_without_current_package_witness_is_unresolved(self) -> None:
        lock_file = _lock(
            '''version = 1
revision = 1
[[package]]
name = "demo"
source = { editable = "." }
[package.dev-dependencies]
docs = [{ name = "pytest" }]
[[package]]
name = "workspace-member"
source = { editable = "packages/member" }
[package.dev-dependencies]
docs = [{ name = "soupsieve" }]
[[package]]
name = "pytest"
version = "9.0"
source = { registry = "https://pypi.org/simple" }
[[package]]
name = "soupsieve"
version = "2.8.4"
source = { registry = "https://pypi.org/simple" }
'''
        )

        result = evaluate_uv_selected_root_reachability(
            _context(lock_file),
            _declaration(
                DependencyGroupSelector("docs"),
                package_scope="all_workspace_packages",
            ),
            lock_file=lock_file,
        )

        self.assertEqual(result.state, "unresolved")
        self.assertEqual(result.reason, "uv_selected_root_workspace_scope_not_exhausted")

    def test_named_group_resolves_from_declared_nested_workspace_member(self) -> None:
        root = "services/api"
        lock = _lock(
            _WORKSPACE_MEMBER_LOCK.replace('docs = [{ name = "pytest" }]', 'test = [{ name = "pytest" }]'),
            path=f"{root}/uv.lock",
        )
        declaration = _declaration(
            DependencyGroupSelector("docs"),
            AllOptionalExtrasSelector(),
            project_root=root,
            package_scope="all_workspace_packages",
        )

        result = evaluate_uv_selected_root_reachability(
            _context(lock),
            declaration,
            lock_file=lock,
            workspace_project_file=_workspace_file(project_root=root),
        )

        self.assertEqual(result.state, "reachable")
        self.assertEqual(result.project_root, root)
        self.assertEqual(result.selectors, declaration.selectors)
        self.assertEqual(result.reachability_kind, "transitive")
        self.assertEqual(result.witness_path, ("beautifulsoup4", "soupsieve"))
        self.assertIn("'services/api/packages/docs'", result.detail)
        self.assertIn("'services/api/pyproject.toml'", result.detail)
        self.assertIn("'services/api/uv.lock'", result.detail)

    def test_member_requires_exact_literal_workspace_declaration(self) -> None:
        lock = _lock(_WORKSPACE_MEMBER_LOCK)
        project = _workspace_file()
        declaration = _declaration(
            DependencyGroupSelector("docs"), package_scope="all_workspace_packages",
        )
        baseline = evaluate_uv_selected_root_reachability(
            _context(lock), declaration, lock_file=lock,
        )

        for label, source in (
            ("excluded", replace(project, content=project.content + 'exclude = ["packages/docs"]\n')),
            ("glob exclusion", replace(project, content=project.content + 'exclude = ["packages/*"]\n')),
            ("glob member", replace(project, content=project.content.replace("packages/docs", "packages/*"))),
            ("unlisted", replace(project, content=project.content.replace("packages/docs", "packages/other"))),
            ("traversal", replace(project, content=project.content.replace("packages/docs", "../packages/docs"))),
            ("malformed", replace(project, content="[tool.uv.workspace")),
            ("conflicts", replace(project, content="[tool.uv]\nconflicts = []\n" + project.content)),
            ("foreign", replace(project, repository="another/project")),
            ("wrong revision", replace(project, revision=_OTHER_SHA)),
            ("wrong path", replace(project, path="other/pyproject.toml")),
        ):
            with self.subTest(label=label):
                result = evaluate_uv_selected_root_reachability(
                    _context(lock), declaration, lock_file=lock, workspace_project_file=source,
                )
                self.assertEqual(result, baseline)

    def test_member_requires_unique_corroborating_lock_and_unconditional_group_path(self) -> None:
        declaration = _declaration(
            DependencyGroupSelector("docs"), package_scope="all_workspace_packages",
        )
        for label, content in (
            ("missing member name", _WORKSPACE_MEMBER_LOCK.replace('"workspace_docs", ', "")),
            ("duplicate normalized member name", _WORKSPACE_MEMBER_LOCK.replace(
                '"workspace_docs"', '"workspace_docs", "workspace-docs"',
            )),
            ("conflicting lock", _WORKSPACE_MEMBER_LOCK.replace("[manifest]", "conflicts = []\n[manifest]")),
            ("ambiguous source path", _WORKSPACE_MEMBER_LOCK + '''
[[package]]
name = "another-member"
source = { editable = "./packages/docs" }
'''),
            ("missing group", _WORKSPACE_MEMBER_LOCK.replace(
                'docs = [{ name = "beautifulsoup4" }]', 'test = [{ name = "beautifulsoup4" }]',
            )),
            ("conditional edge", _WORKSPACE_MEMBER_LOCK.replace(
                'dependencies = [{ name = "soupsieve" }]',
                '''dependencies = [{ name = "soupsieve", marker = "python_version >= '3.12'" }]''',
            )),
        ):
            with self.subTest(label=label):
                lock = _lock(content)
                result = evaluate_uv_selected_root_reachability(
                    _context(lock), declaration, lock_file=lock, workspace_project_file=_workspace_file(),
                )
                self.assertEqual(result.state, "unresolved")
                self.assertEqual(result.reason, "uv_selected_root_workspace_scope_not_exhausted")
                self.assertEqual(result.witness_path, ())

    def test_workspace_members_share_the_already_used_traversal_budget(self) -> None:
        project = replace(
            _workspace_file(),
            content='[tool.uv.workspace]\nmembers = ["packages/legacy", "packages/docs"]\n',
        )
        lock = _lock(_WORKSPACE_MEMBER_LOCK)
        declaration = _declaration(
            DependencyGroupSelector("docs"), package_scope="all_workspace_packages",
        )

        with patch("upgradepilot.dependency.uv_reachability._MAX_VISITED_STATES", 2):
            result = evaluate_uv_selected_root_reachability(
                _context(lock), declaration, lock_file=lock, workspace_project_file=project,
            )
        self.assertEqual(result.state, "reachable")
        self.assertEqual(result.witness_path, ("beautifulsoup4", "soupsieve"))

        first_member_without_path = _lock(
            _WORKSPACE_MEMBER_LOCK.replace('dependencies = [{ name = "soupsieve" }]', ""),
        )
        unbounded = evaluate_uv_selected_root_reachability(
            _context(first_member_without_path),
            declaration,
            lock_file=first_member_without_path,
            workspace_project_file=project,
        )
        self.assertEqual(unbounded.witness_path, ("soupsieve",))
        self.assertIn("'packages/legacy'", unbounded.detail)

        with patch("upgradepilot.dependency.uv_reachability._MAX_VISITED_STATES", 2):
            result = evaluate_uv_selected_root_reachability(
                _context(first_member_without_path),
                declaration,
                lock_file=first_member_without_path,
                workspace_project_file=project,
            )
        self.assertEqual(result.state, "unresolved")
        self.assertEqual(result.witness_path, ())

    def test_project_root_binds_directly_to_matching_local_lock_package(self) -> None:
        lock_file = _lock(
            '''version = 1
revision = 1
[[package]]
name = "root-package"
source = { editable = "." }
[package.dev-dependencies]
docs = [{ name = "pytest" }]
[[package]]
name = "api-package"
source = { editable = "services/api" }
[package.dev-dependencies]
docs = [{ name = "soupsieve" }]
[[package]]
name = "pytest"
version = "9.0"
source = { registry = "https://pypi.org/simple" }
[[package]]
name = "soupsieve"
version = "2.8.4"
source = { registry = "https://pypi.org/simple" }
'''
        )

        result = evaluate_uv_selected_root_reachability(
            _context(lock_file),
            _declaration(DependencyGroupSelector("docs"), project_root="services/api"),
            lock_file=lock_file,
        )

        self.assertEqual(result.state, "reachable")
        self.assertEqual(result.project_root, "services/api")
        self.assertEqual(result.witness_path, ("soupsieve",))

    def test_selector_absent_from_bound_lock_package_is_unresolved(self) -> None:
        lock_file = _lock(_s001_lock())

        result = evaluate_uv_selected_root_reachability(
            _context(lock_file),
            _declaration(DependencyGroupSelector("missing")),
            lock_file=lock_file,
        )

        self.assertEqual(result.state, "unresolved")
        self.assertEqual(result.reason, "uv_selected_root_selection_unresolved")

    def test_all_groups_are_taken_from_lock_not_project_metadata(self) -> None:
        lock_file = _lock(
            '''version = 1
revision = 1
[[package]]
name = "demo"
source = { editable = "." }
[package.dev-dependencies]
dev = [{ name = "pytest" }]
docs = [{ name = "soupsieve" }]
[[package]]
name = "pytest"
version = "9.0"
source = { registry = "https://pypi.org/simple" }
[[package]]
name = "soupsieve"
version = "2.8.4"
source = { registry = "https://pypi.org/simple" }
'''
        )

        result = evaluate_uv_selected_root_reachability(
            _context(lock_file),
            _declaration(AllDependencyGroupsSelector()),
            lock_file=lock_file,
        )

        self.assertEqual(result.state, "reachable")
        self.assertEqual(result.reachability_kind, "direct")

    def test_optional_extra_roots_are_taken_from_lock(self) -> None:
        lock_file = _lock(
            '''version = 1
revision = 1
[[package]]
name = "demo"
source = { editable = "." }
[package.optional-dependencies]
email = [{ name = "soupsieve" }]
[[package]]
name = "soupsieve"
version = "2.8.4"
source = { registry = "https://pypi.org/simple" }
'''
        )

        for selector in (OptionalExtraSelector("email"), AllOptionalExtrasSelector()):
            with self.subTest(selector=selector):
                result = evaluate_uv_selected_root_reachability(
                    _context(lock_file),
                    _declaration(selector),
                    lock_file=lock_file,
                )

                self.assertEqual(result.state, "reachable")
                self.assertEqual(result.reachability_kind, "direct")

    def test_activated_dependency_extra_is_traversed(self) -> None:
        lock_file = _lock(
            '''version = 1
revision = 3
[[package]]
name = "demo"
source = { editable = "." }
[package.dev-dependencies]
docs = [{ name = "mkdocs-material", extra = ["imaging"] }]
[[package]]
name = "mkdocs-material"
version = "9.0"
source = { registry = "https://pypi.org/simple" }
[package.optional-dependencies]
imaging = [{ name = "beautifulsoup4" }]
[[package]]
name = "beautifulsoup4"
version = "4.14.2"
source = { registry = "https://pypi.org/simple" }
dependencies = [{ name = "soupsieve" }]
[[package]]
name = "soupsieve"
version = "2.8.4"
source = { registry = "https://pypi.org/simple" }
'''
        )

        result = evaluate_uv_selected_root_reachability(
            _context(lock_file),
            _declaration(DependencyGroupSelector("docs")),
            lock_file=lock_file,
        )

        self.assertEqual(result.state, "reachable")
        self.assertEqual(
            result.witness_path,
            ("mkdocs-material", "beautifulsoup4", "soupsieve"),
        )

    def test_repeated_package_requires_an_edge_discriminator(self) -> None:
        lock_text = _s001_lock().replace(
            '[[package]]\nname = "beautifulsoup4"\nversion = "4.14.2"',
            '''[[package]]
name = "beautifulsoup4"
version = "4.13.0"
source = { registry = "https://pypi.org/simple" }
dependencies = [{ name = "soupsieve" }]

[[package]]
name = "beautifulsoup4"
version = "4.14.2"''',
        )
        ambiguous_lock = _lock(lock_text)

        ambiguous = evaluate_uv_selected_root_reachability(
            _context(ambiguous_lock),
            _declaration(DependencyGroupSelector("docs")),
            lock_file=ambiguous_lock,
        )

        self.assertEqual(ambiguous.state, "unresolved")
        self.assertEqual(
            ambiguous.reason,
            "uv_selected_root_conditional_or_forked_path_unresolved",
        )

        discriminated_text = lock_text.replace(
            '{ name = "beautifulsoup4" }',
            '{ name = "beautifulsoup4", version = "4.14.2" }',
            1,
        )
        discriminated_lock = _lock(discriminated_text)
        discriminated = evaluate_uv_selected_root_reachability(
            _context(discriminated_lock),
            _declaration(DependencyGroupSelector("docs")),
            lock_file=discriminated_lock,
        )

        self.assertEqual(discriminated.state, "reachable")
        self.assertEqual(discriminated.witness_path[-1], "soupsieve")

    def test_cycle_is_safe_and_does_not_create_false_reachability(self) -> None:
        lock_file = _lock(
            '''version = 1
revision = 1
[[package]]
name = "demo"
source = { editable = "." }
[package.dev-dependencies]
docs = [{ name = "a" }]
[[package]]
name = "a"
version = "1"
source = { registry = "https://pypi.org/simple" }
dependencies = [{ name = "b" }]
[[package]]
name = "b"
version = "1"
source = { registry = "https://pypi.org/simple" }
dependencies = [{ name = "a" }]
'''
        )

        result = evaluate_uv_selected_root_reachability(
            _context(lock_file),
            _declaration(DependencyGroupSelector("docs")),
            lock_file=lock_file,
        )

        self.assertEqual(result.state, "not_established")

    def test_all_workspace_scope_keeps_a_sound_positive_witness(self) -> None:
        lock_file = _lock(_s001_lock())

        result = evaluate_uv_selected_root_reachability(
            _context(lock_file),
            _declaration(
                DependencyGroupSelector("docs"),
                package_scope="all_workspace_packages",
            ),
            lock_file=lock_file,
        )

        self.assertEqual(result.state, "reachable")
        self.assertEqual(result.reachability_kind, "transitive")

    def test_marker_only_path_remains_unresolved_but_preserves_candidate(self) -> None:
        lock_file = _lock(_s001_lock(marker="python_version >= '3.12'"))

        result = evaluate_uv_selected_root_reachability(
            _context(lock_file),
            _declaration(DependencyGroupSelector("docs")),
            lock_file=lock_file,
        )

        self.assertEqual(result.state, "unresolved")
        self.assertEqual(result.reason, "uv_selected_root_conditional_candidate_unresolved")
        self.assertEqual(
            result.conditional_candidate_path,
            ("mkdocs-llmstxt", "beautifulsoup4", "soupsieve"),
        )
        self.assertEqual(
            result.unresolved_conditions,
            ("edge marker to 'soupsieve': python_version >= '3.12'",),
        )
        self.assertIsNone(result.reachability_kind)
        self.assertEqual(result.witness_path, ())

    def test_incompatible_marker_candidate_is_diagnostic_not_reachable(self) -> None:
        lock_file = _lock(
            '''version = 1
revision = 1
[[package]]
name = "demo"
source = { editable = "." }
[package.dev-dependencies]
docs = [{ name = "bridge", marker = "python_version < '3.12'" }]
[[package]]
name = "bridge"
version = "1.0"
source = { registry = "https://pypi.org/simple" }
dependencies = [{ name = "soupsieve", marker = "python_version >= '3.12'" }]
[[package]]
name = "soupsieve"
version = "2.8.4"
source = { registry = "https://pypi.org/simple" }
'''
        )

        result = evaluate_uv_selected_root_reachability(
            _context(lock_file),
            _declaration(DependencyGroupSelector("docs")),
            lock_file=lock_file,
        )

        self.assertEqual(result.state, "unresolved")
        self.assertEqual(result.reason, "uv_selected_root_conditional_candidate_unresolved")
        self.assertEqual(result.conditional_candidate_path, ("bridge", "soupsieve"))
        self.assertEqual(
            result.unresolved_conditions,
            (
                "edge marker to 'bridge': python_version < '3.12'",
                "edge marker to 'soupsieve': python_version >= '3.12'",
            ),
        )
        self.assertNotEqual(result.state, "reachable")

    def test_resolution_marker_candidate_is_preserved_without_promotion(self) -> None:
        lock_file = _lock(
            '''version = 1
revision = 1
[[package]]
name = "demo"
source = { editable = "." }
[package.dev-dependencies]
docs = [{ name = "soupsieve" }]
[[package]]
name = "soupsieve"
version = "2.8.4"
source = { registry = "https://pypi.org/simple" }
resolution-markers = ["python_version >= '3.12'"]
'''
        )

        result = evaluate_uv_selected_root_reachability(
            _context(lock_file),
            _declaration(DependencyGroupSelector("docs")),
            lock_file=lock_file,
        )

        self.assertEqual(result.state, "unresolved")
        self.assertEqual(result.conditional_candidate_path, ("soupsieve",))
        self.assertEqual(
            result.unresolved_conditions,
            ("package resolution marker for 'soupsieve': python_version >= '3.12'",),
        )

    def test_lock_identity_mismatch_or_unavailability_is_unresolved(self) -> None:
        lock_file = _lock(_s001_lock())
        declaration = _declaration(DependencyGroupSelector("docs"))
        unavailable = UnavailableRepositoryFile(
            repository=_REPOSITORY,
            path="uv.lock",
            revision=_HEAD_SHA,
            reason="not_found_or_inaccessible",
            detail="GitHub returned 404.",
        )

        cases = (
            (_context(lock_file, repository="other/project"), lock_file),
            (_context(lock_file), _lock(_s001_lock(), revision=_OTHER_SHA)),
            (_context(lock_file, source_path="other/uv.lock"), lock_file),
            (_context(lock_file), unavailable),
        )
        for context, evidence in cases:
            with self.subTest(context=context, evidence=evidence):
                result = evaluate_uv_selected_root_reachability(
                    context,
                    declaration,
                    lock_file=evidence,
                )
                self.assertEqual(result.state, "unresolved")
                self.assertEqual(result.reason, "uv_selected_root_source_identity_unresolved")


if __name__ == "__main__":
    unittest.main()
