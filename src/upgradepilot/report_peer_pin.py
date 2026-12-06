"""Explicit saved-proposal context for the isolated peer declaration diagnostic.

Recorded proposal identity and supplied pin values can agree without establishing
that the local artifacts are exact repository bytes or CI-consumed inputs.
"""
from __future__ import annotations

from dataclasses import replace

from packaging.version import Version

from .dependency.peer_pin import PeerPinView, inspect_peer_pin
from .dependency.requirements import is_admitted_requirements_file
from .report import InvestigationReport
from .report_identity import ReportIdentityUnavailable, captured_proposal, describe_captured_proposal


def inspect_saved_proposal_peer(
    report: InvestigationReport, base_lock: str, head_lock: str, peer: str, peer_release: str,
) -> PeerPinView:
    context = (
        f"Selected saved report ID: {report.report_id!r}.",
        f"Recorded report action (unchanged): {report.action.state!r}.",
        "Report record and supplied artifacts remain separate; no file-to-revision "
        "binding, freshness, finding transfer or action permission established.",
    )
    try:
        proposal = captured_proposal(report)
    except ReportIdentityUnavailable as error:
        return PeerPinView("incomplete", (*context, f"Evidence gap: recorded proposal unavailable: {error}"))
    target = proposal.target
    context += (f"Recorded proposal: {describe_captured_proposal(proposal)}",)
    # Only a single recorded requirements-family source is in the experimental
    # flat-lock scope. An arbitrary local lock is not a witness to a uv/extra edit.
    if (len(proposal.source_paths) != 1
            or proposal.source_paths[0][1] != "exact_requirement"
            or not is_admitted_requirements_file(proposal.source_paths[0][0])):
        return PeerPinView("incomplete", (*context,
            "Evidence gap: one recorded requirements-family proposal source required."))
    path = proposal.source_paths[0][0]
    context += (f"Recorded proposal source path: {path!r} (not verified against supplied files).",)
    if target.normalized_package is None or target.old_version is None or target.proposed_version is None:
        return PeerPinView("incomplete", (*context, "Evidence gap: recorded exact transition absent."))
    view = inspect_peer_pin(
        base_lock, head_lock, target.normalized_package, peer, peer_release,
        expected_versions=(Version(target.old_version), Version(target.proposed_version)),
    )
    return replace(view, observations=(*context, *view.observations))
