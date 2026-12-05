"""Shared, framework-independent investigation report and deterministic human rendering.

``report_projection.project_investigation_report`` supplies this record from typed domain
results. ``report_file`` encodes/validates it; reopening reconstructs only these records.
No rendering or decoding operation acquires evidence or grants action permission.
Source content can be richer than the displayed summary, enabling non-rendering consumers.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from urllib.parse import quote


@dataclass(frozen=True, slots=True)
class ReportFact:
    name: str
    label: str
    value: str


@dataclass(frozen=True, slots=True)
class ReportSource:
    source_id: str
    kind: str
    locator: str | None
    identity: tuple[ReportFact, ...]
    method: str
    retrieved_at: str | None
    retention: str
    content: str | None
    limitation: str


@dataclass(frozen=True, slots=True)
class ReportAssessment:
    assessment_id: str
    topic: str
    owner: str
    state: str
    status: str
    reason: str
    detail: str
    proposition: str
    strength: str
    source_ids: tuple[str, ...]
    facts: tuple[ReportFact, ...]
    limitations: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReportFinding:
    assessment_id: str
    statement: str
    strength: str
    source_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReportUnknown:
    assessment_id: str
    question: str
    reason: str
    source_ids: tuple[str, ...]
    consequence: str


@dataclass(frozen=True, slots=True)
class ReportAction:
    state: str
    reasons: tuple[str, ...]
    uncertainty: tuple[str, ...]
    limitations: tuple[str, ...]
    claim_limits: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class InvestigationReport:
    report_id: str
    generated_at: str
    generator_version: str
    product_version: str | None
    auth_mode: str
    production_limits: tuple[str, ...]
    identity: tuple[ReportFact, ...]
    assessments: tuple[ReportAssessment, ...]
    findings: tuple[ReportFinding, ...]
    unknowns: tuple[ReportUnknown, ...]
    action: ReportAction
    sources: tuple[ReportSource, ...]
    preservation_limits: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CIReport:
    """CI-only presentation of owned results; no synthetic whole-result or action.

    Uses the same assessment/source records as InvestigationReport. Native material
    identities and historical retention gaps belong to the caller's capture boundary.
    This is an internal view, not a new saved-report file format.
    """

    identity: tuple[ReportFact, ...]
    assessments: tuple[ReportAssessment, ...]
    findings: tuple[ReportFinding, ...]
    unknowns: tuple[ReportUnknown, ...]
    sources: tuple[ReportSource, ...]
    limits: tuple[str, ...]


def render_investigation_report(
    report: InvestigationReport, *, saved: bool = False
) -> str:
    """Describe exactly the record supplied; saved mode never refreshes its contents."""
    # The selected-workflow presentation has its own new renderer revision.
    # Other profiles retain their existing presentation and version.
    selected_view = _selected_install_gap_lines(report.assessments, report.sources)
    family_view = _distribution_family_python_overview(report.assessments)
    setup_gap = _setup_failure_gap_overview(report) if report.generator_version in {"10", "11", "12"} else []
    target_review = _declared_python_review_hint(report) if report.generator_version in {"11", "12"} else []
    floor_transition = _uniform_python_floor_transition(report) if report.generator_version == "12" else []
    renderer_version = "24" if floor_transition else "23" if target_review else "22" if setup_gap else "21" if family_view else "20" if selected_view else "19"
    lines = ["UpgradePilot public pull-request evidence"]
    lines.append(
        "Mode: saved report; no live refresh"
        if saved
        else "Mode: new investigation report"
    )
    lines.extend(
        (
            f"Report: {report.report_id}",
            f"Generated at: {report.generated_at}",
            f"Recorded generator version: {report.generator_version}; renderer version: {renderer_version}",
            f"Product version: {report.product_version or 'not recorded'}",
        )
    )
    lines.extend(f"{fact.label}: {fact.value}" for fact in report.identity)
    overview = _first_view_lines(report, selected_gap=selected_view, family_view=family_view, setup_gap=setup_gap, target_review=target_review, floor_transition=floor_transition)
    # An unsupported dependency transition has no normal overview, but the
    # explicitly selected refusal still deserves its own evidence-gap view.
    lines.extend(overview or selected_view)
    lines.extend(_assessment_lines(
        report.assessments, report.unknowns,
        pr_description_cue=_pr_description_cue(report, saved=saved),
    ))
    lines.extend(("", f"Maintainer action: {report.action.state}"))
    lines.extend(f"Action reason: {reason}" for reason in report.action.reasons)
    for uncertainty in report.action.uncertainty:
        lines.extend(_labeled_display_lines("Remaining uncertainty", uncertainty))
    lines.extend(f"Action limitation: {value}" for value in report.action.limitations)
    lines.extend(f"Claim limit: {value}" for value in report.action.claim_limits)
    lines.extend(_source_lines(report.sources))
    if any(source.retention == "retained_text" for source in report.sources):
        lines.append(
            "Inspect retained source text with --open-report PATH --show-source SOURCE_ID. "
            "For a new investigation, first save explicitly with --save-report PATH."
        )
    lines.extend(("", "Report limits"))
    lines.extend(report.production_limits + report.preservation_limits)
    return _display_lines(lines)


def _pr_description_cue(report: InvestigationReport, *, saved: bool) -> tuple[str, ...]:
    """Direct the reader to recorded PR text without interpreting its contents."""

    sources = [source for source in report.sources if source.kind == "pull_request"]
    if len(sources) != 1:
        return ()
    source = sources[0]
    states = [fact.value for fact in source.identity if fact.name == "description_state"]
    if source.retention != "retained_text" or states != ["retained"] or not (source.content or "").strip():
        return ()
    inspection = "Inspect with" if saved else "Save with --save-report PATH, then inspect with"
    return (
        "",
        "Retained PR description is available. PR-authored or copied text remains unverified as upstream evidence.",
        f"{inspection} --open-report PATH --show-source {source.source_id}.",
    )


def _first_view_lines(
    report: InvestigationReport, *, selected_gap: list[str], family_view: list[str],
    setup_gap: list[str], target_review: list[str], floor_transition: list[str],
) -> list[str]:
    """Group recorded assessments for a quick read while leaving full detail below."""
    assessments = {item.assessment_id: item for item in report.assessments}
    dependency = assessments.get("dependency")
    if dependency is None or (dependency.status, dependency.state) != ("available", "supported"):
        return []
    transition = {fact.name: fact.value for fact in dependency.facts}
    if (len(transition) != len(dependency.facts)
            or not all(transition.get(name) for name in ("package", "old_version", "proposed_version"))):
        return []

    adapter_calls = assessments.get("caller-signature-adapter-calls")
    sections = []
    if adapter_calls is not None and adapter_calls.owner == "caller_signature.acquisition":
        sections = _shared_adapter_call_overview(report, adapter_calls, transition)
    if not sections:
        sections = _signature_overview(report, transition)
        if adapter_calls is not None and adapter_calls.owner == "caller_signature.acquisition":
            sections.extend(("", "Adapter call source acquisition", adapter_calls.detail, _evidence_refs(adapter_calls)))
    sections.extend(_ranked_adapter_overview(report, assessments.get("caller-signature-sample-python")))
    sections.extend(_ci_log_overview(report))
    ci = assessments.get("ci")
    if ci is not None and (ci.status, ci.state) == ("problem", "acquisition_failed"):
        sections.extend(("", "Partial investigation report", ci.detail, _evidence_refs(ci)))
    sections.extend(_ci_command_overview(report, ci))
    reported_steps = _ci_reported_step_overview(report, ci)
    sections.extend(reported_steps)
    ci_gap = _ci_dependency_gap_overview(report, ci) if not reported_steps else []
    sections.extend(ci_gap)
    selected = assessments.get("selected-workflow-declaration")
    if selected is not None and selected.owner == "ci.selected_workflow":
        sections.extend(("", "Declared in workflow" if selected.state == "declared" else "Selected workflow declaration: unresolved"))
        for fact in selected.facts:
            sections.extend(_labeled_display_lines(fact.label, fact.value))
        sections.extend((selected.reason, *selected.limitations, _evidence_refs(selected)))
        sections.extend(selected_gap)
    python_compatibility = _artifact_python_compatibility_overview(report.assessments)
    sections.extend(python_compatibility)
    sections.extend(family_view)
    sections.extend(target_review)
    sections.extend(floor_transition)
    sections.extend(setup_gap)
    artifact = assessments.get("artifact-candidate")
    if artifact is not None and (artifact.status, artifact.state) == ("available", "established"):
        sections.extend(_artifact_overview(artifact, assessments, report.unknowns))
    elif (artifact is not None and artifact.owner == "impact.artifact_serviceability"
          and (artifact.status, artifact.state) == ("not_evaluated", "not evaluated")):
        failure = _artifact_release_failure_overview(report, assessments, transition)
        if failure:
            sections.extend(failure)
            action_line = f"Recorded maintainer action: {report.action.state}"
            if action_line not in sections:
                sections.append(action_line)

    support = assessments.get("support-drop")
    tag = assessments.get("tag")
    # A failed tag belongs in this section only when the support assessment cites it.
    if (support is not None and support.status == "not_evaluated"
            and tag is not None and tag.status == "problem"
            and tag.source_ids and tag.source_ids[0] in support.source_ids):
        sections.extend((
            "", "Upstream support evaluation: not evaluated",
            f"{tag.topic}: {tag.detail}",
            _evidence_refs(tag, support),
        ))

    if not sections:
        return []
    action_line = f"Recorded maintainer action: {report.action.state}"
    if (python_compatibility or family_view or reported_steps or ci_gap or selected is not None) and action_line not in sections:
        sections.append(action_line)
    return [
        "", "Review at a glance",
        f"Update: {transition['package']} {transition['old_version']} -> {transition['proposed_version']}",
        *sections,
        "", "Detailed evidence and action status",
    ]


def _selected_install_gap_lines(
    assessments: tuple[ReportAssessment, ...], sources: tuple[ReportSource, ...],
) -> list[str]:
    """Explain a missing selected install witness using recorded evidence only.

    This is a presentation of the existing assessment and its exact source
    references, not a new domain assessment. In particular a separate CI
    success, a static command, or a reference-only locator cannot establish
    the selected step's consumed input. Native-only views may lack CI detail.
    """
    by_id = {item.assessment_id: item for item in assessments}
    selected = by_id.get("selected-workflow-declaration")
    if selected is None or selected.owner != "ci.selected_workflow":
        return []
    ci = by_id.get("ci")
    source = next((item for item in sources
                   if item.source_id in selected.source_ids and item.kind == "workflow_source"), None)
    facts = {fact.name: fact.value for fact in selected.facts}
    lines = [
        "", "Selected install evidence gap",
        f"Selected scope: {facts.get('repository', 'not recorded')} @ {facts.get('workflow_revision', 'not recorded')}",
        f"Workflow: {facts.get('workflow_path', 'not recorded')}; static job: {facts.get('static_job', 'not recorded')}",
    ]
    if source is not None and source.retention == "retained_text":
        lines.append(f"Present: original selected workflow text ({source.source_id}).")
    elif source is not None:
        lines.append(f"Present: exact selected workflow reference only ({source.source_id}); no retained text.")
    else:
        lines.append("Present: selected workflow identity; source record not available in this view.")
    declared = selected.state == "declared"
    if declared:
        lines.append(
            f"Present: static install declaration for {facts.get('dependency_path', 'unrecorded input')}; "
            f"YAML run line {facts.get('run_line', 'not recorded')}."
        )
    else:
        lines.append(f"Declaration not established: {selected.reason}.")
    if ci is not None:
        lines.append(f"Recorded CI assessment (PR-wide): {ci.state} / {ci.reason}.")
    else:
        lines.append("PR-wide CI assessment: not delivered in this view.")

    # Disposition is from the selected observer; do not infer any runtime
    # association from unrelated CI rows or guess why a source was not read.
    reason = selected.reason
    if declared:
        missing = "No exact-head run/attempt/job install-step witness binds this declared command to its actual input."
        next_observation = (
            "A public exact-head run and exact attempt/job install-step record identifying the executed command "
            "and actual input path plus content identity at execution (digest or equivalent recorded binding)."
        )
    elif reason == "exact_head_ci_present":
        missing = "The recorded run inventory prevented the static fallback; the selected job-to-install-step/input link is not established by this selection."
        next_observation = (
            "A specific retained exact-head run, attempt and job with an install-step observation identifying "
            "the executed command and consumed input identity."
        )
    elif reason == "ci_inventory_unresolved":
        missing = "Exact-head run inventory unresolved; the static fallback was not admitted."
        next_observation = (
            "A completed public exact-head run inventory, then an exact attempt/job install-step record "
            "binding the executed command to its input, if available."
        )
    elif reason in {"dependency_change_unsupported", "dependency_source_unsupported", "ambiguous_dependency_source"}:
        missing = "The selected dependency transition or input scope is not admitted for this declaration check."
        next_observation = (
            "An unambiguous supported exact dependency transition and source scope; then a public exact-job "
            "install-step record identifying the actual input."
        )
    elif source is None or source.retention != "retained_text":
        missing = "Selected exact-head workflow text unavailable or not retained; no declaration/input link established."
        next_observation = (
            "The exact selected workflow text at the recorded head/path, plus an exact-job install-step "
            "record identifying the actual input at execution."
        )
    else:
        missing = "Retained workflow text does not establish one admitted install occurrence for the selected job."
        next_observation = (
            "An unambiguous selected job/install occurrence and an exact-job install-step record, or an independent exact-job record "
            "identifying the executed command and actual input at execution."
        )
    lines.extend((
        f"Missing or unresolved link: {missing}",
        f"Next evidence needed: {next_observation}",
        "Required binding: actual run/attempt/job/step, executed command, actual input path and content identity at execution (digest or equivalent recorded binding).",
        "Not established by this view: actual checkout, execution-to-input binding, installed version, environment completeness, solver outcome or failure cause.",
        "Evidence request only; not a maintainer recommendation or a finding of failure.",
        _evidence_refs(selected, ci) if ci is not None else _evidence_refs(selected),
    ))
    return lines


def _ci_dependency_gap_overview(
    report: InvestigationReport, ci: ReportAssessment | None,
) -> list[str]:
    """Surface the recorded coverage limit with inspectable attempts at the report head."""
    if ci is None or ci.owner != "ci.dependency_exercise" or ci.status != "available":
        return []
    if (ci.state, ci.reason) not in {
        ("supported_not_correlated", "successful_exact_head_ci_with_static_dependency_consumption"),
        ("unresolved", "dependency_consumption_not_established"),
    }:
        return []

    head = next((fact.value for fact in report.identity if fact.name == "head_sha"), None)
    if not head:
        return []
    refs = set(ci.source_ids)
    attempts = [
        source.source_id for source in report.sources
        if source.source_id in refs
        and (source.kind, source.retention) == ("workflow_execution", "selected_facts")
        and any(fact.name == "head_sha" and fact.value == head for fact in source.identity)
    ]
    if not attempts:
        return []

    displayed = ", ".join(attempts[:3])
    lines = [
        "", "CI dependency evidence", ci.detail,
        "Inspect one captured attempt with --open-report PATH --show-facts SOURCE_ID.",
        f"Saved attempt sources include {displayed}." if len(attempts) > 3
        else f"Saved attempt sources are {displayed}.",
    ]
    if len(attempts) > 3:
        lines.append("More captured attempts are listed in the detailed evidence sources.")
    return lines


def _ci_reported_step_overview(report: InvestigationReport, ci: ReportAssessment | None) -> list[str]:
    """Display the producer's saved step pair within its exact reported job."""
    attempts = [source for source in report.sources if source.kind == "workflow_execution"]
    if ci is None or len(attempts) != 1:
        return []
    source, = attempts
    if source.retention != "selected_facts" or source.source_id not in ci.source_ids:
        return []
    facts = {fact.name: fact.value for fact in source.identity}
    head = next((fact.value for fact in report.identity if fact.name == "head_sha"), None)
    if (not head or len(facts) != len(source.identity) or "reported_steps_omission" in facts
            or (facts.get("head_sha"), facts.get("status"), facts.get("conclusion"),
                facts.get("captured_job_count")) != (head, "completed", "failure", "1")):
        return []
    job_ids = [match[1] for key in facts if (match := re.fullmatch(r"job_([1-9][0-9]*)_name", key))]
    if len(job_ids) != 1:
        return []
    job_id, = job_ids
    prefix = f"job_{job_id}_"
    if (facts.get(prefix + "head_sha"), facts.get(prefix + "status"),
            facts.get(prefix + "conclusion")) != (head, "completed", "failure"):
        return []
    job, rows, failed, skipped = (facts.get(prefix + field, "") for field in (
        "name", "reported_steps", "failed_step_name", "skipped_step_name",
    ))
    run, attempt = (facts.get(field, "") for field in ("run_id", "run_attempt"))
    failed_number, skipped_number = (
        facts.get(prefix + field, "") for field in ("failed_step_number", "skipped_step_number")
    )
    if not all((job, rows, failed, skipped)) or not all(
        re.fullmatch(r"[1-9][0-9]*", number) for number in (run, attempt, failed_number, skipped_number)
    ):
        return []
    # Check the saved summary still names retained rows, without parsing legacy row text.
    expected_rows = {
        f"{failed_number}. {failed!r} | 'completed' | 'failure'",
        f"{skipped_number}. {skipped!r} | 'completed' | 'skipped'",
    }
    if not expected_rows.issubset(rows.split("\n")):
        return []

    return [
        "", "GitHub-reported CI steps",
        f"Run {run} attempt {attempt}, job {job_id} {job!r}",
        f"Step {failed_number} {failed!r}: failure",
        f"Step {skipped_number} {skipped!r}: skipped",
        "Scope: reported step outcomes for this job. Failure cause and dependency command execution require separate evidence.",
        f"Inspect the captured attempt with --open-report PATH --show-facts {source.source_id}.",
    ]


