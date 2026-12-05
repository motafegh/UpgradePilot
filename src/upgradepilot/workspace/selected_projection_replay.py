"""Fixed, opt-in replay of one selected-workflow report projection.

This never reinterprets the workflow, invokes the investigation or publishes.
The historical report is the comparison operand, not the input to the projector.
"""
from dataclasses import asdict, replace
from hashlib import sha256

from ..caller_signature_delivery import (
    REPORT_REPRESENTATION, SELECTED_WORKFLOW_REPORT_METHOD, is_report_delivery,
    reconstruct_checkpoint_lifecycle, validate_selected_report_target,
)
from ..report_file import ReportValidationError, decode_report
from ..report_projection import project_selected_workflow_view
from .checkpoint_revision import CheckpointRevision, CheckpointStorageError
from .checkpoint_store import CheckpointStore
from .lifecycle_records import ViewDelivery
from .native_projection import reconstruct_selected_workflow
from .native_representation import NativeReconstructionError, json_bytes

# Admit only the historical generator 8 selected-workflow/1 report slice.
# A future producer or projection change must explicitly review this contract.
_CONTRACT = "selected-workflow-report-projection/1"
_METHOD_VERSION = "selected-workflow/1"
_GENERATOR_VERSION = "8"


def _refuse(reason: str, detail: str) -> None:
    raise NativeReconstructionError(reason, detail)


def _identity(facts):
    return tuple((fact.name, fact.value) for fact in facts)


def _digest(assessment, sources) -> str:
    return sha256(json_bytes({
        "assessment": asdict(assessment),
        "sources": [asdict(source) for source in sources],
    })).hexdigest()


def _admit_projection(store: CheckpointStore, revision: CheckpointRevision):
    """Validate the narrow input and historical operand, without projecting."""
    target = revision.boundary.target
    # Typed native decoder checks the selected exact target, source, selection,
    # CI gate, dependency input edge, producer method/version and digests.
    observation = reconstruct_selected_workflow(revision.boundary, expected_target=target)
    if (observation is None or observation.workflow is None or observation.declaration is None
            or observation.reason != "direct_requirements_install_declared"
            or target.normalized_package is None):
        _refuse("incomplete_projection_input", "One admitted retained declaration and exact source are required.")
    records = {r.family: r for r in revision.boundary.records}
    selected = records["selected_workflow"]
    if (selected.codec_version != 1 or selected.producer_version != "1"
            or "ci_coverage" not in records or records["ci_coverage"].outcome != "recorded"):
        _refuse("unsupported_projection_input", "Unsupported selected declaration input contract.")
    # Validate original lifecycle bases through the existing store reader.
    # No search for reports in other revisions; only this revision's delivery.
    deliveries = tuple(item for item in reconstruct_checkpoint_lifecycle(store, revision)
                       if isinstance(item.value, ViewDelivery)
                       and is_report_delivery(item.capture, item.value))
    if len(deliveries) != 1:
        _refuse("missing_or_ambiguous_report_delivery", "Exactly one retained report delivery is required.")
    delivery, = deliveries
    capture, value = delivery.capture, delivery.value
    if (capture.method != SELECTED_WORKFLOW_REPORT_METHOD
            or capture.method.version != _METHOD_VERSION
            or value.representation != REPORT_REPRESENTATION):
        _refuse("unsupported_report_projection", "Unsupported retained report producer or representation.")
    if set(capture.native_record_ids) != {r.record_id for r in revision.boundary.records}:
        _refuse("invalid_report_basis", "Report does not cover the selected native boundary.")
    # Full report integrity/typed references are validated but its assessment
    # equality is deliberately checked below, not by ordinary report reopen.
    report = decode_report(value.retained_content.encode("utf-8"))
    if report.generator_version != _GENERATOR_VERSION:
        _refuse("unsupported_report_projection", "Unsupported report generator version for this slice.")
    validate_selected_report_target(report, target)
    if report.action.state != "abstain":
        _refuse("invalid_report_basis", "Selected-workflow report has unsupported action state.")
    actual = next((a for a in report.assessments if a.assessment_id == "selected-workflow-declaration"), None)
    if actual is None or len(actual.source_ids) != 2 or len(set(actual.source_ids)) != 2:
        _refuse("missing_projection_output", "Selected assessment or linked output sources are absent.")
    by_id = {source.source_id: source for source in report.sources}
    actual_sources = tuple(by_id[id_] for id_ in actual.source_ids)
    # Validate the comparison operand's original source binding independently
    # of replay, before invoking the pure projector. Report decoding already
    # admits the locator against these same exact scope values.
    workflow_digest = sha256(observation.workflow.content.encode("utf-8")).hexdigest()
    scope = {
        "repository": observation.repository,
        "workflow_revision": observation.revision,
        "workflow_path": observation.selection.workflow_path,
        "static_job": observation.selection.job,
    }
    facts = dict(_identity(actual.facts))
    if any(facts.get(name) != val for name, val in scope.items()):
        _refuse("invalid_report_basis", "Retained assessment scope differs from typed input.")
    if "dependency_path" in facts and facts["dependency_path"] != observation.declaration.source_path:
        _refuse("invalid_report_basis", "Retained assessment dependency path differs from the typed input.")
    producer, actual_source = actual_sources
    if producer.kind != "producer_assessment" or actual_source.kind != "workflow_source":
        _refuse("invalid_report_basis", "Retained projection sources are missing or reordered.")
    if (dict(_identity(actual_source.identity)) != dict(scope, sha256=workflow_digest)
            or (actual_source.retrieved_at, actual_source.retention, actual_source.content)
            != (observation.retrieved_at, "retained_text", observation.workflow.content)):
        _refuse("invalid_report_basis", "Retained report workflow source differs from typed input.")
    return observation, selected, capture, actual, actual_sources, workflow_digest


