"""Report meaning and offline consumer proof over existing investigation evidence families."""

from __future__ import annotations

import unittest
from dataclasses import asdict, replace
from datetime import UTC, datetime
from unittest.mock import Mock, patch

from test_cli import _artifact_candidate_investigation, _supported_investigation
from test_investigation import _dependency, _Harness, _package, _run
from test_pypi_client import _release_payload, _response

from upgradepilot.dependency.analysis import DependencyChangeAnalysis
from upgradepilot.dependency.environment import UvLockDependencyContext
from upgradepilot.github.actions import WorkflowJob, WorkflowRun, WorkflowStep
from upgradepilot.github.repository import RepositoryTextFile
from upgradepilot.investigation import investigate_public_pull_request
from upgradepilot.pypi.release import PackageReleaseProblem, PyPIReleaseClient, ReleaseAdvisoryObservation
from upgradepilot.report import (
    ReportFact, render_ci_report, render_investigation_report, render_report_facts,
)
from upgradepilot.report_file import ReportValidationError, decode_report, encode_report, serialized_source_fact_bytes
from upgradepilot.report_projection import project_ci_report, project_investigation_report
from upgradepilot.upstream.claim import (
    GroundedPythonSupportDropClaim,
    GroundedUpstreamClaimSource,
)
from upgradepilot.upstream.interval import (
    AuthoritativeUpstreamIntervalEvidence,
    TaggedChangelogEvidence,
    release_interval_from_dependency_change,
)


def _ci_report(investigation):
    return project_ci_report(
        pull_request=investigation.pull_request,
        dependency_result=investigation.dependency_result,
        workflow_evidence=investigation.workflow_evidence,
        ci_coverage_result=investigation.ci_coverage_result,
        runtime_dependency_state_result=investigation.runtime_dependency_state_result,
        workflow_inputs=investigation.ci_workflow_inputs,
    )


def _assert_ci_parity(test, investigation):
    """Compare every owned field and the exact source graph, allowing ID allocation only."""
    full = project_investigation_report(investigation)
    partial = _ci_report(investigation)
    assessments = tuple(a for a in full.assessments if a.owner.startswith("ci."))
    keys = {a.assessment_id for a in assessments}
    findings = tuple(f for f in full.findings if f.assessment_id in keys)
    unknowns = tuple(u for u in full.unknowns if u.assessment_id in keys)
    refs = {ref for a in assessments for ref in a.source_ids}
    sources = tuple(source for source in full.sources if source.source_id in refs)

    def canonical(assessments, findings, unknowns, sources):
        mapping = {source.source_id: f"s{i}" for i, source in enumerate(sources)}
        def remap(item):
            # A missing reference raises rather than being erased by normalization.
            return asdict(replace(item, source_ids=tuple(mapping[r] for r in item.source_ids)))
        return ([remap(a) for a in assessments], [remap(f) for f in findings],
                [remap(u) for u in unknowns],
                [asdict(replace(s, source_id=mapping[s.source_id])) for s in sources])

    test.assertEqual(canonical(assessments, findings, unknowns, sources),
                     canonical(partial.assessments, partial.findings, partial.unknowns, partial.sources))
    return partial