def _setup_failure_gap_overview(report: InvestigationReport) -> list[str]:
    """Contrast an exact reported setup/skip pair with independent static exclusion.

    The missing log is a locator, not an observed source or an admitted check.
    Matching display/job names select context only: no runtime-origin correlation
    is inferred, and a currently available log is not assumed.
    """
    assessments = {a.assessment_id: a for a in report.assessments}
    dependency, ci = assessments.get("dependency"), assessments.get("ci")
    if (dependency is None or (dependency.owner, dependency.status, dependency.state)
            != ("dependency.change", "available", "supported")
            or ci is None or (ci.owner, ci.status, ci.state)
            != ("ci.dependency_exercise", "available", "no_successful_ci")
            or "ci-job-log" in assessments or report.action.state != "abstain"
            or not _ci_reported_step_overview(report, ci)):
        return []
    source, = (s for s in report.sources if s.kind == "workflow_execution")
    facts = {f.name: f.value for f in source.identity}
    identity = {f.name: f.value for f in report.identity}
    repo, head = identity.get("repository", ""), identity.get("head_sha", "")
    if (not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)
            or not re.fullmatch(r"[0-9a-f]{40}", head)):
        return []
    run, attempt = facts["run_id"], facts["run_attempt"]
    expected = f"https://github.com/{repo}/actions/runs/{run}/attempts/{attempt}"
    if source.locator != expected:
        return []
    job_id, = (m[1] for key in facts if (m := re.fullmatch(r"job_([1-9][0-9]*)_name", key)))
    prefix = f"job_{job_id}_"
    failed, skipped = facts[prefix + "failed_step_number"], facts[prefix + "skipped_step_number"]
    if (facts[prefix + "failed_step_name"], facts[prefix + "skipped_step_name"]) != (
        "Set up Python", "Install dependencies",
    ) or int(skipped) != int(failed) + 1:
        return []
    job = facts[prefix + "name"]
    candidates = []
    for item in report.assessments:
        if (item.owner, item.status, item.state) != (
            "impact.artifact_python_compatibility", "available", "new_exclusion",
        ):
            continue
        scope = {f.name: f.value for f in item.facts}
        if (len(scope) != len(item.facts) or scope.get("job") != job
                or scope.get("proposed_result") != "excludes"
                or not scope.get("python") or not scope.get("python_declaration_location")):
            continue
        path, sep, revision = scope.get("workflow", "").rpartition(" @ ")
        if not path or not sep or revision != head:
            continue
        workflow_locator = f"https://github.com/{repo}/blob/{head}/{quote(path, safe='/')}"
        matching = [s for s in report.sources if s.source_id in item.source_ids
                    and s.kind == "workflow_source" and s.locator == workflow_locator
                    and all({f.name: f.value for f in s.identity}.get(k) == scope.get(k)
                            for k in ("workflow", "job", "python", "dependency_source",
                                      "python_declaration_location"))]
        metadata = [s for s in report.sources if s.kind == "package_metadata"
                    and s.source_id == scope.get("proposed_family_source")
                    and s.source_id in item.source_ids]
        # The static coverage and the declared Python comparison must refer to
        # the same workflow locator, not merely a similarly named job.
        coverage = [a for a in report.assessments if a.owner == "ci.dependency_exercise"
                    and a.assessment_id.startswith("ci-workflow-")
                    and source.source_id in a.source_ids
                    and any(s.source_id in a.source_ids and s.kind == "workflow_source"
                            and s.locator == workflow_locator for s in report.sources)]
        if len(matching) == len(metadata) == len(coverage) == 1:
            candidates.append((scope, matching[0], metadata[0]))
    if len(candidates) != 1:
        return []
    scope, workflow, metadata = candidates[0]
    return [
        "", "Python setup failure attribution gap",
        f"Exact head {head}; run {run} attempt {attempt}, job {job_id} {job!r}.",
        f"Reported step {failed} failed; following step {skipped} was skipped ({source.source_id}).",
        f"Separately, {scope['workflow']} declares Python {scope['python']} "
        f"({workflow.source_id}); the proposed release metadata excludes that line ({metadata.source_id}).",
        "Matching job names select context only; the static declaration is not proof of the executed step or interpreter.",
        f"Missing observation: diagnostic text scoped to failed step {failed} in this exact job.",
        f"Historical attempt reference: {expected}",
        f"Candidate job-log locator (not captured here): https://api.github.com/repos/{repo}/actions/jobs/{job_id}/logs",
        "Log availability and contents are not established by this report.",
        "A diagnostic identifying a setup problem would explain that reported failure only; "
        "a different diagnostic would redirect failure attribution. Missing, ambiguous or unbound text leaves cause unresolved.",
        "The published Python exclusion remains independent; the skipped step does not prove an install or resolver failure.",
        "Evidence gap only; no targeted-check permission or change to abstention.",
        f"Inspect retained attempt facts with --open-report PATH --show-facts {source.source_id}.",
    ]