def selected_projection_replay_availability(store: CheckpointStore, revision_id: str) -> str | None:
    """Return a refusal reason, or None for an admitted candidate, without replay.

    This is a read-only check of the same contract and original lifecycle bases
    as explicit replay; it is not a comparison result or report validation.
    """
    try:
        if not store.read_only:
            _refuse("storage_read_only_required", "Replay requires a read-only store.")
        _admit_projection(store, store.read_selected_revision(revision_id).revision)
    except (CheckpointStorageError, NativeReconstructionError, ReportValidationError) as error:
        return getattr(error, "reason", "invalid_report_material")
    return None


def replay_selected_workflow_projection(store: CheckpointStore, revision_id: str) -> tuple[int, str]:
    """Replay only the admitted deterministic assessment and its two linked sources."""
    lines = [
        "Workspace selected workflow projection replay (read-only)",
        f"Replay contract: {_CONTRACT}",
        "Scope: selected declaration assessment and linked sources only (not the whole report).",
        "No workflow parsing/execution, CI, source analysis, installation, acquisition or action synthesis.",
        "Historical report/action is not replaced; ordinary reopen remains independent.",
    ]
    try:
        if not store.read_only:
            _refuse("storage_read_only_required", "Replay requires a read-only store.")
        revision = store.read_selected_revision(revision_id).revision
        lines.extend((f"Selected revision: {revision.revision_id}",
                      f"Revision digest: {revision.digest()}"))
        observation, selected, capture, actual, actual_sources, workflow_digest = _admit_projection(store, revision)
        # Replay through the existing pure owner, with retained typed inputs only.
        projected = project_selected_workflow_view(observation)
        if len(projected.assessments) != 1 or len(projected.assessments[0].source_ids) != 2:
            _refuse("unsupported_replay_projection", "Installed projector shape differs from the admitted contract.")
        wanted, = projected.assessments
        projected_by_id = {source.source_id: source for source in projected.sources}
        if len(projected_by_id) != 2 or set(wanted.source_ids) != set(projected_by_id):
            _refuse("unsupported_replay_projection", "Installed projector source shape differs from the admitted contract.")
        wanted_sources = tuple(replace(projected_by_id[expected_id], source_id=actual_id)
                               for expected_id, actual_id in zip(wanted.source_ids, actual.source_ids, strict=True))
        wanted = replace(wanted, source_ids=actual.source_ids)
        lines.extend((
            f"Exact source: {observation.repository}@{observation.revision}:{observation.selection.workflow_path}",
            f"Static job: {observation.selection.job}; dependency path: {observation.declaration.source_path}",
            f"Input record: {selected.record_id}; payload SHA-256 {selected.payload_digest}",
            f"Retained workflow SHA-256: {workflow_digest}",
            f"Historical delivery: {capture.record_id}; original basis revision: {capture.basis_revision_id}",
            f"Historical method: {_METHOD_VERSION}; generator: {_GENERATOR_VERSION}",
            f"Retained projection SHA-256: {_digest(actual, actual_sources)}",
            f"Replayed projection SHA-256: {_digest(wanted, wanted_sources)}",
        ))
        if actual == wanted and actual_sources == wanted_sources:
            lines.append("Replay outcome: reproduced (exact selected assessment and linked sources).")
            return 0, "\n".join(lines)
        differences = [field for field, val in asdict(wanted).items() if asdict(actual)[field] != val]
        if actual_sources != wanted_sources:
            differences.append("linked sources")
        lines.append("Replay outcome: different (retained input admitted; projection output differs).")
        lines.append("Differing output fields: " + ", ".join(differences))
        return 12, "\n".join(lines)
    except (CheckpointStorageError, NativeReconstructionError, ReportValidationError) as error:
        lines.append(f"Replay outcome: refused ({getattr(error, 'reason', 'invalid_report_material')}).")
        lines.append("No admitted comparison result.")
        return 9, "\n".join(lines)
