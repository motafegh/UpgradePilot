"""Selected-revision retained-input inventory, not a replay or report reader."""
from dataclasses import asdict
from hashlib import sha256
import json

from ..caller_signature.result_codec import encode_analysis_input
from .checkpoint_revision import CheckpointStorageError
from .checkpoint_store import CheckpointStore
from .native_projection import reconstruct_caller_signature_source_basis
from .native_representation import NativeReconstructionError


def render_replay_input_preview(store: CheckpointStore, revision_id: str) -> tuple[int, str]:
    """Inspect one selected source basis; never run analysis or follow history."""
    lines = [
        "Workspace retained replay inputs (read-only)",
        f"Selected revision: {json.dumps(revision_id)}",
        "Replay readiness: unestablished (no supported caller/signature source-analysis replay contract).",
        "Offline replay permission and success are not established.",
        "Report delivery and ordinary offline reopen: not evaluated by this preview.",
    ]

    def finish(code):
        return code, "\n".join(lines)

    try:
        selected = store.inspect_selected_native_inventory(revision_id)
    except CheckpointStorageError as error:
        if error.reason in {"missing_checkpoint_material", "missing_checkpoint_revision"}:
            state = "missing"
        else:
            state = "refused"
        lines.append(f"Selected material: {state} ({error.reason}); no trusted inventory available.")
        return finish(9)

    target = selected.boundary.target
    lines.extend([
        f"Lineage: {json.dumps(selected.lineage_id)}",
        f"Revision digest: {selected.revision_digest}",
        f"Exact target: {json.dumps(asdict(target), sort_keys=True)}",
        "Selected encoded material: digest checked (not source authenticity).",
        "Lifecycle bytes: " + ("retained; ancestry not checked" if selected.lifecycle_retained else "unavailable"),
        "Route: caller/signature source-analysis input inventory only.",
    ])
    records = {r.family: r for r in selected.boundary.records}
    for family in ("caller_signature_comparison", "ci_job_log_diagnostic"):
        record = records.get(family)
        state = "retained (encoded only; not interpreted)" if record and record.outcome == "recorded" else "unavailable"
        lines.append(f"Optional {family}: {state}.")
    lines.append("Optional full execution environment and caller/signature replay contract: unavailable in this preview.")
    required = ("investigation_inputs", "caller_signature_sources")
    missing = [family for family in required if family not in records or records[family].outcome != "recorded"]
    if missing:
        for family in required:
            state = "missing or not evaluated" if family in missing else "retained (encoded only)"
            lines.append(f"Required {family}: {state}.")
        lines.append("Typed source-analysis input: unavailable; no fallback revision.")
        return finish(0)
    try:
        _, sources = reconstruct_caller_signature_source_basis(selected.boundary, expected_target=target)
        prepared = sources.analysis_input() if sources is not None else None
        prepared_digest = sha256(encode_analysis_input(prepared)).hexdigest() if prepared is not None else None
    except (NativeReconstructionError, ValueError) as error:
        reason = getattr(error, "reason", "invalid_native_material")
        state = "missing or unresolved" if reason == "missing_native_material" else "refused"
        lines.append(f"Required typed input basis: {state} ({reason}); no trusted typed inventory.")
        return finish(9)
    for family in required:
        record = records[family]
        lines.append(f"Required {family}: retained; record {record.record_id}; payload SHA-256 {record.payload_digest}; codec {record.codec_version}.")
        if record.retention_gaps:
            lines.append(f"  Retention gaps: {json.dumps(record.retention_gaps)}")
    if sources is None:
        lines.append("Required source-analysis input: missing.")
        return finish(0)
    lines.append(f"Source acquisition receipt: {sources.acquisition.state}; retained coverage only.")
    if sources.acquisition.retention_gaps:
        lines.append(f"Acquisition retention gaps: {json.dumps(sources.acquisition.retention_gaps)}")
    lines.append(f"Required analysis limits: retained {json.dumps(asdict(sources.analysis_limits), sort_keys=True)}")
    catalog = sources.catalog
    if catalog is None:
        lines.append("Required source catalog: missing.")
    else:
        lines.append(f"Required source catalog: retained; ID {catalog.identity}; {len(catalog.files)} file(s).")
        for scope in catalog.scopes:
            lines.append(f"  Scope {scope.source_id}: {scope.repository}@{scope.revision}; coverage {json.dumps(scope.coverage_limit)}")
        for file in catalog.files[:64]:
            desc = catalog.descriptor(file)
            lines.append(f"  {desc['source_id']} {json.dumps(desc['path'])}; file ID {desc['file_id']}; content SHA-256 {desc['content_sha256']}")
        if len(catalog.files) > 64:
            lines.append(f"  {len(catalog.files) - 64} further retained file descriptors not displayed.")
    lines.append(f"Required classified modules: {'retained' if sources.modules else 'missing'} ({len(sources.modules)}).")
    for module in sources.modules[:64]:
        lines.append(f"  {module.source_id} {json.dumps(module.path)}; role {module.role}")
    if len(sources.modules) > 64:
        lines.append(f"  {len(sources.modules) - 64} further module references not displayed.")
    if prepared_digest is None:
        lines.append("Typed source-analysis input: unavailable (catalog or classified modules missing).")
    else:
        lines.append(f"Typed source-analysis input: retained; current admitted encoding SHA-256 {prepared_digest}.")
        lines.append("This establishes input addressability, not historical evaluator identity, replay coverage or success.")
    return finish(0)