def _ci_command_overview(
    report: InvestigationReport, ci: ReportAssessment | None
) -> list[str]:
    """Summarize one attempt whose commands share an exact outcome and package-state limit."""

    if ci is None or (ci.status, ci.state) != ("available", "supported_runtime_correlated"):
        return []
    sources = [
        item for item in report.sources
        if item.source_id in ci.source_ids and item.kind == "workflow_execution"
    ]
    if len(sources) != 1 or sources[0].retention != "selected_facts":
        return []
    source = sources[0]
    attempt = {fact.name: fact.value for fact in source.identity}
    head = next((fact.value for fact in report.identity if fact.name == "head_sha"), None)
    if (len(attempt) != len(source.identity) or not head or attempt.get("head_sha") != head
            or (attempt.get("status"), attempt.get("conclusion")) != ("completed", "success")):
        return []

    jobs = {}
    job_ids = set()
    for item in report.assessments:
        if not item.assessment_id.startswith("ci-job-instance-"):
            continue
        facts = {fact.name: fact.value for fact in item.facts}
        scope = _ci_job_scope(facts, attempt)
        job_id = facts.get("runtime_job_id", "")
        job_name = facts.get("runtime_job_name", "").strip()
        if (len(facts) != len(item.facts) or scope is None or scope in jobs
                or source.source_id not in item.source_ids
                or (item.status, item.state) != ("available", "associated")
                or not re.fullmatch(r"[1-9][0-9]*", job_id) or job_id in job_ids
                or not job_name or attempt.get(f"job_{job_id}_name") != job_name
                or attempt.get(f"job_{job_id}_head_sha") != head
                or (facts.get("runtime_status"), facts.get("runtime_conclusion")) != ("completed", "success")
                or (attempt.get(f"job_{job_id}_status"), attempt.get(f"job_{job_id}_conclusion"))
                != ("completed", "success")):
            return []
        job_ids.add(job_id)
        jobs[scope] = facts
    if attempt.get("captured_job_count") != str(len(jobs)):
        return []

    counts = Counter()
    steps: dict[str, list[str]] = {}
    commands = set()
    limits = set()
    for item in report.assessments:
        if not item.assessment_id.startswith("runtime-command-"):
            continue
        facts = {fact.name: fact.value for fact in item.facts}
        scope = _ci_job_scope(facts, attempt)
        job = jobs.get(scope)
        command = _ci_command_excerpt(facts)
        step = facts.get("runtime_step_number", "")
        detail = facts.get("blocking_evidence_detail")
        # A successful workflow can contain an unresolved command. Group only
        # explicitly supported observations with the same package-state limit.
        if (len(facts) != len(item.facts) or job is None or command is None
                or source.source_id not in item.source_ids or facts.get("revision") != head
                or (item.status, item.state, item.reason)
                != ("problem", "unresolved", "manager_environment_needs_lower_source_evidence")
                or (facts.get("execution_state"), facts.get("execution_reason"))
                != ("supported", "exact_command_execution_supported")
                or facts.get("blocking_dimension") != "manager_environment" or not detail
                or not re.fullmatch(r"[1-9][0-9]*", step)
                or not job.get(f"step_{step}", "").endswith(" | completed | success")):
            return []
        job_id = job["runtime_job_id"]
        rows = attempt.get(f"job_{job_id}_reported_steps", "").splitlines()
        step_rows = [row for row in rows if row.startswith(f"{step}. ")]
        if len(step_rows) != 1 or not step_rows[0].endswith(" | 'completed' | 'success'"):
            return []
        counts[scope] += 1
        commands.add(command)
        limits.add(detail)
        steps.setdefault(step, []).append(f"{job['runtime_job_name']} (job {job_id})")
    if (len(commands) != 1 or len(limits) != 1
            or any(job.get("requirements_candidates") !=
                   (str(counts[scope]) if counts[scope] else "no admitted candidate")
                   for scope, job in jobs.items())
            or any(count != 1 for count in counts.values())):
        return []

    lines = [
        "",
        "CI command execution",
        f"Run {attempt['run_id']} attempt {attempt['run_attempt']}: "
        f"{len(counts)} successful scoped command observations",
        f"Command: {next(iter(commands))}",
    ]
    preview_limit = 8  # Bound the opening; full per-job evidence follows.
    remaining = preview_limit
    for step, labels in steps.items():
        if not remaining:
            break
        lines.append(f"Step {step}: " + "; ".join(labels[:remaining]))
        remaining -= min(remaining, len(labels))
    if len(counts) > preview_limit:
        lines.append(f"{len(counts) - preview_limit} more command observations in the detailed evidence.")
    if len(jobs) > len(counts):
        lines.append(f"Associated jobs with no admitted command observation: {len(jobs) - len(counts)}.")
    lines.extend((
        "Installed version: unresolved for these observations; the effective pip environment is unknown.",
        f"Inspect the recorded jobs and steps with --open-report PATH --show-facts {source.source_id}.",
        f"Recorded maintainer action: {report.action.state}",
    ))
    return lines


