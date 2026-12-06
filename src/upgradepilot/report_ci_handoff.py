"""Compare recorded declared-job correspondence in one exact retained CI attempt.

This is a report consumer, never a CI evaluator. No association is made from
names, missing jobs, or a source in the other capture.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import quote

from .report import InvestigationReport, ReportAssessment, ReportFact, ReportSource, _ci_job_scope
from .report_identity import captured_proposal, compare_captured_proposals
from .repository_path import repository_relative_parts


class CIHandoffUnavailable(ValueError):
    """Comparable CI scope is not established."""


class MissingJobNameFacts(CIHandoffUnavailable):
    """Attempt contains job facts but lacks the corresponding recorded names."""

    def __init__(self, attempt: ReportSource, job_ids: tuple[str, ...]):
        super().__init__("Recorded attempt job identity fields are incomplete.")
        self.attempt = attempt
        self.job_ids = job_ids


@dataclass(frozen=True, slots=True)
class JobScope:
    source_index: str
    job: str
    kind: str
    slot: str
    coordinates: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class JobObservation:
    assessment_id: str
    state: str
    reason: str
    job_id: str | None = None
    status: str | None = None
    conclusion: str | None = None

    @property
    def observed_fields(self) -> tuple[str | None, ...]:
        # Assessment IDs are report-local locators, not cross-capture identity.
        return self.state, self.reason, self.job_id, self.status, self.conclusion


@dataclass(frozen=True, slots=True)
class CapturedAttempt:
    workflow: ReportSource
    attempt: ReportSource
    scope: tuple[str, str, str]  # path, run ID, attempt
    coverage: ReportAssessment


@dataclass(frozen=True, slots=True)
class Capture(CapturedAttempt):
    unknown_questions: tuple[str, ...]
    jobs: dict[JobScope, JobObservation]
    unassigned: tuple[JobObservation, ...]


def _facts(facts: tuple[ReportFact, ...]) -> dict[str, str]:
    result = {fact.name: fact.value for fact in facts}
    if len(result) != len(facts):
        raise CIHandoffUnavailable("Duplicate recorded facts.")
    return result


def _positive(value: str) -> bool:
    return re.fullmatch(r"[1-9][0-9]*", value) is not None


def _index(value: str) -> bool:
    return re.fullmatch(r"0|[1-9][0-9]*", value) is not None


def _linked(report: InvestigationReport, assessment: ReportAssessment,
            expected: set[str]) -> dict[str, str]:
    """Require the ordinary producer record and exactly the named input links."""
    sources = [s for s in report.sources if s.source_id in assessment.source_ids]
    producers = [s for s in sources if s.kind == "producer_assessment"]
    facts = _facts(assessment.facts)
    if (len(producers) != 1 or len(sources) != len(assessment.source_ids)
            or set(assessment.source_ids) != {producers[0].source_id, *expected}
            or producers[0].method != assessment.owner
            or producers[0].identity[3:] != assessment.facts
            or _facts(producers[0].identity) != dict(
                facts, assessment_id=assessment.assessment_id,
                state=assessment.state, reason=assessment.reason)):
        raise CIHandoffUnavailable("CI producer or required source links are inconsistent.")
    return facts


def captured_workflow_attempt(report: InvestigationReport, repository: str, head: str) -> CapturedAttempt:
    """Admit the single linked ordinary workflow/attempt, independently of job scope."""
    try:
        return _captured_workflow_attempt(report, repository, head)
    except (KeyError, ValueError) as exc:
        if isinstance(exc, CIHandoffUnavailable):
            raise
        raise CIHandoffUnavailable("Required CI scope facts absent or invalid.") from exc


def _captured_workflow_attempt(report: InvestigationReport, repository: str, head: str) -> CapturedAttempt:
    attempts = [s for s in report.sources if s.kind == "workflow_execution"]
    workflows = [a for a in report.assessments if a.assessment_id.startswith("ci-workflow-")]
    if len(attempts) > 1 or len(workflows) > 1:
        raise CIHandoffUnavailable("Unavailable or mixed scope: multiple recorded workflows/attempts.")
    if not attempts or not workflows:
        raise CIHandoffUnavailable("Unavailable or mixed scope: required recorded workflow/attempt missing.")
    attempt = attempts[0]
    run = _facts(attempt.identity)
    run_id, attempt_id = run["run_id"], run["run_attempt"]
    if (attempt.retention != "selected_facts"
            or attempt.method != "exact-head run and captured-attempt jobs acquisition"
            or not _positive(run_id) or not _positive(attempt_id)
            or run.get("head_sha") != head
            or attempt.locator != f"https://github.com/{repository}/actions/runs/{run_id}/attempts/{attempt_id}"):
        raise CIHandoffUnavailable("Exact recorded attempt scope is inconsistent.")
    workflow_assessment = workflows[0]
    workflow_sources = [s for s in report.sources
                        if s.source_id in workflow_assessment.source_ids and s.kind == "workflow_source"]
    if len(workflow_sources) != 1:
        raise CIHandoffUnavailable("Workflow declaration scope is unavailable or mixed.")
    workflow = workflow_sources[0]
    static = _facts(workflow.identity)
    path = static["path"]
    if (not repository_relative_parts(path) or static.get("revision") != head
            or workflow.method != "static workflow interpretation"
            or workflow.locator != f"https://github.com/{repository}/blob/{head}/{quote(path, safe='/')}"):
        raise CIHandoffUnavailable("Exact workflow source scope is inconsistent.")
    links = {attempt.source_id, workflow.source_id}
    coverage, = (a for a in report.assessments if a.assessment_id == "ci")
    if (coverage.owner, coverage.status, workflow_assessment.owner, workflow_assessment.status) != (
            "ci.dependency_exercise", "available", "ci.dependency_exercise", "available"):
        raise CIHandoffUnavailable("Recorded CI coverage is unavailable or unsupported.")
    _linked(report, coverage, {attempt.source_id})
    _linked(report, workflow_assessment, links)
    return CapturedAttempt(workflow, attempt, (path, run_id, attempt_id), coverage)


def captured_ci_scope(report: InvestigationReport, captured: CapturedAttempt) -> Capture:
    """Check the existing declared-instance scope, using this report's admitted attempt."""
    try:
        return _captured_ci_scope(report, captured)
    except (KeyError, ValueError) as exc:
        if isinstance(exc, CIHandoffUnavailable):
            raise
        raise CIHandoffUnavailable("Required CI scope facts absent or invalid.") from exc


