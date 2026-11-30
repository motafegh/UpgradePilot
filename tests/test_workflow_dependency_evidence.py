"""Test Cluster-5 static CI evidence before runtime authority is composed."""

from __future__ import annotations

import unittest

from upgradepilot.ci.consumption import StaticDependencyConsumptionEvidence
from upgradepilot.ci.workflow_commands import (
    WorkflowProjectEnvironmentSource,
    derive_project_environment_consumptions,
    inspect_workflow_dependency_evidence,
)
from upgradepilot.dependency.change import DependencyChangeSourceEvidence
from upgradepilot.dependency.environment import (
    ConstraintsFileDependencyContext,
    RequirementsFileDependencyContext,
    UvLockDependencyContext,
)
from upgradepilot.github.repository import RepositoryTextFile

_HEAD_SHA = "a" * 40
_PATH = ".github/workflows/ci.yml"
_CHECKOUT = "actions/checkout@v4"


def _source(content: str) -> RepositoryTextFile:
    if not content.lstrip().startswith("defaults:"):
        content = "defaults:\n  run:\n    shell: bash\n" + content
    return RepositoryTextFile(
        repository="example/project",
        path=_PATH,
        revision=_HEAD_SHA,
        content=content,
    )


def _requirements_context():
    evidence = DependencyChangeSourceEvidence(
        path="requirements-dev.txt",
        file_format="exact_requirement",
        extraction_method="changed_file_patch",
    )
    return RequirementsFileDependencyContext(
        repository="example/project",
        revision=_HEAD_SHA,
        normalized_package="pytest",
        source_evidence=evidence,
    )


def _constraints_context():
    evidence = DependencyChangeSourceEvidence(
        path="constraints/base.txt",
        file_format="exact_requirement",
        extraction_method="changed_file_patch",
    )
    return ConstraintsFileDependencyContext(
        repository="example/project",
        revision=_HEAD_SHA,
        normalized_package="pytest",
        source_evidence=evidence,
    )