def _ci_job_scope(facts: dict[str, str], attempt: dict[str, str]) -> tuple[str, ...] | None:
    scope = tuple(facts.get(name, "") for name in (
        "run_id", "run_attempt", "job_source_index", "job_kind", "expansion_slot"
    ))
    if (not all(scope) or scope[:2] != (attempt.get("run_id"), attempt.get("run_attempt"))
            or not all(re.fullmatch(r"[1-9][0-9]*", value) for value in scope[:2])):
        return None
    return scope


def _ci_command_excerpt(facts: dict[str, str]) -> str | None:
    """Recover the admitted byte span inside a possibly multi-command script."""

    try:
        start, end = int(facts["command_start_byte"]), int(facts["command_end_byte"])
        script = facts["command"].encode()
        if not 0 <= start < end <= len(script):
            return None
        command = script[start:end].decode().strip()
    except (KeyError, ValueError):
        return None
    return command if len(command.splitlines()) == 1 else None


def _ci_log_overview(report: InvestigationReport) -> list[str]:
    witness = next(
        (item for item in report.assessments if item.assessment_id == "ci-job-log"),
        None,
    )
    if witness is None:
        return []
    facts = {fact.name: fact.value for fact in witness.facts}
    header = ["", "Selected historical CI job log (independent recorded observation)"]
    if witness.status != "available":
        return [*header, f"CI log: {witness.state}; {witness.reason}",
                "This does not establish a matching runtime cause."]
    return [
        *header,
        f"Run {facts.get('run_id', 'unknown')} attempt {facts.get('run_attempt', 'unknown')}, "
        f"job {facts.get('job_id', 'unknown')}",
        f"Observed error text: {facts.get('error_excerpt', 'not recorded')}",
        f"Installation-summary token: {facts.get('install_token', 'not recorded')} "
        "(log text only, not direct imported-module proof)",
        "Link to analyzed source: not established as loaded code; "
        "upgrade-caused regression: not established.",
        _evidence_refs(witness),
    ]


def _signature_overview(
    report: InvestigationReport, transition: dict[str, str],
) -> list[str]:
    roles = {"old_dependency": "old_version", "proposed_dependency": "proposed_version"}
    witnesses = {role: [] for role in roles}
    locations: set[tuple[str, str, str]] = set()
    heading = ["", "Caller and signature fit (conditional source evidence)"]
    details = "See detailed witnesses for the recorded calls, outcomes and conditions."
    for item in report.assessments:
        if (item.owner != "caller_signature.analysis"
                or not item.assessment_id.startswith("caller-signature-comparison-")):
            continue
        facts = {fact.name: fact.value for fact in item.facts}
        role = facts.get("role", "")
        if role in {"constraint_sample", "target_repository"}:
            continue
        if (len(facts) != len(item.facts) or role not in roles
                or item.status != "available" or not item.source_ids
                or facts.get("version") != transition[roles[role]]
                or not all(facts.get(name) for name in ("root_call_id", "root_location", "caller"))):
            return [*heading, "Witnesses lack a consistent call or version identity.", details]
        locations.add((facts["root_call_id"], facts["root_location"], facts["caller"]))
        witnesses[role].append(item)

    if not locations:
        return []
    # Comparing two roles requires the same root and compared call. The renderer
    # preserves each role's outcome and leaves all path-specific premises below.
    if len(locations) != 1:
        return [*heading, "More than one target or compared call is recorded.", details]
    if not all(witnesses.values()):
        return [*heading, "The recorded comparison is missing an old or proposed witness.", details]
    _, root_location, caller = next(iter(locations))
    lines = [*heading, f"Target call: {root_location}", f"Compared call: {caller}"]
    outcome_labels = {
        "bound": "arguments fit", "rejected": "arguments rejected",
        "undetermined": "argument fit undetermined",
    }
    for role, version_key in roles.items():
        rows = witnesses[role]
        states = {item.state for item in rows}
        if len(states) != 1 or not states <= outcome_labels.keys():
            return [*heading, "Witnesses have differing or unrecognized outcomes for one version.", details]
        label = "Old" if role == "old_dependency" else "Proposed"
        lines.append(f"{label} {transition[version_key]}: {outcome_labels[rows[0].state]}")
        if role == "proposed_dependency" and states == {"rejected"}:
            # Witness identity/outcome agreement is not sufficient to select a
            # particular failure reason. Preserve disagreement and missing facts.
            recorded = [
                tuple(sorted(fact.value for fact in item.facts if fact.name.startswith("violation_")))
                for item in rows
            ]
            if len(set(recorded)) != 1:
                return [*heading, "Witnesses disagree on the recorded rejection details.", details]
            if not recorded[0]:
                lines.append("Rejection detail: not recorded in the saved witnesses.")
            else:
                for violation in recorded[0]:
                    reason, separator, parameter = violation.partition(": ")
                    if reason == "unexpected_keyword" and separator and parameter:
                        lines.append(f"Rejected keyword: {parameter}")
                    else:
                        lines.append(f"Recorded violation: {violation}")
    paired_witnesses = tuple(witness for rows in witnesses.values() for witness in rows)
    sampled_adapters = _shared_sampled_adapter_versions(paired_witnesses, report.sources)
    if sampled_adapters:
        versions = ", ".join(f"{package} {version}" for package, version in sampled_adapters)
        lines.append(f"Sampled adapter versions: {versions}.")
    package = transition.get("normalized_package") or transition["package"].lower()
    import_fallback = _shared_import_fallback(paired_witnesses, report.sources, package.replace("-", "_"))
    if import_fallback:
        selected, preferred, exception, source_id = import_fallback
        lines.append(f"Comparison covers the {selected} fallback if importing {preferred} raises {exception} ({source_id}).")
    lines.extend(_sample_python_lines(report, paired_witnesses, sampled_adapters))
    lines.append("Applies under the recorded source and dispatch assumptions. See witness conditions below.")
    open_questions = [unknown for unknown in report.unknowns
                      if unknown.assessment_id == "caller-signature-analysis"]
    lines.extend(f"Open: {unknown.question}" for unknown in open_questions)
    for item in report.assessments:
        if item.assessment_id in {"ci", "runtime"} and item.status == "not_evaluated":
            lines.append(f"{item.topic}: {item.state}")
    lines.append(_evidence_refs(*paired_witnesses, *open_questions))
    return lines


def _shared_adapter_call_overview(
    report: InvestigationReport, acquisition: ReportAssessment, transition: dict[str, str],
) -> list[str]:
    if (acquisition.status, acquisition.state, acquisition.reason) != (
        "available", "examined", "both_versions_examined",
    ):
        return []
    facts = {fact.name: fact.value for fact in acquisition.facts}
    if len(facts) != len(acquisition.facts) or not all(facts.get(name) for name in (
        "paired_calls", "shared_target_calls", "shared_compared_call",
        "shared_old_signature", "shared_proposed_signature",
    )):
        return []

    lines = [
        "",
        "Caller and signature fit (conditional source evidence)",
        f"Both exact signatures accept the recorded adapter call's arguments on {facts['paired_calls']} target paths.",
        f"Target calls: {facts['shared_target_calls']}",
        f"Compared adapter call: {facts['shared_compared_call']}",
        f"Old {transition['old_version']} signature: {facts['shared_old_signature']}",
        f"Proposed {transition['proposed_version']} signature: {facts['shared_proposed_signature']}",
    ]
    if keywords := facts.get("shared_named_keywords"):
        lines.append(f"Named keywords accepted by both: {keywords}.")
    lines.append("Applies if execution reaches the recorded adapter call and these exact signatures. "
                 "The adapter source is a sample. Installed versions and runtime dispatch remain unresolved for these paths.")
    lines.extend(f"{item.topic}: {item.state}" for item in report.assessments
                 if item.assessment_id in {"ci", "runtime"} and item.status == "not_evaluated")
    lines.append(f"Recorded maintainer action: {report.action.state}")
    return lines