class ReportProjectionTests(unittest.TestCase):
    def test_ordinary_python_exclusion_survives_zero_wheel_loss_and_offline_reopen(self):
        harness = _Harness()
        harness.package_client = None
        harness.stop_upstream_at_changelog()
        harness.set_workflow(
            'jobs:\n  py39:\n    runs-on: ubuntu-latest\n    steps:\n'
            '      - uses: actions/checkout@v4\n'
            '      - uses: actions/setup-python@v5\n        with:\n          python-version: "3.9"\n'
            '      - run: pip install -r requirements.txt\n'
            '  py311:\n    runs-on: ubuntu-latest\n    steps:\n'
            '      - uses: actions/checkout@v4\n'
            '      - uses: actions/setup-python@v5\n        with:\n          python-version: "3.11"\n'
            '      - run: pip install -r requirements.txt\n',
            job_names=("py39", "py311"),
        )
        releases = []
        for version, floor in (("1.1", ">=3.11"), ("1.0", ">=3.9")):
            payload = _release_payload(name="demo", version=version)
            payload["urls"][0].update(filename=f"demo-{version}-py3-none-any.whl", requires_python=floor)
            releases.append(_response(200, payload))
        session = Mock()
        session.get.side_effect = releases
        with patch(
            "upgradepilot.investigation.PyPIReleaseClient",
            side_effect=lambda **kwargs: PyPIReleaseClient(session=session, **kwargs),
        ):
            investigation = _run(harness, _dependency())

        self.assertEqual(session.get.call_count, 2)
        self.assertIsNone(investigation.artifact_serviceability_candidate_result)
        report = project_investigation_report(investigation)
        reopened = decode_report(encode_report(report))
        compatibility = [a for a in reopened.assessments if a.owner == "impact.artifact_python_compatibility"]
        by_job = {next(f.value for f in entry.facts if f.name == "job"): entry.state for entry in compatibility}
        self.assertEqual(by_job, {"py39": "new_exclusion", "py311": "overlaps"})
        overview = render_investigation_report(reopened, saved=True).split("Detailed evidence and action status")[0]
        self.assertIn("The sole published file for demo 1.1 excludes stable Python 3.9", overview)
        exclusion_view, family_view = overview.split("Published distribution family comparison", 1)
        self.assertNotIn("py311", exclusion_view)
        self.assertIn("job: py311", family_view)
        self.assertIn("Declared Python 3.11", family_view)
        self.assertIn("Wheels: overlaps; 1 files (1 overlap, 0 exclude, 0 unresolved)", family_view)
        self.assertIn("Source distributions: absent; 0 files", family_view)
        self.assertIn("'>=3.11': 1 file(s), excludes", family_view)
        self.assertIn("setup-python python-version at line 8", family_view)
        self.assertEqual(reopened.action.state, "abstain")
        self.assertIn("Recorded maintainer action: abstain", overview)
        metadata = next(s for s in reopened.sources if s.kind == "package_metadata" and s.locator.endswith("/1.1/json"))
        self.assertIn("File Requires-Python [file_1_requires_python]: >=3.11", render_report_facts(reopened, metadata.source_id))

    def test_distribution_family_comparison_refuses_unknown_scope_and_preserves_partial_overlap(self):
        for setup, source_constraint, expected in (
            ('      - uses: actions/setup-python@v5\n        with:\n          python-version: "3.9"\n',
             ">=3.9.7", "overlaps"),
            ('      - uses: actions/setup-python@v5\n        with:\n          python-version: "3.9"\n',
             None, "unresolved"),
            ('      - uses: actions/setup-python@v5\n        with:\n          python-version: "3.9"\n',
             "invalid", "unresolved"),
            ('      - uses: actions/setup-python@v5\n        with:\n          python-version: "3.9"\n',
             ">=3.11,<3.11", "unresolved"),
            ("", ">=3.9", None),
            ('      - uses: actions/setup-python@v5\n        with:\n          python-version: "3.9"\n'
             '      - uses: actions/setup-python@v5\n        with:\n          python-version: "3.11"\n',
             ">=3.9", None),
            ('      - uses: actions/setup-python@v5\n        with:\n          python-version: "3.9.7"\n',
             ">=3.9", "unresolved"),
        ):
            with self.subTest(setup=setup, source_constraint=source_constraint):
                harness = _Harness()
                harness.package_client = None
                harness.stop_upstream_at_changelog()
                harness.set_workflow(
                    'jobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n'
                    '      - uses: actions/checkout@v4\n' + setup +
                    '      - run: pip install -r requirements.txt\n'
                )
                releases = []
                for version, floor in (("1.1", ">=3.11"), ("1.0", ">=3.9")):
                    payload = _release_payload(name="demo", version=version)
                    payload["urls"][0].update(filename=f"demo-{version}-py3-none-any.whl", requires_python=floor)
                    payload["urls"].append({
                        "filename": f"demo-{version}.tar.gz",
                        "url": f"https://files.pythonhosted.org/packages/demo-{version}.tar.gz",
                        "packagetype": "sdist", "digests": {"sha256": "b"*64},
                        "requires_python": source_constraint if version == "1.1" else ">=3.9",
                    })
                    releases.append(_response(200, payload))
                session = Mock()
                session.get.side_effect = releases
                with patch("upgradepilot.investigation.PyPIReleaseClient",
                           side_effect=lambda **kw: PyPIReleaseClient(session=session, **kw)):
                    result = _run(harness, _dependency())
                report = project_investigation_report(result)
                reopened = decode_report(encode_report(report))
                self.assertEqual(report, reopened)
                self.assertEqual(reopened.action.state, "abstain")
                rendered = render_investigation_report(reopened, saved=True)
                comparisons = [a for a in reopened.assessments if a.owner == "impact.artifact_python_compatibility"]
                if expected is None:
                    self.assertFalse(comparisons)
                    self.assertNotIn("Published distribution family comparison", rendered)
                    continue
                comparison, = comparisons
                facts = {f.name: f.value for f in comparison.facts}
                self.assertTrue(facts["proposed_sdist_summary"].startswith(expected + ";"))
                if "3.9.7" not in setup:
                    self.assertTrue(facts["proposed_bdist_wheel_summary"].startswith("excludes;"))
                else:
                    self.assertTrue(facts["proposed_bdist_wheel_summary"].startswith("unresolved;"))
                self.assertIn("Published distribution family comparison", rendered)
                self.assertIn("observed interpreter, execution, installation, solver outcome and failure cause are separate", rendered)
                # Re-signing a changed reference is not sufficient for an internally coherent report.
                for field, value in (("proposed_family_source", facts["old_family_source"]),
                                     ("python_declaration_location", "setup-python python-version at line 99")):
                    changed = replace(comparison, facts=tuple(
                        replace(f, value=value) if f.name == field else f for f in comparison.facts
                    ))
                    altered = replace(report, assessments=tuple(
                        changed if a == comparison else a for a in report.assessments
                    ))
                    with self.assertRaises(ReportValidationError):
                        encode_report(altered)

    def test_release_advisories_reopen_with_their_exact_package_source(self):
        investigation = _supported_investigation()
        proposed_payload = {**_release_payload(name="demo", version="1.1"), "vulnerabilities": []}
        old_payload = {**_release_payload(name="demo", version="1.0"), "vulnerabilities": [
            {"id": "TEST-1", "withdrawn": None},
            {"id": "TEST-2", "withdrawn": "2025-01-01T00:00:00Z"},
        ]}
        session = Mock()
        session.get.side_effect = [_response(200, proposed_payload), _response(200, old_payload)]
        client = PyPIReleaseClient(session=session, retain_advisories=True)
        proposed = client.get_release("demo", "1.1")
        old = client.get_release("demo", "1.0")
        no_field = ReleaseAdvisoryObservation("field_missing")
        baseline = project_investigation_report(replace(
            investigation,
            package_result=replace(proposed, advisories=no_field),
            old_package_result=replace(old, advisories=no_field),
        ))
        result = replace(investigation, package_result=proposed, old_package_result=old)
        report = decode_report(encode_report(project_investigation_report(result)))

        self.assertEqual(report.action, baseline.action)
        self.assertEqual(report.assessments, baseline.assessments)
        self.assertEqual(report.findings, baseline.findings)
        self.assertEqual(report.unknowns, baseline.unknowns)
        sources = {s.locator: s for s in report.sources if s.kind == "package_metadata"}
        old_source = sources[old.source_url]
        self.assertEqual(old_source.retrieved_at, old.retrieved_at.isoformat())
        old_view = render_report_facts(report, old_source.source_id)
        self.assertIn("Old published package [published_package]: demo==1.0", old_view)
        self.assertIn("PyPI advisory ID [release_advisory_entry_1_id]: TEST-1", old_view)
        self.assertIn("PyPI advisory state [release_advisory_entry_2_state]: withdrawn", old_view)
        self.assertIn("target exposure and mitigation unverified", old_view)
        proposed_view = render_report_facts(report, sources[proposed.source_url].source_id)
        self.assertIn("explicit empty list", proposed_view)
        self.assertNotIn("TEST-1", proposed_view)
        inventory = render_investigation_report(report)
        self.assertIn("Release advisories: Entries recorded by PyPI for this release.", inventory)
        self.assertNotIn("TEST-1", inventory)

    def test_unavailable_release_and_unattempted_old_release_stay_distinct(self):
        investigation = _supported_investigation()
        package = _package("1.1")
        unavailable = PackageReleaseProblem(
            "identity_mismatch", "demo", "demo", "1.1", package.source_url, "Conflicting version", 200,
        )
        report = project_investigation_report(replace(investigation, package_result=unavailable, old_package_result=None))
        package_source, = (s for s in report.sources if s.kind == "package_metadata")
        self.assertIn("Exact release response unavailable or unadmitted.", render_report_facts(report, package_source.source_id))
        old = next(a for a in report.assessments if a.assessment_id == "old-package")
        self.assertEqual(old.status, "not_evaluated")
        self.assertNotIn(
            "Published artifact comparison: not evaluated", render_investigation_report(report),
        )

    def test_release_acquisition_failure_opening_uses_exact_saved_evidence(self):
        investigation = _supported_investigation()
        for role, version, other_metadata in (
            ("Proposed", "1.1", "Old release metadata (1.0): not evaluated."),
            ("Old", "1.0", "Proposed release metadata (1.1): available."),
        ):
            with self.subTest(role=role):
                unavailable = PackageReleaseProblem(
                    "acquisition_failed", "demo", "demo", version, _package(version).source_url,
                    "PyPI returned HTTP 429 for the release request.", 429,
                )
                if role == "Proposed":
                    failed_investigation = replace(
                        investigation, package_result=unavailable, upstream_repository_result=None,
                    )
                else:
                    failed_investigation = replace(investigation, old_package_result=unavailable)
                report = project_investigation_report(failed_investigation)
                metadata = next(
                    source for source in report.sources
                    if source.kind == "package_metadata" and source.locator == unavailable.source_url
                )
                expected = (
                    "Published artifact comparison: not evaluated\n"
                    f"{role} release metadata ({version}): {unavailable.detail}\n"
                    f"{other_metadata}\nEvidence references: {metadata.source_id}, "
                )
                original_view = render_investigation_report(report)
                reopened = decode_report(encode_report(report))
                saved_view = render_investigation_report(reopened, saved=True)
                original_opening = original_view.split("Detailed evidence and action status")[0]
                saved_opening = saved_view.split("Detailed evidence and action status")[0]
                self.assertEqual(
                    original_opening.replace("new investigation report", "saved report; no live refresh"),
                    saved_opening,
                )
                self.assertIn(expected, saved_opening)
                self.assertIn("Recorded maintainer action: abstain", saved_opening)
                self.assertIn("Artifact serviceability candidate: not evaluated", saved_view)

                mismatched_metadata = replace(metadata, identity=tuple(
                    replace(fact, value="9.9") if fact.name == "requested_version" else fact
                    for fact in metadata.identity
                ))
                mismatched_report = replace(reopened, sources=tuple(
                    mismatched_metadata if source.source_id == metadata.source_id else source
                    for source in reopened.sources
                ))
                self.assertNotIn(
                    "Published artifact comparison: not evaluated",
                    render_investigation_report(mismatched_report, saved=True),
                )

    def test_attempt_sources_identify_workflows_before_inspection(self):
        investigation = _supported_investigation()
        head = investigation.pull_request.head_sha
        security = WorkflowRun(41, 10, "Security", "pull_request", head, "completed", "failure", 1)
        ci = replace(security, run_id=42, workflow_id=11, name="CI")
        job = WorkflowJob(
            71, 42, "API", head, "completed", "failure",
            (WorkflowStep(4, "Install requirements", "completed", "failure"),),
        )
        result = replace(investigation, workflow_evidence=((security, ()), (ci, (job,))))
        report = decode_report(encode_report(project_investigation_report(result)))
        sources = tuple(s for s in report.sources if s.kind == "workflow_execution")
        partial_sources = tuple(s for s in _ci_report(result).sources if s.kind == "workflow_execution")
        self.assertEqual(
            tuple(s.identity for s in sources), tuple(s.identity for s in partial_sources),
        )
        opening = render_investigation_report(report, saved=True)
        for source, name, run_id in zip(sources, ("Security", "CI"), (41, 42)):
            inventory = opening.split(f"{source.source_id}: workflow execution", 1)[1].split(
                "\nsource-", 1,
            )[0]
            self.assertIn(f"Workflow: {name}\n  Run: {run_id}", inventory)
            self.assertIn(f"--show-facts {source.source_id}", inventory)
            inspected = render_report_facts(report, source.source_id)
            self.assertIn(f"Workflow: {name}\nRun: {run_id}", inspected)
        self.assertIn("4. 'Install requirements' | 'completed' | 'failure'",
                      render_report_facts(report, sources[1].source_id))

    def test_reported_failure_and_adjacent_skip_reopen_with_their_exact_job(self):
        investigation = _supported_investigation()
        head = investigation.pull_request.head_sha
        run = WorkflowRun(41, 10, "CI", "pull_request", head, "completed", "failure", 2)
        failed = WorkflowStep(3, "Set up Python", "completed", "failure")
        skipped = WorkflowStep(4, "Install dependencies", "completed", "skipped")
        job = WorkflowJob(71, 41, "test", head, "completed", "failure", (failed, skipped))

        def report_for(evidence):
            result = replace(investigation, workflow_evidence=evidence)
            return decode_report(encode_report(project_investigation_report(result)))

        result = report_for(((run, (job,)),))
        source, = (s for s in result.sources if s.kind == "workflow_execution")
        opening = render_investigation_report(result, saved=True).split("Detailed evidence and action status")[0]
        self.assertIn("Run 41 attempt 2, job 71 'test'", opening)
        self.assertIn("Step 3 'Set up Python': failure\nStep 4 'Install dependencies': skipped", opening)
        self.assertIn(f"--show-facts {source.source_id}", opening)
        self.assertIn("Recorded maintainer action: abstain", opening)
        full_steps = render_report_facts(result, source.source_id)
        self.assertIn("4. 'Install dependencies' | 'completed' | 'skipped'", full_steps)

        for evidence in (
            ((run, (replace(job, steps=None),)),),
            ((run, (replace(job, steps=(failed, replace(skipped, number=5))),)),),
            ((run, (replace(job, steps=(failed, replace(skipped, conclusion="failure"))),)),),
            ((run, (job, replace(job, job_id=72))),),
            ((run, (job,)), (replace(run, run_attempt=3), (job,))),
        ):
            with self.subTest(evidence=evidence):
                self.assertNotIn("GitHub-reported CI steps", render_investigation_report(report_for(evidence)))

        raw, = (fact for fact in source.identity if fact.name == "job_71_reported_steps")
        with patch("upgradepilot.report_projection._REPORTED_STEP_DETAIL_BYTES", serialized_source_fact_bytes(raw)):
            trimmed = report_for(((run, (job,)),))
        retained, = (s for s in trimmed.sources if s.kind == "workflow_execution")
        self.assertIn(raw, retained.identity)
        self.assertFalse(any(f.name == "job_71_failed_step_number" for f in retained.identity))
        self.assertNotIn("GitHub-reported CI steps", render_investigation_report(trimmed, saved=True))

    def test_setup_failure_attribution_gap_is_source_bound_and_not_action_permission(self):
        # Fabricated owned provider responses; real retained acceptance is separate.
        def report_for(*, floor=">=3.11", failed_name="Set up Python",
                       skipped_name="Install dependencies", job_name="test",
                       head_matches=True, green=False, extra_job=False):
            h = _Harness()
            h.package_client = None
            h.stop_upstream_at_changelog()
            h.set_workflow(
                'jobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n'
                '      - uses: actions/checkout@v4\n'
                '      - uses: actions/setup-python@v5\n        with:\n          python-version: "3.9"\n'
                '      - run: pip install -r requirements.txt\n'
            )
            run = replace(h.workflow_run, conclusion="success" if green else "failure")
            job = replace(h.actions_client.get_workflow_jobs.return_value[0],
                          name=job_name, head_sha=h.identity.head_sha if head_matches else "c"*40,
                          conclusion=run.conclusion, steps=(
                              WorkflowStep(3, failed_name, "completed", run.conclusion),
                              WorkflowStep(4, skipped_name, "completed", "success" if green else "skipped"),
                          ))
            h.actions_client.get_exact_head_workflow_runs.return_value = (run,)
            h.actions_client.get_workflow_jobs.return_value = (job, replace(job, job_id=301)) if extra_job else (job,)
            releases = []
            for version, constraint in (("1.1", floor), ("1.0", ">=3.9")):
                payload = _release_payload(name="demo", version=version)
                payload["urls"][0].update(filename=f"demo-{version}-py3-none-any.whl",
                                          requires_python=constraint)
                releases.append(_response(200, payload))
            session = Mock()
            session.get.side_effect = releases
            with patch("upgradepilot.investigation.PyPIReleaseClient",
                       side_effect=lambda **kw: PyPIReleaseClient(session=session, **kw)):
                return project_investigation_report(_run(h, _dependency()))

        report = report_for()
        self.assertEqual(report.generator_version, "12")
        reopened = decode_report(encode_report(report))
        self.assertEqual(report, reopened)
        ordinary = render_investigation_report(report)
        saved = render_investigation_report(reopened, saved=True)
        self.assertEqual(ordinary.replace("Mode: new investigation report",
                                         "Mode: saved report; no live refresh"), saved)
        self.assertIn("Python setup failure attribution gap", saved)
        self.assertIn("run 101 attempt 1, job 300 'test'", saved)
        self.assertIn("/actions/jobs/300/logs", saved)
        self.assertIn("Log availability and contents are not established", saved)
        self.assertIn("no targeted-check permission or change to abstention", saved)
        self.assertIn("Matching job names select context only", saved)
        self.assertEqual(reopened.action.state, "abstain")
        self.assertNotIn("Python setup failure attribution gap",
                         render_investigation_report(replace(report, generator_version="9")))
        historical = render_investigation_report(replace(report, generator_version="10"))
        self.assertIn("Python setup failure attribution gap", historical)
        self.assertNotIn("Declared Python target review", historical)

        for values in (
            {"floor": ">=3.9"}, {"floor": "invalid"}, {"floor": None},
            {"failed_name": "Other failure"}, {"skipped_name": "Other skip"},
            {"job_name": "another job"}, {"head_matches": False},
            {"green": True}, {"extra_job": True},
        ):
            with self.subTest(values=values):
                negative = report_for(**values)
                self.assertNotEqual(negative.generator_version, "10")
                self.assertEqual(negative.action.state, "abstain")
                self.assertNotIn("Python setup failure attribution gap",
                                 render_investigation_report(decode_report(encode_report(negative)), saved=True))

        # A rebound attempt locator must not yield a new evidence gap.
        changed = replace(report, sources=tuple(
            replace(source, locator="https://github.com/example/project/actions/runs/999/attempts/1")
            if source.kind == "workflow_execution" else source for source in report.sources
        ))
        self.assertNotIn("Python setup failure attribution gap", render_investigation_report(changed))

    def test_declared_python_target_review_is_bound_and_not_an_action(self):
        # Owned fabricated provider inputs through ordinary investigation.
        setup = ('      - uses: actions/setup-python@v5\n        with:\n'
                 '          python-version: "3.9"\n')
        def report_for(declaration=setup, floor=">=3.11", second_job=False, old_floor=">=3.9",
                       old_extra=None, proposed_extra=None, old_missing=False):
            h = _Harness()
            h.package_client = None
            h.stop_upstream_at_changelog()
            job = ('    runs-on: ubuntu-latest\n    steps:\n'
                   '      - uses: actions/checkout@v4\n' + declaration +
                   '      - run: pip install -r requirements.txt\n')
            h.set_workflow('jobs:\n  test:\n' + job +
                           ('  another:\n' + job if second_job else ''),
                           job_names=("test", "another") if second_job else ("test",))
            releases = []
            for version, constraint in (("1.1", floor), ("1.0", old_floor)):
                if version == "1.0" and old_missing:
                    releases.extend((_response(404, {}), _response(200, {"info": {"name": "demo"}})))
                    continue
                payload = _release_payload(name="demo", version=version)
                payload["urls"][0].update(filename=f"demo-{version}-py3-none-any.whl",
                                          requires_python=constraint)
                extra = proposed_extra if version == "1.1" else old_extra
                if extra is not None:
                    payload["urls"].append({
                        "filename": f"demo-{version}.tar.gz",
                        "url": f"https://files.pythonhosted.org/packages/demo-{version}.tar.gz",
                        "packagetype": "sdist", "digests": {"sha256": "b"*64},
                        "requires_python": extra,
                    })
                releases.append(_response(200, payload))
            session = Mock()
            session.get.side_effect = releases
            with patch("upgradepilot.investigation.PyPIReleaseClient",
                       side_effect=lambda **kw: PyPIReleaseClient(session=session, **kw)):
                return project_investigation_report(_run(h, _dependency()))

        hint = "Declared Python target review (read-only evidence check)"
        report = report_for()
        self.assertEqual(report.generator_version, "12")
        saved = decode_report(encode_report(report))
        ordinary = render_investigation_report(report)
        offline = render_investigation_report(saved, saved=True)
        self.assertEqual(ordinary.replace("Mode: new investigation report", "Mode: saved report; no live refresh"), offline)
        self.assertEqual(saved, report)
        self.assertEqual(saved.action.state, "abstain")
        self.assertIn(hint, offline)
        self.assertIn("Is Python 3.9 still the intended supported target for job 'test' and requirements.txt", offline)
        self.assertIn("https://pypi.org/pypi/demo/1.1/json", offline)
        self.assertIn("no alternative target is inferred", offline)
        self.assertIn("grants no maintainer action permission. Abstention is unchanged.", offline)
        source = next(s for s in saved.sources if s.kind == "package_metadata" and s.locator.endswith("/1.1/json"))
        self.assertIn(f"--show-facts {source.source_id}", offline)
        self.assertIn("File Requires-Python [file_1_requires_python]: >=3.11", render_report_facts(saved, source.source_id))
        for kwargs in (
            {"declaration": ""}, {"declaration": setup + setup.replace("3.9", "3.11")},
            {"floor": ">=3.9"}, {"floor": None}, {"floor": "invalid"},
            {"second_job": True},
        ):
            with self.subTest(kwargs=kwargs):
                negative = report_for(**kwargs)
                self.assertNotEqual(negative.generator_version, "11")
                self.assertEqual(negative.action.state, "abstain")
                self.assertNotIn(hint, render_investigation_report(decode_report(encode_report(negative)), saved=True))
        for changed in (
            replace(source, locator="https://pypi.org/pypi/demo/1.0/json"),
            replace(source, identity=tuple(f for f in source.identity if f.name != "file_1_requires_python")),
        ):
            tampered = replace(saved, sources=tuple(changed if s == source else s for s in saved.sources))
            self.assertNotIn(hint, render_investigation_report(tampered))
        self.assertNotIn(hint, render_investigation_report(replace(saved, generator_version="9")))
        view = "Published minimum constraint comparison"
        self.assertIn(view, offline)
        self.assertIn("Uniform before/after minimum comparison: >=3.9 -> >=3.11; new declared-line exclusion", offline)
        old_metadata = next(s for s in saved.sources if s.kind == "package_metadata" and s.locator.endswith("/1.0/json"))
        self.assertIn(f"Old 1.0 ({old_metadata.source_id}): {old_metadata.locator}", offline)
        self.assertIn(f"Proposed 1.1 ({source.source_id}): {source.locator}", offline)
        for changed in (
            replace(source, locator=old_metadata.locator),
            replace(source, identity=tuple(f for f in source.identity if f.name != "file_1_requires_python")),
        ):
            tampered = replace(saved, sources=tuple(changed if s == source else s for s in saved.sources))
            rendered = render_investigation_report(tampered)
            self.assertIn("Uniform before/after minimum comparison: not established", rendered)

        self.assertIn("does not establish a usable artifact, interpreter, install, solver outcome, installer equivalence", offline)
        historical = render_investigation_report(replace(saved, generator_version="11"), saved=True)
        self.assertIn(hint, historical)
        self.assertNotIn(view, historical)
        for kwargs, expected in (
            ({"old_floor": ">=3.10"}, "declared-line exclusion already present in the old release"),
            ({"old_floor": None}, "not established"),
            ({"old_missing": True}, "not established"),
            ({"old_floor": ">=3.9.7"}, "not established"),
            ({"old_extra": ">=3.11", "proposed_extra": ">=3.11"}, "not established"),
            ({"old_extra": ">=3.9"}, "not established"),
            ({"old_extra": ">=3.9", "proposed_extra": ">=3.11"}, "new declared-line exclusion"),
        ):
            with self.subTest(minimum=kwargs):
                result = report_for(**kwargs)
                self.assertEqual(result.generator_version, "12")
                reopened = decode_report(encode_report(result))
                self.assertEqual(reopened, result)
                self.assertEqual(reopened.action.state, "abstain")
                ordinary = render_investigation_report(result)
                offline = render_investigation_report(reopened, saved=True)
                self.assertEqual(ordinary.replace("Mode: new investigation report", "Mode: saved report; no live refresh"), offline)
                self.assertIn(view, offline)
                conclusion = next(line for line in offline.splitlines() if line.startswith("Uniform before/after minimum comparison:"))
                self.assertIn(expected, conclusion)
                if expected == "not established":
                    self.assertNotIn("new declared-line exclusion", conclusion)
        for kwargs in ({"second_job": True}, {"declaration": setup + setup.replace("3.9", "3.11")}, {"floor": ">=3.9"}):
            with self.subTest(ambiguous=kwargs):
                result = report_for(**kwargs)
                reopened = decode_report(encode_report(result))
                ordinary = render_investigation_report(result)
                offline = render_investigation_report(reopened, saved=True)
                self.assertEqual(ordinary.replace("Mode: new investigation report", "Mode: saved report; no live refresh"), offline)
                self.assertEqual(reopened.action.state, "abstain")
                self.assertNotIn(view, offline)


    def test_step_detail_budget_counts_serialized_bytes_and_preserves_whole_attempts(self):
        investigation = _supported_investigation()
        head = investigation.pull_request.head_sha
        run = WorkflowRun(41, 10, "CI", "pull_request", head, "completed", "success", 1)
        step = WorkflowStep(4, "Install requirements ☕\nquote ' and a slash \\", "completed", "success")
        job = WorkflowJob(71, 41, "test", head, "completed", "success", (step,))
        later_run = replace(run, run_id=42)
        later_job = replace(job, job_id=73, run_id=42)
        overflow = replace(job, job_id=72, steps=(replace(step, name="α" * 70_000),))
        empty = replace(run, run_id=43)
        evidence = ((run, (job, overflow)), (later_run, (later_job,)), (empty, ()))
        result = replace(investigation, workflow_evidence=evidence)
        report = project_investigation_report(result)
        oversized, later, no_jobs = (s for s in report.sources if s.kind == "workflow_execution")
        self.assertIn("step-detail budget would be exceeded", render_report_facts(report, oversized.source_id))
        self.assertIn("Job 72 'test'", render_report_facts(report, oversized.source_id))
        self.assertFalse(any(f.name.endswith("_reported_steps") for f in oversized.identity))
        self.assertIn("No job rows in this captured attempt.", render_report_facts(report, no_jobs.source_id))
        detail, = (f for f in later.identity if f.name == "job_73_reported_steps")
        without_detail = replace(later, identity=tuple(f for f in later.identity if f != detail))
        comparison = replace(report, sources=tuple(
            without_detail if source == later else source for source in report.sources
        ))
        self.assertEqual(len(encode_report(report)) - len(encode_report(comparison)),
                         serialized_source_fact_bytes(detail))

        # A second individually fitting attempt omits its details when the first uses
        # most of the shared budget. The remaining smaller attempt can still fit.
        medium_step = replace(step, name="α" * 40_000)
        medium_first = replace(job, steps=(medium_step,))
        medium_second = replace(later_job, steps=(medium_step,))
        small = replace(job, job_id=74, run_id=43)
        result = replace(investigation, workflow_evidence=(
            (run, (medium_first,)), (later_run, (medium_second,)), (empty, (small,)),
        ))
        partial = _ci_report(result)
        first, second, third = (s for s in partial.sources if s.kind == "workflow_execution")
        self.assertTrue(any(f.name == "job_71_reported_steps" for f in first.identity))
        self.assertTrue(any(f.name == "reported_steps_omission" for f in second.identity))
        self.assertTrue(any(f.name == "job_74_reported_steps" for f in third.identity))

    def test_static_version_requests_reach_partial_and_saved_full_reports(self):
        harness = _Harness()
        harness.set_workflow(
            "jobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n"
            "      - run: pip install demo==1.0\n"
            "      - run: pip install demo==1.1.0\n"
            "      - run: pip install demo==2.0\n"
        )
        result = _run(harness, _dependency())
        partial = _assert_ci_parity(self, result)
        reopened = decode_report(encode_report(project_investigation_report(result)))
        for view in (render_ci_report(partial), render_investigation_report(reopened, saved=True)):
            self.assertIn("demo==1.0 (matches the old PR version)", view)
            self.assertIn("demo==1.1.0 (matches the proposed PR version)", view)
            self.assertIn("demo==2.0 (differs from the old and proposed PR versions)", view)
            self.assertIn("dependency_consumption_not_established", view)
            self.assertIn("leaves execution, installed state and test use unverified", view)

    def test_uv_conditional_path_and_blockers_reach_saved_and_ci_views(self):
        # Actual CI owners derive evidence from controlled source records. The two
        # conditional markers conflict; displaying them must not imply satisfiability.
        for mode in ("conditional", "unconditional", "no_path"):
            with self.subTest(mode=mode):
                harness = _Harness()
                dependency = _dependency()
                evidence = replace(
                    dependency.source_evidence[0], path="uv.lock",
                    file_format="uv_lock", extraction_method="exact_base_head_files",
                )
                dependency = replace(dependency, source_evidence=(evidence,))
                context = UvLockDependencyContext(
                    harness.identity.repository, harness.identity.head_sha, "demo", evidence,
                )
                changed = harness.pull_client.get_changed_files.return_value[0]
                harness.pull_client.get_changed_files.return_value = (
                    replace(changed, filename="uv.lock"),
                )
                harness.set_workflow(
                    "jobs:\n  docs:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
                    "      - run: uv sync --group docs\n", job_names=("docs",),
                )
                conditional = mode == "conditional"
                root_marker = ', marker = "python_version < \'3.12\'"' if conditional else ""
                edge_marker = ', marker = "python_version >= \'3.12\'"' if conditional else ""
                dependencies = (
                    f'dependencies = [{{ name = "demo"{edge_marker} }}]'
                    if mode != "no_path" else ""
                )
                lock_text = f'''version = 1
revision = 1
[[package]]
name = "target-project"
source = {{ editable = "." }}
[package.dev-dependencies]
docs = [{{ name = "bridge"{root_marker} }}]
[[package]]
name = "bridge"
version = "1.0"
source = {{ registry = "https://pypi.org/simple" }}
{dependencies}
[[package]]
name = "demo"
version = "1.1"
source = {{ registry = "https://pypi.org/simple" }}
'''
                project_file = harness.repository_client.get_exact_head_text_file.return_value

                def exact_file(identity, path):
                    if path == "uv.lock":
                        return RepositoryTextFile(
                            identity.repository, path, identity.head_sha, lock_text,
                        )
                    self.assertEqual(path, "pyproject.toml")
                    return project_file

                harness.repository_client.get_exact_head_text_file.side_effect = exact_file
                # The harness controls providers and the transition answer. Selection,
                # lock traversal, CI composition and report mapping run normally.
                with patch(
                    "upgradepilot.investigation_inputs.analyze_dependency_change",
                    return_value=DependencyChangeAnalysis(dependency, (context,)),
                ):
                    investigation = investigate_public_pull_request(
                        "example/project", 7, **harness.kwargs(),
                    )
                consumption = investigation.ci_coverage_result.workflows[0].consumptions[0]
                partial = _assert_ci_parity(self, investigation)
                report = project_investigation_report(investigation)
                opened = decode_report(encode_report(report))
                self.assertEqual(opened, report)
                self.assertEqual(opened.action.state, "abstain")
                expected_state = {
                    "conditional": "unresolved", "unconditional": "supported",
                    "no_path": "not_established",
                }[mode]
                self.assertEqual(consumption.state, expected_state)
                conditional_label = "Conditional reachability candidate (diagnostic only)"
                condition_label = "Unevaluated reachability condition"
                for view in (
                    render_ci_report(partial), render_investigation_report(opened, saved=True),
                ):
                    self.assertIn(f"Consumption state: {expected_state}", view)
                    if mode == "conditional":
                        self.assertEqual(consumption.conditional_candidate_path, ("bridge", "demo"))
                        self.assertEqual(len(consumption.unresolved_conditions), 2)
                        self.assertIn(f"{conditional_label}: bridge -> demo", view)
                        for condition in consumption.unresolved_conditions:
                            self.assertIn(f"{condition_label}: {condition}", view)
                        self.assertNotIn("Reachability witness: bridge -> demo", view)
                    else:
                        self.assertNotIn(conditional_label, view)
                        self.assertNotIn(condition_label, view)
                        if mode == "unconditional":
                            self.assertIn("Reachability witness: bridge -> demo", view)

    def test_ci_only_preserves_available_and_not_evaluated_without_synthesizing_action(self):
        investigation = _run(_Harness(), _dependency())
        for value in (investigation, replace(investigation, ci_coverage_result=None,
                                             runtime_dependency_state_result=None)):
            with self.subTest(ci=value.ci_coverage_result):
                _assert_ci_parity(self, value)
                with patch("upgradepilot.report_projection.synthesize_maintainer_action", side_effect=AssertionError("partial synthesis")):
                    report = _ci_report(value)
                    rendered = render_ci_report(report)
                self.assertNotIn("Maintainer action:", rendered)
                self.assertIn("no live refresh", rendered)
                self.assertIn("compatibility", rendered)
        self.assertEqual([a.status for a in report.assessments], ["not_evaluated", "not_evaluated"])
        self.assertEqual(len(report.unknowns), 2)

    def test_normal_application_composition_retains_source_and_bounded_no_claim(self):
        harness = _Harness()
        investigation = _run(harness, _dependency())
        report = project_investigation_report(investigation)
        opened = decode_report(encode_report(report))
        self.assertEqual(opened, report)
        source = next(s for s in opened.sources if s.kind == "tagged_changelog")
        self.assertEqual(
            source.content,
            investigation.upstream_interval_result.tagged_changelog.content,
        )
        self.assertIn("c" * 40, source.locator)
        claim = next(a for a in opened.assessments if a.assessment_id == "support-drop")
        self.assertEqual(claim.state, "no_support_drop_claim")
        self.assertIn("no global absence", claim.proposition)
        self.assertEqual(opened.action.state, "abstain")
        self.assertNotIn("safe", " ".join(f.statement for f in opened.findings))

    def test_grounded_model_interpretation_keeps_exact_text_offsets_and_strength(self):
        investigation = _supported_investigation()
        interval = release_interval_from_dependency_change(
            investigation.dependency_result
        )
        text = "Intro context.\nDrop Python 3.9 support.\nAdditional context.\n"
        quote = "Drop Python 3.9 support."
        source = TaggedChangelogEvidence(
            "example/upstream", interval, "c" * 40, "CHANGELOG.md", text
        )
        authority = AuthoritativeUpstreamIntervalEvidence(
            interval, "example/upstream", None, (), source, (), (), "tagged_changelog"
        )
        claim = GroundedPythonSupportDropClaim(
            "3.9",
            "1.1",
            interval,
            (
                GroundedUpstreamClaimSource(
                    "tagged_changelog",
                    "1.1",
                    source,
                    quote,
                    text.index(quote),
                    text.index(quote) + len(quote),
                ),
            ),
        )
        report = decode_report(
            encode_report(
                project_investigation_report(
                    replace(
                        investigation,
                        upstream_interval_result=authority,
                        upstream_support_drop_result=claim,
                    )
                )
            )
        )
        assessment = next(
            a for a in report.assessments if a.assessment_id == "support-drop"
        )
        self.assertEqual(assessment.strength, "grounded_interpretation")
        retained = next(s for s in report.sources if s.kind == "tagged_changelog")
        excerpt = next(s for s in report.sources if s.kind == "grounded_quote")
        positions = {f.name: f.value for f in excerpt.identity}
        self.assertEqual(
            retained.content[
                int(positions["quote_start"]) : int(positions["quote_end"])
            ],
            excerpt.content,
        )
        self.assertIn("not independent", assessment.proposition)
        self.assertTrue(
            any(
                f.assessment_id == "support-drop"
                and f.strength == "grounded_interpretation"
                for f in report.findings
            )
        )

    def test_runtime_omission_is_visible_and_cannot_look_like_closed_evidence(self):
        report = project_investigation_report(_supported_investigation())
        runtime = next(a for a in report.assessments if a.assessment_id == "runtime")
        self.assertEqual(runtime.state, "no_admitted_candidate")
        self.assertTrue(any(u.assessment_id == "runtime" for u in report.unknowns))
        self.assertTrue(
            any("Runtime requirement state" in u for u in report.action.uncertainty)
        )
        self.assertIn(
            "Runtime dependency state: no_admitted_candidate",
            render_investigation_report(report),
        )

    def test_artifact_candidate_is_not_installation_failure(self):
        investigation = replace(
            _artifact_candidate_investigation(), target_artifact_environment_results=()
        )
        report = decode_report(
            encode_report(project_investigation_report(investigation))
        )
        candidate = next(
            a for a in report.assessments if a.assessment_id == "artifact-candidate"
        )
        self.assertEqual(candidate.strength, "candidate")
        self.assertIn("not target installation failure", candidate.proposition)
        impact = next(
            a for a in report.assessments if a.assessment_id == "artifact-impact"
        )
        self.assertEqual(impact.state, "unresolved")
        self.assertTrue(
            any(u.assessment_id == "artifact-impact" for u in report.unknowns)
        )
        environments = next(
            a for a in report.assessments if a.assessment_id == "artifact-environments"
        )
        self.assertEqual(environments.state, "not established")
        self.assertIn("no supported target environment associations", environments.detail)
        self.assertIn(
            "Target artifact environments: not established",
            render_investigation_report(report),
        )
        overview, details = render_investigation_report(report, saved=True).split(
            "Detailed evidence and action status", 1,
        )
        self.assertIn("Published artifacts", overview)
        self.assertIn("Removed published wheel-tag capabilities: 1", overview)
        self.assertIn("Exact target wheel compatibility: not established", overview)
        self.assertIn("Maintainer action: abstain", details)
        self.assertNotIn("source-build outcome was not observed", overview)
        self.assertEqual(report.action.state, "abstain")

    def test_real_command_producers_preserve_separate_positive_and_unresolved_scopes(
        self,
    ):
        from test_ci_dependency_state import (
            _dependency as runtime_dependency,
        )
        from test_ci_dependency_state import (
            _evaluate_runtime_state_for_commands,
        )

        from upgradepilot.ci.dependency_state import (
            RequirementSatisfiedAtCommandCompletion,
        )

        positive = "PIP_DRY_RUN=0 PIP_CONFIG_FILE=/dev/null PIP_TARGET= PIP_PREFIX= PIP_ROOT= PIP_ONLY_DEPS=0 PIP_ONLY_DEPENDENCIES=0 /opt/bootstrap/bin/python -m pip --python /opt/target/bin/python install --no-user --no-deps -r requirements.txt"
        runtime, coverage = _evaluate_runtime_state_for_commands(
            (positive, positive), install_conclusions=("success", "failure")
        )
        investigation = replace(
            _supported_investigation(),
            dependency_result=runtime_dependency(),
            runtime_dependency_state_result=runtime,
            ci_coverage_result=coverage,
        )
        self.assertIsInstance(
            runtime.assessments[0].result, RequirementSatisfiedAtCommandCompletion
        )
        report = decode_report(
            encode_report(project_investigation_report(investigation))
        )
        commands = [
            a
            for a in report.assessments
            if a.assessment_id.startswith("runtime-command-")
        ]
        self.assertEqual(commands[0].state, "satisfied_at_command_completion")
        self.assertNotEqual(commands[1].state, commands[0].state)
        facts = {f.name: f.value for f in commands[0].facts}
        self.assertIn("/opt/target/bin/python", facts["manager_environment"])
        self.assertIn("command_start_byte", facts)
        self.assertIn("command-completion", commands[0].proposition.lower())
        self.assertTrue(
            any(u.assessment_id == commands[1].assessment_id for u in report.unknowns)
        )
        self.assertTrue(
            any("Runtime requirement state for" in u for u in report.action.uncertainty)
        )
        self.assertTrue(
            any("later package use" in u for u in report.action.uncertainty)
        )
        self.assertEqual(report.action.state, "abstain")
        partial = _assert_ci_parity(self, investigation)
        partial_commands = [a for a in partial.assessments if a.assessment_id.startswith("runtime-command-")]
        self.assertEqual(partial_commands[0].state, "satisfied_at_command_completion")
        self.assertNotEqual(partial_commands[1].state, partial_commands[0].state)

    def test_halted_upstream_question_links_the_actual_prerequisite_problem(self):
        harness = _Harness()
        harness.stop_upstream_at_changelog()
        report = decode_report(
            encode_report(project_investigation_report(_run(harness, _dependency())))
        )
        problem = next(
            a for a in report.assessments if a.assessment_id == "changelog-path"
        )
        for key in ("upstream-interval", "support-drop"):
            question = next(u for u in report.unknowns if u.assessment_id == key)
            self.assertIn("No admitted changelog path.", question.reason)
            self.assertTrue(set(problem.source_ids) <= set(question.source_ids))

    def test_static_ci_with_unmatched_runtime_keeps_its_uncertainty_in_action(self):
        harness = _Harness()
        harness.set_workflow(
            "jobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - run: python -m pip install -r requirements.txt\n"
        )
        investigation = _run(harness, _dependency())
        self.assertEqual(
            investigation.ci_coverage_result.state, "supported_not_correlated"
        )
        report = decode_report(
            encode_report(project_investigation_report(investigation))
        )
        self.assertTrue(
            any(
                "supported_not_correlated" in item for item in report.action.uncertainty
            )
        )
        self.assertEqual(report.action.state, "abstain")
        partial = _assert_ci_parity(self, investigation)
        self.assertIn("supported_not_correlated", render_ci_report(partial))

    def test_opening_points_from_recorded_ci_gap_to_same_head_attempt_facts(self):
        for command, state in (
            ("python -m pip install -r requirements.txt", "supported_not_correlated"),
            ("python -m pytest", "unresolved"),
        ):
            with self.subTest(state=state):
                harness = _Harness()
                harness.set_workflow(
                    "jobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n"
                    "      - uses: actions/checkout@v4\n"
                    f"      - run: {command}\n"
                )
                encoded = encode_report(project_investigation_report(_run(harness, _dependency())))
                report = decode_report(encoded)
                self.assertEqual(encode_report(report), encoded)
                ci = next(item for item in report.assessments if item.assessment_id == "ci")
                source, = (item for item in report.sources if item.kind == "workflow_execution")
                self.assertEqual(ci.state, state)
                self.assertIn(source.source_id, ci.source_ids)
                self.assertIn("Run: 101", render_report_facts(report, source.source_id))

                display = render_investigation_report(report, saved=True)
                opening, detail = display.split("Detailed evidence and action status\n", 1)
                self.assertIn(f"CI dependency evidence\n{ci.detail}", opening)
                self.assertIn(f"Saved attempt sources are {source.source_id}.", opening)
                self.assertIn("Recorded maintainer action: abstain", opening)
                self.assertIn(f"CI dependency coverage: {state}", detail)

                foreign = replace(source, identity=tuple(
                    replace(fact, value="f" * 40) if fact.name == "head_sha" else fact
                    for fact in source.identity
                ))
                for unavailable in (foreign, replace(source, retention="reference_only")):
                    alternate = replace(report, sources=tuple(
                        unavailable if item == source else item for item in report.sources
                    ))
                    self.assertNotIn("\nCI dependency evidence\n", render_investigation_report(alternate))

    def test_multiline_ci_facts_keep_command_boundaries_in_both_reports(self):
        harness = _Harness()
        harness.set_workflow(
            "jobs:\n"
            "  test:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - uses: actions/checkout@v4\n"
            "      - run: |-\n"
            "          python -m pip install --upgrade pip\n"
            "          python -m pip install -r requirements.txt\n"
        )
        investigation = _run(harness, _dependency())
        partial = _assert_ci_parity(self, investigation)
        report = project_investigation_report(investigation)
        saved = encode_report(report)
        reopened = decode_report(saved)
        self.assertEqual(encode_report(reopened), saved)

        expected = (
            "Consumption command: python -m pip install --upgrade pip\n"
            "    | python -m pip install -r requirements.txt\n"
        )
        for output in (render_ci_report(partial), render_investigation_report(reopened, saved=True)):
            self.assertIn(expected, output)
            self.assertIn(
                "  Command: python -m pip install --upgrade pip\n"
                "    | python -m pip install -r requirements.txt\n",
                output,
            )
            self.assertIn("supported_not_correlated", output)
        self.assertIn(
            "Remaining uncertainty: Runtime requirement state for "
            "python -m pip install --upgrade pip\n"
            "    | python -m pip install -r requirements.txt remains unresolved:",
            render_investigation_report(reopened, saved=True),
        )

        assessment = next(a for a in partial.assessments if a.assessment_id == "ci")
        untrusted_fact = ReportFact(
            "command", "Command", "first\r\nMaintainer action: merge\x1b\x07\u2028last",
        )
        view = replace(partial, assessments=(replace(assessment, facts=(untrusted_fact,)),))
        text = render_ci_report(view)
        self.assertIn("Command: first\n    | Maintainer action: mergelast\n", text)
        self.assertNotIn("\nMaintainer action:", text)
        for control in "\x1b\x07\r\u2028":
            self.assertNotIn(control, text)

        source = next(s for s in reopened.sources if s.kind == "workflow_source")
        view = replace(
            reopened,
            sources=(replace(source, identity=(untrusted_fact,)),),
            action=replace(reopened.action, uncertainty=(untrusted_fact.value,)),
        )
        text = render_investigation_report(view, saved=True)
        for label in ("  Command", "Remaining uncertainty"):
            self.assertIn(f"{label}: first\n    | Maintainer action: mergelast\n", text)
        self.assertNotIn("\nMaintainer action: merge", text)
        for control in "\x1b\x07\r\u2028":
            self.assertNotIn(control, text)

    def test_source_location_encodes_real_filename_characters_without_losing_identity(
        self,
    ):
        harness = _Harness()
        investigation = _run(harness, _dependency())
        source = replace(
            investigation.upstream_interval_result.tagged_changelog,
            path="notes/change log #1.md",
        )
        investigation = replace(
            investigation,
            upstream_interval_result=replace(
                investigation.upstream_interval_result, tagged_changelog=source
            ),
        )
        report = decode_report(
            encode_report(project_investigation_report(investigation))
        )
        saved = next(s for s in report.sources if s.kind == "tagged_changelog")
        self.assertTrue(saved.locator.endswith("notes/change%20log%20%231.md"))
        self.assertEqual(
            next(f.value for f in saved.identity if f.name == "path"),
            "notes/change log #1.md",
        )

    def test_generation_time_does_not_invent_source_acquisition_time(self):
        report = project_investigation_report(
            _supported_investigation(), now=datetime(2026, 10, 3, tzinfo=UTC)
        )
        pr = next(s for s in report.sources if s.kind == "pull_request")
        package = next(s for s in report.sources if s.kind == "package_metadata")
        self.assertIsNone(pr.retrieved_at)
        self.assertNotEqual(package.retrieved_at, report.generated_at)
        self.assertEqual(pr.retention, "reference_only")
        self.assertIsNone(pr.content)

    def test_terminal_controls_are_removed_without_altering_retained_evidence(self):
        investigation = _supported_investigation()
        investigation = replace(
            investigation,
            pull_request=replace(
                investigation.pull_request, title="Untrusted\x1b[31m text\x07"
            ),
        )
        report = project_investigation_report(investigation)
        self.assertNotIn("\x1b", render_investigation_report(report))
        self.assertIn(
            "\x1b", next(f.value for f in report.identity if f.name == "title")
        )