def _captured_ci_scope(report: InvestigationReport, captured: CapturedAttempt) -> Capture:
    workflow, attempt = captured.workflow, captured.attempt
    path, run_id, attempt_id = captured.scope
    run = _facts(attempt.identity)
    head = run["head_sha"]
    links = {attempt.source_id, workflow.source_id}
    raw_ids = {m[1] for key in run if (m := re.fullmatch(r"job_([1-9][0-9]*)_name", key))}
    job_fact_ids = {m[1] for key in run if (m := re.fullmatch(
        r"job_([1-9][0-9]*)_(?:head_sha|status|conclusion|steps)", key))}
    if raw_ids != job_fact_ids:
        # Preserve the refusal; describe only the strictly missing-name case.
        if raw_ids < job_fact_ids:
            raise MissingJobNameFacts(attempt, tuple(sorted(job_fact_ids - raw_ids)))
        raise CIHandoffUnavailable("Recorded attempt job identity fields are incomplete.")
    if run.get("captured_job_count") != str(len(raw_ids)):
        raise CIHandoffUnavailable("Recorded attempt job inventory is incomplete.")
    jobs = {}
    assigned = set()
    slots = set()
    unassigned = []
    for row in report.assessments:
        if not row.assessment_id.startswith("ci-job-instance-"):
            continue
        if row.owner != "ci.workflow_runtime_correlation":
            raise CIHandoffUnavailable("Unsupported declared-job producer.")
        facts = _linked(report, row, links)
        if (facts.get("run_id"), facts.get("run_attempt")) != (run_id, attempt_id):
            raise CIHandoffUnavailable("Mixed declared-job attempt scope.")
        observed = None
        if row.state in {"associated", "unassigned"}:
            job_id = facts["runtime_job_id"]
            status, conclusion = facts["runtime_status"], facts["runtime_conclusion"]
            if (job_id not in raw_ids or job_id in assigned
                    or run.get(f"job_{job_id}_head_sha") != head):
                raise CIHandoffUnavailable("Reported job identity is inconsistent.")
            if (run.get(f"job_{job_id}_name") != facts["runtime_job_name"]
                    or run.get(f"job_{job_id}_status") != status
                    or run.get(f"job_{job_id}_conclusion") != conclusion):
                raise CIHandoffUnavailable("Reported job lifecycle facts disagree.")
            assigned.add(job_id)
            observed = JobObservation(row.assessment_id, row.state, row.reason, job_id, status, conclusion)
        if row.state == "unassigned":
            if row.status != "problem" or any(k in facts for k in ("job_source_index", "static_job", "expansion_slot")):
                raise CIHandoffUnavailable("Mixed unassigned job scope.")
            assert observed is not None
            unassigned.append(observed)
            continue
        scope = _ci_job_scope(facts, run)
        if (scope is None or not _index(scope[2]) or scope[3] not in {"matrix", "ordinary"}
                or not _index(scope[4]) or not facts.get("static_job")):
            raise CIHandoffUnavailable("Declared instance scope unavailable or unresolved; not comparable.")
        coordinates = tuple((f.label, f.value) for f in row.facts
                            if re.fullmatch(r"coordinate_[1-9][0-9]*", f.name))
        coordinate_names = [f.name for f in row.facts
                            if f.name.startswith("coordinate_")]
        if (scope[3] == "matrix" and not coordinates
                or scope[3] == "ordinary" and coordinates
                or coordinate_names != [f"coordinate_{i}" for i in range(1, len(coordinates) + 1)]
                or len({name for name, _ in coordinates}) != len(coordinates)):
            raise CIHandoffUnavailable("Declared instance coordinates incomplete.")
        key = JobScope(scope[2], facts["static_job"], scope[3], scope[4], coordinates)
        if (key.source_index, key.slot) in slots:
            raise CIHandoffUnavailable("Duplicate declared instance scope.")
        slots.add((key.source_index, key.slot))
        if (row.state, row.status, row.reason) == ("associated", "available", "source_defined_job_correspondence"):
            assert observed is not None
            jobs[key] = observed
        elif (row.state, row.status) == ("unresolved", "problem") and not any(
                name.startswith("runtime_") for name in facts):
            jobs[key] = JobObservation(row.assessment_id, row.state, row.reason)
        else:
            raise CIHandoffUnavailable("Unsupported declared-job observation.")
    if not jobs or not any(k.kind == "matrix" for k in jobs):
        raise CIHandoffUnavailable("Unavailable or legacy scope: no retained matrix instance records.")
    if assigned != raw_ids:
        raise CIHandoffUnavailable("Reported job inventory is not closed by the recorded scope.")
    return Capture(workflow, attempt, (path, run_id, attempt_id), captured.coverage,
                   tuple(u.question for u in report.unknowns if u.assessment_id == "ci"),
                   jobs, tuple(unassigned))