def _ranked_adapter_overview(report: InvestigationReport, scenario: ReportAssessment | None) -> list[str]:
    if (scenario is None or scenario.owner != "caller_signature.sample_python"
            or [fact.value for fact in scenario.facts if fact.name == "sampling_mode"] != ["ranked"]):
        return []
    lines = ["", "Ranked adapter sampling"]
    if scenario.status != "available" or scenario.state != "declared":
        return [*lines, f"Selected workflow Python declaration unresolved ({scenario.reason})."]
    for item in report.assessments:
        if item.owner != scenario.owner or not item.assessment_id.startswith("caller-signature-adapter-rank-"):
            continue
        facts = {fact.name: fact.value for fact in item.facts}
        package, version, ref = (facts.get(name, "") for name in ("package", "version", "index_source"))
        if not package or len(facts) != len(item.facts):
            continue
        if item.state == "confirmed" and item.status == "available" and version and ref in item.source_ids:
            availability = "Adapter source retained." if facts.get("source_retained") == "True" else "Adapter source unavailable."
            lines.append(f"{package} {version}: published file matched the index ({ref}). {availability}")
        elif item.state == "unresolved" and item.status == "problem":
            blocked = (" at " + facts["blocked_version"]) if facts.get("blocked_version") not in (None, "not recorded") else ""
            lines.append(f"{package}: ranked sample unresolved{blocked} ({item.reason}).")
    if len(lines) == 2:
        lines.append("No ranked adapter decisions were recorded.")
    return lines


def _sample_python_lines(
    report: InvestigationReport, witnesses: tuple[ReportAssessment, ...],
    samples: tuple[tuple[str, str], ...],
) -> list[str]:
    scenario = next((item for item in report.assessments
                     if item.assessment_id == "caller-signature-sample-python"
                     and item.owner == "caller_signature.sample_python"), None)
    if scenario is None:
        return []
    declaration = {fact.name: fact.value for fact in scenario.facts}
    if scenario.state == "unresolved" and scenario.status == "problem":
        if declaration.get("sampling_mode") == "ranked":
            return []
        return [f"Selected workflow Python declaration unresolved ({scenario.reason})."]
    line = declaration.get("python_line", "")
    workflow_ref = declaration.get("workflow_source", "")
    source_by_id = {source.source_id: source for source in report.sources}
    workflow = source_by_id.get(workflow_ref)
    if (scenario.state != "declared" or scenario.status != "available"
            or len(declaration) != len(scenario.facts) or not re.fullmatch(r"[0-9]+\.[0-9]+", line)
            or workflow_ref not in scenario.source_ids or workflow is None or workflow.kind != "target_source"
            or workflow.retention != "retained_text" or not declaration.get("job")):
        return []
    lines = [f"Workflow job {declaration['job']} declares Python {line} ({workflow_ref})."]
    statements = {
        "excludes": f"checked non-yanked files exclude Python {line}",
        "overlaps": f"a checked non-yanked file allows a stable Python {line} patch",
        "unknown": f"published file evidence for Python {line} is unresolved",
    }
    for package, version in samples:
        matching = []
        for item in report.assessments:
            if (item.owner != scenario.owner or not item.assessment_id.startswith(scenario.assessment_id + "-")
                    or item.status != "available" or item.state not in statements):
                continue
            facts = {fact.name: fact.value for fact in item.facts}
            metadata = source_by_id.get(facts.get("metadata_source", ""))
            if (len(facts) != len(item.facts) or (facts.get("package"), facts.get("version")) != (package, version)
                    or facts.get("python_line") != line or workflow_ref not in item.source_ids
                    or metadata is None or metadata.kind != "package_metadata" or metadata.source_id not in item.source_ids):
                continue
            file_refs = set()
            for source_id in item.source_ids:
                source = source_by_id.get(source_id)
                if source is not None and source.kind == "dependency_source" and source.retention == "retained_text":
                    identity = {fact.name: fact.value for fact in source.identity}
                    if (identity.get("role"), identity.get("package"), identity.get("version")) == (
                        "constraint_sample", package, version
                    ):
                        file_refs.add(source_id)
            if all(file_refs.intersection(witness.source_ids) for witness in witnesses):
                matching.append((item.state, metadata.source_id))
        if len(matching) == 1:
            state, metadata = matching[0]
            lines.append(f"{package} {version}: {statements[state]} ({metadata}).")
    lines.append("Published Requires-Python metadata and the workflow declaration do not establish installed state.")
    return lines


def _shared_import_fallback(
    witnesses: tuple[ReportAssessment, ...], sources: tuple[ReportSource, ...], compared_module: str,
) -> tuple[str, str, str, str] | None:
    """Render a recorded condition only if every displayed witness uses the same branch."""
    names = ("source", "selected", "preferred", "exception", "binding",
             "selected_span", "preferred_span", "exception_span")
    records = set()
    for witness in witnesses:
        facts = {fact.name: fact.value for fact in witness.facts}
        record = tuple(facts.get(f"import_fallback_{name}", "") for name in names)
        if record[0] not in witness.source_ids:
            return None
        records.add(record)
    if len(records) != 1:
        return None
    source_id, selected, preferred, exception, binding, *spans = records.pop()
    if (selected != compared_module or preferred == selected
            or exception != "ModuleNotFoundError"
            or not all(value.isidentifier() for value in (selected, preferred, binding))
            or not all(re.fullmatch(r"L[1-9][0-9]*:[0-9]+-L[1-9][0-9]*:[0-9]+", span) for span in spans)):
        return None
    source = next((source for source in sources if source.source_id == source_id), None)
    if (source is None or source.kind not in {"target_source", "dependency_source"}
            or source.retention != "retained_text" or not source.content):
        return None
    return selected, preferred, exception, source_id


def _shared_sampled_adapter_versions(
    witnesses: tuple[ReportAssessment, ...], sources: tuple[ReportSource, ...],
) -> tuple[tuple[str, str], ...]:
    """Summarize the common exact source samples behind the displayed witnesses."""
    sources_by_id = {source.source_id: source for source in sources}
    shared_samples: set[tuple[str, str, str, str]] | None = None
    for witness in witnesses:
        samples: set[tuple[str, str, str, str]] = set()
        for source_id in witness.source_ids:
            source = sources_by_id.get(source_id)
            if source is None:
                return ()
            if source.kind != "dependency_source":
                continue
            facts = {fact.name: fact.value for fact in source.identity}
            role = facts.get("role")
            if len(facts) != len(source.identity) or role in (None, "", "not recorded"):
                return ()
            if role != "constraint_sample":
                continue
            package = facts.get("package", "")
            version = facts.get("version", "")
            repository = facts.get("repository", "")
            revision = facts.get("revision", "")
            sample_identity = (package, version, repository, revision)
            if source.retention != "retained_text" or any(
                not value or not value.isprintable() or value != value.strip() or value == "not recorded"
                for value in sample_identity
            ):
                return ()
            samples.add(sample_identity)
        # A shared label requires agreement on the recorded source identity, even when
        # separate modules or paths use the same release.
        if shared_samples is None:
            shared_samples = samples
        elif samples != shared_samples:
            return ()
    if not shared_samples or len({package for package, _, _, _ in shared_samples}) != len(shared_samples):
        return ()
    return tuple((package, version) for package, version, _, _ in sorted(shared_samples))


def _artifact_overview(
    artifact: ReportAssessment, assessments: dict[str, ReportAssessment],
    unknowns: tuple[ReportUnknown, ...],
) -> list[str]:
    publication_facts = {"removed_count", "added_count", "source_distribution"}
    facts = [fact for fact in artifact.facts if fact.name in publication_facts]
    if len(facts) != len(publication_facts) or {fact.name for fact in facts} != publication_facts:
        return []

    lines = ["", "Published artifacts"]
    lines.extend(f"{fact.label}: {fact.value}" for fact in facts)
    lines.append(f"Scope: {artifact.proposition}")
    related: list[ReportAssessment | ReportUnknown] = [artifact]
    for assessment_id in ("artifact-environments", "artifact-impact"):
        item = assessments.get(assessment_id)
        if item is not None:
            lines.append(f"{item.topic}: {item.state}")
            related.append(item)
    impact = assessments.get("artifact-impact")
    if impact is not None:
        lines.extend(f"{fact.label}: {fact.value}" for fact in impact.facts
                     if fact.name == "target_compatibility")
        # Each recorded unknown retains its own proposition. A source archive's
        # presence alone cannot supply an unobserved target build outcome.
        for unknown in unknowns:
            if unknown.assessment_id == "artifact-impact":
                lines.append(f"Open: {unknown.question} {unknown.reason}")
                related.append(unknown)
    lines.append(_evidence_refs(*related))
    return lines