class WorkflowDependencyEvidenceTests(unittest.TestCase):
    def test_uv_member_witness_preserves_exact_command_and_respects_selectors(self) -> None:
        lock = RepositoryTextFile(
            repository="example/project",
            path="uv.lock",
            revision=_HEAD_SHA,
            content='''version = 1
revision = 3
[manifest]
members = ["demo", "docs"]
[[package]]
name = "demo"
source = { editable = "." }
[[package]]
name = "docs"
source = { editable = "packages/docs" }
[package.dev-dependencies]
dev = [{ name = "soupsieve" }]
[[package]]
name = "soupsieve"
version = "2.8.4"
source = { registry = "https://pypi.org/simple" }
''',
        )
        project = RepositoryTextFile(
            repository=lock.repository,
            path="pyproject.toml",
            revision=_HEAD_SHA,
            content='[tool.uv.workspace]\nmembers = ["packages/docs"]\n',
        )
        context = UvLockDependencyContext(
            repository=lock.repository,
            revision=_HEAD_SHA,
            normalized_package="soupsieve",
            source_evidence=DependencyChangeSourceEvidence(
                path=lock.path,
                file_format="uv_lock",
                extraction_method="exact_base_head_files",
            ),
        )
        sources = (WorkflowProjectEnvironmentSource(context, project, lock),)
        command = "uv sync --all-packages --group DEV --all-extras"

        for suffix in ("", " --no-dev", " --no-group dev", " $UV_SYNC_FLAGS"):
            with self.subTest(suffix=suffix):
                run = command + suffix
                workflow = _source(f"""jobs:
  docs:
    steps:
      - uses: {_CHECKOUT}
      - run: {run}
""")
                consumption, = derive_project_environment_consumptions(
                    workflow, sources=sources, normalized_package="soupsieve",
                )
                if suffix:
                    self.assertEqual(consumption.state, "unresolved")
                    self.assertEqual(consumption.witness_path, ())
                else:
                    self.assertEqual(consumption.state, "supported")
                    self.assertEqual(consumption.witness_path, ("soupsieve",))
                    self.assertEqual(consumption.command, command)
                    self.assertIsNotNone(consumption.command_location)
                    self.assertIn("'packages/docs'", consumption.detail)
                    self.assertIn("group 'DEV'", consumption.detail)
                    self.assertIn("'uv.lock'", consumption.detail)

    def test_requirements_consumption_and_direct_invocation_are_separate_items(self) -> None:
        workflow = f"""jobs:
  unit:
    steps:
      - uses: {_CHECKOUT}
      - run: pip install -r requirements-dev.txt
      - run: pytest tests
"""

        result = inspect_workflow_dependency_evidence(
            _source(workflow),
            source_contexts=(_requirements_context(),),
            package="pytest",
            normalized_package="pytest",
        )

        self.assertEqual(result.job_count, 1)
        self.assertEqual(len(result.consumptions), 1)
        self.assertEqual(result.consumptions[0].state, "supported")
        self.assertEqual(result.consumptions[0].job_key, "unit")
        self.assertIsNotNone(result.consumptions[0].command_location)
        self.assertEqual(len(result.invocations), 1)
        self.assertEqual(result.invocations[0].job_key, "unit")
        self.assertIsNotNone(result.invocations[0].command_location)
        self.assertEqual(result.problems, ())

    def test_constraints_context_is_not_promoted_to_direct_install_consumption(self) -> None:
        workflow = f"""jobs:
  unit:
    steps:
      - uses: {_CHECKOUT}
      - run: |
          pip install -r constraints/base.txt
          pytest tests
"""

        result = inspect_workflow_dependency_evidence(
            _source(workflow),
            source_contexts=(_constraints_context(),),
            package="pytest",
            normalized_package="pytest",
        )

        self.assertEqual(result.consumptions, ())
        self.assertEqual(len(result.invocations), 1)

    def test_multiple_jobs_are_preserved_without_one_job_restriction(self) -> None:
        workflow = f"""jobs:
  unit:
    steps:
      - uses: {_CHECKOUT}
      - run: pip install -r requirements-dev.txt
  lint:
    steps:
      - run: ruff check .
"""

        result = inspect_workflow_dependency_evidence(
            _source(workflow),
            source_contexts=(_requirements_context(),),
            package="pytest",
            normalized_package="pytest",
        )

        self.assertEqual(result.job_count, 2)
        self.assertEqual(len(result.consumptions), 1)
        self.assertEqual(result.consumptions[0].job_key, "unit")
        self.assertEqual(result.problems, ())

    def test_other_repository_root_does_not_rebind_requirements_or_invocation(self) -> None:
        workflow = f"""jobs:
  external:
    steps:
      - uses: {_CHECKOUT}
        with:
          repository: example/other
      - run: pip install -r requirements-dev.txt
      - run: pytest tests
"""

        result = inspect_workflow_dependency_evidence(
            _source(workflow),
            source_contexts=(_requirements_context(),),
            package="pytest",
            normalized_package="pytest",
        )

        self.assertEqual(result.consumptions, ())
        self.assertEqual(result.invocations, ())
        self.assertEqual(result.problems, ())

    def test_dynamic_root_checkout_preserves_requirements_uncertainty(self) -> None:
        workflow = f"""jobs:
  dynamic:
    strategy:
      matrix:
        checkout_path: [src]
    steps:
      - uses: {_CHECKOUT}
        with:
          path: "${{{{ matrix.checkout_path }}}}"
      - run: pip install -r requirements-dev.txt
      - run: pytest tests
"""

        result = inspect_workflow_dependency_evidence(
            _source(workflow),
            source_contexts=(_requirements_context(),),
            package="pytest",
            normalized_package="pytest",
        )

        self.assertEqual(len(result.consumptions), 1)
        self.assertEqual(result.consumptions[0].state, "unresolved")
        self.assertEqual(
            result.consumptions[0].reason,
            "direct_requirements_checkout_provenance_unresolved",
        )
        self.assertEqual(result.invocations, ())

    def test_project_environment_consumption_must_match_exact_static_step(self) -> None:
        workflow = """jobs:
  docs:
    steps:
      - run: uv sync --group docs
"""
        external = StaticDependencyConsumptionEvidence(
            state="supported",
            mechanism="project_environment",
            normalized_package="soupsieve",
            workflow_path=_PATH,
            workflow_revision=_HEAD_SHA,
            job_key="docs",
            step_source_index=0,
            command="uv sync --group wrong",
            reason="selected_uv_roots_reach_changed_dependency",
            detail="synthetic selected-root reachability",
            source_path="uv.lock",
            reachability_kind="transitive",
            witness_path=("a", "soupsieve"),
        )

        result = inspect_workflow_dependency_evidence(
            _source(workflow),
            source_contexts=(),
            package="soupsieve",
            normalized_package="soupsieve",
            project_environment_consumptions=(external,),
        )

        self.assertEqual(result.consumptions, ())
        self.assertEqual(len(result.problems), 1)
        self.assertEqual(
            result.problems[0].reason,
            "project_environment_consumption_step_identity_mismatch",
        )


if __name__ == "__main__":
    unittest.main()