def compare_ci_captures(left: InvestigationReport, right: InvestigationReport) -> tuple[Capture, Capture]:
    """Gate on exact proposal first, then admit matching *recorded* CI scopes."""
    a, b = captured_proposal(left), captured_proposal(right)
    identity = compare_captured_proposals(a, b)
    if identity.state != "same captured proposal":
        raise CIHandoffUnavailable(f"Proposal identity gate: {identity.state}. {identity.detail}")
    captures = []
    for label, report in (("Left", left), ("Right", right)):
        try:
            captures.append(captured_ci_scope(
                report, captured_workflow_attempt(report, a.target.repository, a.target.head_sha)))
        except (KeyError, ValueError) as exc:
            detail = str(exc) if isinstance(exc, CIHandoffUnavailable) else "Required CI scope facts absent or invalid."
            raise CIHandoffUnavailable(f"{label}: {detail}") from exc
    first, second = captures
    if first.scope != second.scope or first.jobs.keys() != second.jobs.keys():
        raise CIHandoffUnavailable("Incompatible observed scope: workflow, attempt or declared instances differ.")
    left_raw, right_raw = _facts(first.attempt.identity), _facts(second.attempt.identity)
    for key in left_raw.keys() & right_raw.keys():
        if re.fullmatch(r"job_[1-9][0-9]*_name", key) and left_raw[key] != right_raw[key]:
            raise CIHandoffUnavailable("Incompatible observed scope: reported job identity differs.")
    for scope in first.jobs:
        x, y = first.jobs[scope], second.jobs[scope]
        if x.job_id and y.job_id and x.job_id != y.job_id:
            raise CIHandoffUnavailable("Incompatible observed scope: associated job IDs differ for one instance.")
    left_ids = {v.job_id: k for k, v in first.jobs.items() if v.job_id}
    right_ids = {v.job_id: k for k, v in second.jobs.items() if v.job_id}
    if any(left_ids[i] != right_ids[i] for i in left_ids.keys() & right_ids.keys()):
        raise CIHandoffUnavailable("Incompatible observed scope: job ID has different declared origins.")
    return first, second


def describe_observation(observation: JobObservation) -> str:
    if observation.state == "associated":
        label = ("explicit skipped" if (observation.status, observation.conclusion) == ("completed", "skipped")
                 else "associated reported job")
        return f"{label} {observation.job_id} ({observation.status} / {observation.conclusion})"
    if observation.state == "unassigned":
        label = ("explicit skipped" if (observation.status, observation.conclusion) == ("completed", "skipped")
                 else "reported job")
        return (f"{label} {observation.job_id} ({observation.status} / {observation.conclusion}); "
                f"declared origin unresolved ({observation.reason})")
    if observation.reason == "runtime_job_evidence_missing":
        return "job evidence missing/unavailable for this declared instance (runtime_job_evidence_missing)"
    return f"declared/runtime correspondence unresolved ({observation.reason})"