def _artifact_python_compatibility_overview(assessments: tuple[ReportAssessment, ...]) -> list[str]:
    """Show recorded publication exclusions with their workflow scope and evidence."""
    exclusions = []
    for item in assessments:
        if (
            item.owner != "impact.artifact_python_compatibility"
            or item.status != "available"
            or item.state not in {"new_exclusion", "both_excluded", "proposed_excluded"}
        ):
            continue
        scope = {fact.name: fact.value for fact in item.facts}
        if all(scope.get(name) for name in ("workflow", "job", "dependency_source", "python")):
            exclusions.append((item, scope))
    if not exclusions:
        return []

    lines = ["", "Declared Python release compatibility"]
    for item, scope in exclusions[:8]:
        lines.extend((
            f"Workflow: {scope['workflow']}",
            f"Job: {scope['job']}; dependency source: {scope['dependency_source']}",
            item.detail,
            "Scope: applies if installation runs under the declared Python line; actual installation remains unobserved.",
            _evidence_refs(item),
        ))
    if len(exclusions) > 8:
        lines.append(f"{len(exclusions) - 8} more scoped exclusions in the detailed evidence.")
    return lines


def _declared_python_review_scope(report: InvestigationReport):
    """Recover one exact static declaration and single-pin scope from recorded facts."""
    if report.action.state != "abstain":
        return None
    identity = {f.name: f.value for f in report.identity}
    assessments = {a.assessment_id: a for a in report.assessments}
    dependency = assessments.get("dependency")
    if (dependency is None or (dependency.owner, dependency.status, dependency.state)
            != ("dependency.change", "available", "supported")):
        return None
    transition = {f.name: f.value for f in dependency.facts}
    package, old, proposed = (transition.get(k) for k in ("package", "old_version", "proposed_version"))
    repo, head, base = (identity.get(k) for k in ("repository", "head_sha", "base_sha"))
    normalized = transition.get("normalized_package")
    if not all((package, old, proposed, repo, head, base, normalized)):
        return None
    comparisons = [a for a in report.assessments if a.owner == "impact.artifact_python_compatibility"]
    environments = [a for a in report.assessments if a.owner == "target.artifact_environment"
                    and a.assessment_id.startswith("artifact-environment-")]
    inventory = assessments.get("artifact-environments")
    if (len(comparisons) != 1 or len(environments) != 1 or inventory is None
            or (inventory.owner, inventory.status, inventory.state) != ("target.artifact_environment", "available", "1")):
        return None
    comparison, = comparisons
    environment, = environments
    if (environment.status, environment.state) != ("available", "available"):
        return None
    scope = {f.name: f.value for f in comparison.facts}
    names = ("workflow", "job", "dependency_source", "python", "python_declaration_location")
    if (len(scope) != len(comparison.facts) or not all(scope.get(k) for k in names)
            or not re.fullmatch(r"[0-9]+\.[0-9]+", scope["python"])
            or not re.fullmatch(r"setup-python python-version at line [1-9][0-9]*", scope["python_declaration_location"])
            or (scope.get("old_version"), scope.get("proposed_version")) != (old, proposed)):
        return None
    path, sep, revision = scope["workflow"].rpartition(" @ ")
    if not path or not sep or revision != head:
        return None
    env = {f.name: f.value for f in environment.facts}
    if (len(env) != len(environment.facts) or env.get("installation_declaration") != "observed"
            or any(env.get(k) != scope[k] for k in names)):
        return None
    workflow_locator = f"https://github.com/{repo}/blob/{head}/{quote(path, safe='/')}"
    workflow_sources = [s for s in report.sources
                        if s.source_id in comparison.source_ids and s.source_id in environment.source_ids
                        and s.kind == "workflow_source" and s.retention == "reference_only"
                        and s.locator == workflow_locator
                        and all({f.name: f.value for f in s.identity}.get(k) == scope[k] for k in names)]
    dependency_sources = [s for s in report.sources if s.source_id in dependency.source_ids
                          and s.kind == "dependency_source"]
    if len(workflow_sources) != 1 or len(dependency_sources) != 1:
        return None
    workflow, = workflow_sources
    dependency_source, = dependency_sources
    dependency_identity = {f.name: f.value for f in dependency_source.identity}
    if (dependency_identity.get("path") != scope["dependency_source"]
            or dependency_identity.get("format") != "exact_requirement"
            or (dependency_identity.get("base_sha"), dependency_identity.get("head_sha")) != (base, head)
            or dependency_source.locator != f"https://github.com/{repo}/blob/{head}/{quote(scope['dependency_source'], safe='/')}"):
        return None
    return scope, package, normalized, old, proposed, workflow, dependency_source, comparison


def _declared_python_release_operand(report, comparison, scope, package, normalized, role, version):
    """Recover the exact retained metadata inventory, without evaluating specifiers."""
    by_id = {s.source_id: s for s in report.sources}
    assessments = {a.assessment_id: a for a in report.assessments}
    parent_id = "old-package" if role == "old" else "package"
    source = by_id.get(scope.get(f"{role}_family_source", ""))
    parent = assessments.get(parent_id)
    if (source is None or parent is None or source.kind != "package_metadata"
            or source.retention != "selected_facts"
            or source.locator != f"https://pypi.org/pypi/{quote(normalized, safe='')}/{quote(version, safe='')}/json"
            or source.source_id not in comparison.source_ids or source.source_id not in parent.source_ids
            or (parent.owner, parent.status, parent.state) != ("pypi.release", "available", "available")
            or not _matches_requested_release(parent.facts, package, version)
            or not _matches_requested_release(source.identity, package, version)):
        return None
    metadata = {f.name: f.value for f in source.identity}
    count = scope.get(f"{role}_file_count", "")
    if (not re.fullmatch(r"[1-9][0-9]*", count)
            or metadata.get("distribution_count") != count):
        return None
    # Require the retained exact file facts, not merely a summary or URL.
    rows = [v for k, v in metadata.items() if re.fullmatch(r"file_[1-9][0-9]*_filename", k)]
    if str(len(rows)) != count or len(set(rows)) != len(rows):
        return None
    for i in range(1, len(rows) + 1):
        if (not metadata.get(f"file_{i}_filename")
                or not re.fullmatch(r"[0-9a-f]{64}", metadata.get(f"file_{i}_sha256", ""))):
            return None
    return source


def _declared_python_review_hint(report: InvestigationReport) -> list[str]:
    """One source review question, not an action or a fresh compatibility analysis."""
    selected = _declared_python_review_scope(report)
    if selected is None:
        return []
    scope, package, normalized, old, proposed, workflow, dependency_source, comparison = selected
    if ((comparison.status, comparison.state) != ("available", "new_exclusion")
            or (scope.get("old_result"), scope.get("proposed_result")) != ("overlaps", "excludes")):
        return []
    workflow_locator = workflow.locator
    metadata_sources = []
    for role, version in (("old", old), ("proposed", proposed)):
        source = _declared_python_release_operand(report, comparison, scope, package, normalized, role, version)
        if source is None:
            return []
        metadata = {f.name: f.value for f in source.identity}
        if role == "proposed" and any(
            metadata.get(f"file_{i}_requires_python") in (None, "", "not recorded")
            for i in range(1, int(scope["proposed_file_count"]) + 1)
        ):
            return []
        metadata_sources.append(source)
    if (scope.get("proposed_excluded_count") != scope["proposed_file_count"]
            or scope.get("proposed_overlap_count") != "0"
            or scope.get("proposed_unresolved_count") != "0"
            or not re.fullmatch(r"[1-9][0-9]*", scope.get("old_overlap_count", ""))):
        return []
    old_metadata, proposed_metadata = metadata_sources
    return [
        "", "Declared Python target review (read-only evidence check)",
        f"Reviewer question: Is Python {scope['python']} still the intended supported target for "
        f"job {scope['job']!r} and {scope['dependency_source']} at this exact head?",
        f"Recorded declaration: {scope['python_declaration_location']} ({workflow.source_id}); {workflow_locator}",
        f"Exact single-pin transition: {package} {old} -> {proposed} ({dependency_source.source_id}).",
        f"Compare that declaration with the recorded file-level Requires-Python metadata "
        f"for {package} {proposed} ({proposed_metadata.source_id}): {proposed_metadata.locator}",
        f"Inspect retained proposed file facts with --open-report PATH --show-facts {proposed_metadata.source_id}.",
        f"Old release comparison facts: --open-report PATH --show-facts {old_metadata.source_id}.",
        "The workflow locator is a reference; original workflow text is not retained by this report.",
        "If the declared line remains intended, the proposed release's published exclusion is relevant to that scope. "
        "If it is not intended, applicability to the intended target remains unresolved; no alternative target is inferred. "
        "If intent is unclear, the scope question stays open.",
        "Intent is not established by the declaration. This check does not establish observed interpreter, "
        "installation, resolution or historical failure cause, and grants no maintainer action permission. Abstention is unchanged.",
    ]


def _uniform_python_floor_transition(report: InvestigationReport) -> list[str]:
    """Can one literal major/minor minimum describe each complete release inventory?

    The existing owner result is not a universal compatibility assertion. Only
    simple, identical file-level lower bounds in the same represented families
    can support this narrower presentation; no specifier re-evaluation.
    """
    selected = _declared_python_review_scope(report)
    if selected is None:
        return []
    scope, package, normalized, old, proposed, workflow, dependency_source, comparison = selected
    if comparison.state not in {"new_exclusion", "both_excluded", "proposed_excluded", "unresolved"}:
        return []
    lines = [
        "", "Published minimum constraint comparison",
        f"Same declared Python {scope['python']}; job {scope['job']!r}, {scope['dependency_source']}.",
        f"Declaration: {scope['python_declaration_location']} ({workflow.source_id}); {workflow.locator}",
        f"Exact transition: {package} {old} -> {proposed} ({dependency_source.source_id}).",
    ]
    operands = []
    for role, version in (("old", old), ("proposed", proposed)):
        source = _declared_python_release_operand(report, comparison, scope, package, normalized, role, version)
        if source is None:
            lines.append(f"{role.title()} {version}: exact retained file inventory not established.")
            lines.append(f"Requested version metadata (not an admitted inventory): "
                         f"https://pypi.org/pypi/{quote(normalized, safe='')}/{quote(version, safe='')}/json")
            operands.append(None)
            continue
        metadata = {f.name: f.value for f in source.identity}
        count = int(scope[f"{role}_file_count"])
        constraints = {metadata.get(f"file_{i}_requires_python") for i in range(1, count + 1)}
        families = {metadata.get(f"file_{i}_type") for i in range(1, count + 1)}
        recorded = scope.get(f"{role}_result")
        bound = next(iter(constraints)) if len(constraints) == 1 else None
        # Restrict compression to literal >=major.minor (not patch-specific,
        # upper-bounded, mixed, or unknown constraints). Reuse recorded outcomes.
        uniform = (
            bound is not None and re.fullmatch(r">=(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", bound)
            and families <= {"bdist_wheel", "sdist"}
            and scope.get(f"{role}_unresolved_count") == "0"
            and ((recorded == "overlaps" and scope.get(f"{role}_overlap_count") == str(count)
                  and scope.get(f"{role}_excluded_count") == "0")
                 or (recorded == "excludes" and scope.get(f"{role}_excluded_count") == str(count)
                     and scope.get(f"{role}_overlap_count") == "0"))
        )
        lines.append(f"{role.title()} {version} ({source.source_id}): {source.locator}")
        lines.append(f"Inspect retained file facts: --open-report PATH --show-facts {source.source_id}.")
        if not uniform:
            if constraints.intersection({None, "", "not recorded"}):
                reason = "missing file constraints"
            elif len(constraints) != 1:
                reason = "mixed file constraints"
            elif not re.fullmatch(r">=(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", bound):
                reason = "non-simple or patch-specific constraint"
            elif not families <= {"bdist_wheel", "sdist"}:
                reason = "unadmitted distribution type"
            else:
                reason = "incomplete or non-uniform recorded outcome"
            lines.append(f"  A single literal major/minor minimum is not established: {reason}.")
            operands.append(None)
        else:
            lines.append(f"  All {count} published files record {bound}; recorded line result: {recorded}.")
            operands.append((bound, families, recorded))
    before, after = operands
    if before is None or after is None:
        lines.append("Uniform before/after minimum comparison: not established (one or both operands are incomplete or non-uniform).")
    elif before[1] != after[1]:
        lines.append("Uniform before/after minimum comparison: not established (different represented artifact families).")
    elif (before[2], after[2]) == ("overlaps", "excludes") and (comparison.status, comparison.state) == ("available", "new_exclusion"):
        lines.append(f"Uniform before/after minimum comparison: {before[0]} -> {after[0]}; new declared-line exclusion across the complete matched publication inventories.")
    elif (before[2], after[2]) == ("excludes", "excludes") and (comparison.status, comparison.state) == ("available", "both_excluded"):
        lines.append(f"Uniform before/after minimum comparison: {before[0]} -> {after[0]}; declared-line exclusion already present in the old release.")
    else:
        lines.append("Uniform before/after minimum comparison: not established.")
    lines.append("This concerns literal published minima and the same static line only; it does not establish a usable artifact, interpreter, install, solver outcome, installer equivalence, failure cause or maintainer action.")
    return lines


def _distribution_family_python_overview(assessments: tuple[ReportAssessment, ...]) -> list[str]:
    """Show recorded family-level results, without reinterpreting specifiers offline."""
    entries = []
    for item in assessments:
        if item.owner != "impact.artifact_python_compatibility":
            continue
        scope = {fact.name: fact.value for fact in item.facts}
        if "proposed_bdist_wheel_summary" in scope:
            entries.append((item, scope))
    if not entries:
        return []
    lines = ["", "Published distribution family comparison"]
    for item, scope in entries[:8]:
        lines.extend((
            f"Workflow: {scope['workflow']}; job: {scope['job']}",
            f"Declared Python {scope['python']}; {scope.get('python_declaration_location', 'declaration location not recorded')}; dependency source: {scope['dependency_source']}",
        ))
        for role in ("old", "proposed"):
            lines.append(f"{role.title()} release {scope[f'{role}_version']} ({scope[f'{role}_family_source']}):")
            for family, label in (("bdist_wheel", "Wheels"), ("sdist", "Source distributions")):
                key = f"{role}_{family}"
                lines.append(f"  {label}: {scope[f'{key}_summary']}")
                groups = [f for f in item.facts if f.name.startswith(key + "_constraint_")]
                for group in groups[:3]:
                    lines.extend(_labeled_display_lines("    Requires-Python", group.value))
                if len(groups) > 3:
                    lines.append(f"    {len(groups) - 3} more constraint groups in detailed evidence.")
        lines.extend((
            "Overlap means at least one file admits some stable patch on the declared line, not all patches/files or a usable wheel/build.",
            "Absent means the complete matched inventory contains no files of that family; unresolved is not absence or exclusion.",
            "Published metadata only; observed interpreter, execution, installation, solver outcome and failure cause are separate.",
            _evidence_refs(item),
        ))
    if len(entries) > 8:
        lines.append(f"{len(entries) - 8} more scoped family comparisons in detailed evidence.")
    return lines


def _artifact_release_failure_overview(
    report: InvestigationReport, assessments: dict[str, ReportAssessment],
    transition: dict[str, str],
) -> list[str]:
    """Present the recorded release acquisition stop with its exact metadata reference."""
    proposed = assessments.get("package")
    old = assessments.get("old-package")
    if (proposed is None or old is None
            or proposed.owner != "pypi.release" or old.owner != "pypi.release"):
        return []

    package = transition["package"]
    proposed_version = transition["proposed_version"]
    old_version = transition["old_version"]
    failed_state = ("problem", "acquisition_failed")
    proposed_state = proposed.status, proposed.state
    old_state = old.status, old.state

    # The ordinary investigation attempts the old lookup only after it has proposed metadata.
    if proposed_state == failed_state and old_state == ("not_evaluated", "not evaluated"):
        failed, role, version = proposed, "Proposed", proposed_version
        other = f"Old release metadata ({old_version}): not evaluated."
    elif old_state == failed_state and proposed_state == ("available", "available"):
        if not _matches_requested_release(proposed.facts, package, proposed_version):
            return []
        failed, role, version = old, "Old", old_version
        other = f"Proposed release metadata ({proposed_version}): available."
    else:
        return []

    if not failed.detail.strip() or not _matches_requested_release(failed.facts, package, version):
        return []
    metadata = [
        source for source in report.sources
        if source.source_id in failed.source_ids and source.kind == "package_metadata"
    ]
    if (len(metadata) != 1 or metadata[0].retention != "selected_facts"
            or not _matches_requested_release(metadata[0].identity, package, version)):
        return []
    references = dict.fromkeys((metadata[0].source_id, *failed.source_ids))
    return [
        "", "Published artifact comparison: not evaluated",
        f"{role} release metadata ({version}): {failed.detail}",
        other,
        "Evidence references: " + ", ".join(references),
    ]


def _matches_requested_release(facts: tuple[ReportFact, ...], package: str, version: str) -> bool:
    identity = {fact.name: fact.value for fact in facts}
    return len(identity) == len(facts) and (
        identity.get("requested_package"), identity.get("requested_version")
    ) == (package, version)


def _evidence_refs(*records: ReportAssessment | ReportUnknown) -> str:
    return "Evidence references: " + ", ".join(dict.fromkeys(
        source_id for item in records for source_id in item.source_ids
    ))


def render_ci_report(report: CIReport) -> str:
    """Display CI owner results without importing interpretation or granting actions."""
    lines = ["UpgradePilot CI evidence", "Mode: recorded CI view; no live refresh"]
    lines.extend(f"{fact.label}: {fact.value}" for fact in report.identity)
    lines.extend(_selected_install_gap_lines(report.assessments, report.sources))
    lines.extend(_assessment_lines(report.assessments, report.unknowns))
    lines.extend(_source_lines(report.sources, show_saved_fact_commands=False))
    lines.extend(("", "CI view limits", *report.limits))
    return _display_lines(lines)


def _assessment_lines(
    assessments: tuple[ReportAssessment, ...], unknowns: tuple[ReportUnknown, ...],
    *, pr_description_cue: tuple[str, ...] = (),
) -> list[str]:
    lines: list[str] = []
    for assessment in assessments:
        lines.extend(("", f"{assessment.topic}: {assessment.state}"))
        for fact in assessment.facts:
            lines.extend(_labeled_display_lines(fact.label, fact.value))
        lines.extend((f"Reason: {assessment.reason}", f"Detail: {assessment.detail}"))
        lines.append(f"Evidence meaning: {assessment.proposition}")
        lines.append(f"Evidence strength: {assessment.strength}")
        lines.append("Sources: " + ", ".join(assessment.source_ids))
        lines.extend(f"Limitation: {limit}" for limit in assessment.limitations)
        if (assessment.assessment_id, assessment.status, assessment.state) == (
            "upstream-repository", "problem", "source_unavailable"
        ):
            lines.extend(pr_description_cue)
    lines.extend(("", "Unresolved questions"))
    for unknown in unknowns:
        lines.extend(
            (
                f"Question: {unknown.question}",
                f"Why unresolved: {unknown.reason}",
                f"Consequence: {unknown.consequence}",
                "Sources: " + ", ".join(unknown.source_ids),
            )
        )
    return lines


def _source_lines(
    sources: tuple[ReportSource, ...], *, show_saved_fact_commands: bool = True,
) -> list[str]:
    lines = ["", "Evidence sources"]
    for source in sources:
        lines.append(
            f"{source.source_id}: {source.kind.replace('_', ' ')} | "
            f"{source.retention.replace('_', ' ')}"
        )
        if source.locator is not None:
            lines.append(f"  Location: {source.locator}")
        if source.kind not in {"producer_assessment", "artifact_capabilities"}:
            for fact in source.identity:
                if not fact.name.startswith(("file_", "job_", "release_advisory_entry_")):
                    lines.extend(_labeled_display_lines(f"  {fact.label}", fact.value))
        lines.append(
            "  Method: recorded domain assessment"
            if source.kind == "producer_assessment"
            else f"  Method: {source.method}"
        )
        lines.append(f"  Acquisition time: {source.retrieved_at or 'not recorded'}")
        lines.append(f"  Preservation limit: {source.limitation}")
        if show_saved_fact_commands and source.kind == "workflow_execution":
            lines.append(
                "  Inspect captured jobs with "
                f"--open-report PATH --show-facts {source.source_id}."
            )
    return lines


class ReportSourceUnavailable(ValueError):
    """A report source is missing or cannot be shown in the requested view."""


def _report_source(report: InvestigationReport, source_id: str) -> ReportSource:
    source = next((s for s in report.sources if s.source_id == source_id), None)
    if source is None:
        raise ReportSourceUnavailable("Unknown report source ID.")
    return source


def render_report_facts(report: InvestigationReport, source_id: str) -> str:
    """Display the facts retained for one supported report source."""
    source = _report_source(report, source_id)
    if source.retention != "selected_facts":
        raise ReportSourceUnavailable("This source does not retain selected facts.")
    if source.kind not in {"artifact_capabilities", "package_metadata", "workflow_execution"}:
        raise ReportSourceUnavailable(f"Selected-fact inspection is unavailable for {source.kind}.")
    if not source.identity:
        raise ReportSourceUnavailable("This source has no saved fact values.")

    lines = [
        "UpgradePilot saved facts; offline, no live refresh",
        f"Report: {report.report_id}",
        f"Report generated at: {report.generated_at}",
        *(f"{fact.label}: {fact.value}" for fact in report.identity),
        f"Source: {source.source_id} | {source.kind} | {source.retention}",
        f"Location: {source.locator or 'not recorded'}",
        f"Observation time: {source.retrieved_at or 'not recorded'}",
        f"Method: {source.method}",
        f"Preservation limit: {source.limitation}",
        "",
    ]
    if source.kind == "workflow_execution":
        lines.extend(_workflow_execution_fact_lines(source))
    else:
        lines.extend((
            "Selected facts",
            *(f"{fact.label} [{fact.name}]: {fact.value}" for fact in source.identity),
        ))
    return _display_lines(lines)


def _workflow_execution_fact_lines(source: ReportSource) -> list[str]:
    """Group facts for one recorded attempt using the saved numeric job identities."""
    facts = {fact.name: fact.value for fact in source.identity}
    lines = ["GitHub-reported jobs and steps"]
    lines.extend(
        f"{fact.label}: {fact.value}"
        for fact in source.identity
        if not fact.name.startswith("job_")
    )
    lines.append(
        "These are GitHub's displayed labels and outcomes. "
        "Step outcomes absent from the retained rows are unknown. "
        "Dependency command execution and package state require separate evidence."
    )
    job_names = [
        (match[1], fact.value)
        for fact in source.identity
        if (match := re.fullmatch(r"job_([0-9]+)_name", fact.name))
    ]
    if not job_names:
        lines.append(
            "No job rows in this captured attempt."
            if facts.get("captured_job_count") == "0"
            else "No job rows were saved in this report."
        )
    elif "reported_steps_omission" not in facts and not any(
        f"job_{job_id}_reported_steps" in facts for job_id, _ in job_names
    ):
        lines.append("Individual step outcomes were not saved in this report.")
    for job_id, name in job_names:
        key = f"job_{job_id}_"
        status = facts.get(key + "status", "not recorded")
        conclusion = facts.get(key + "conclusion", "not recorded")
        lines.extend(("", f"Job {job_id} {name!r}",
                      f"  Status {status!r} | conclusion {conclusion!r}"))
        if key + "head_sha" in facts:
            lines.append(f"  Job execution revision: {facts[key + 'head_sha']}")
        if key + "steps" in facts:
            lines.append(f"  Captured step count: {facts[key + 'steps']}")
        if key + "reported_steps" in facts:
            lines.extend(f"  {row}" for row in facts[key + "reported_steps"].split("\n"))
    return lines


def render_report_source(report: InvestigationReport, source_id: str) -> str:
    """Display one retained original source as inert text, without I/O or interpretation."""
    source = _report_source(report, source_id)
    return render_original_source(source, context=(
        f"Report: {report.report_id}", f"Report generated at: {report.generated_at}",
    ))


def render_original_source(source: ReportSource, *, context: tuple[str, ...] = ()) -> str:
    """Display retained original text with the same inert handling in every offline view."""
    if source.retention != "retained_text" or source.content is None:
        raise ReportSourceUnavailable("This source has no retained original text.")
    lines = [
        "UpgradePilot saved source; offline, no live refresh",
        *context,
        f"Source: {source.source_id} | {source.kind} | {source.retention}",
        f"Location: {source.locator or 'not recorded'}",
        f"Observation time: {source.retrieved_at or 'not recorded'}",
        *[f"{fact.label}: {fact.value}" for fact in source.identity],
        f"Method: {source.method}",
        f"Limit: {source.limitation}",
        "Display removes nonprinting controls; saved text and digest remain unchanged.",
        "HTML/Markdown and embedded instructions are literal untrusted source text.",
        "BEGIN LITERAL SOURCE TEXT" + (" (empty)" if source.content == "" else ""),
        # Split only on LF: splitlines would turn other controls into invented lines.
        *source.content.split("\n"),
        "END LITERAL SOURCE TEXT",
    ]
    return _display_lines(lines)


def _labeled_display_lines(label: str, value: str) -> list[str]:
    # Keep LF boundaries visible without promoting evidence text to report labels.
    first, *continuations = value.split("\n")
    return [f"{label}: {first}", *(f"    | {line}" for line in continuations)]


def _display_lines(lines: list[str]) -> str:
    # External source text remains untrusted display data. Strip terminal controls without
    # changing the retained record, so reopening cannot execute terminal escape sequences.
    return "\n".join(
        "".join(c for c in line if c == "\t" or (c.isprintable())) for line in lines
    )
