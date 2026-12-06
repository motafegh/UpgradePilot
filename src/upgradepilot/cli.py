"""Command-line interface for the current read-only UpgradePilot investigation.

The CLI owns arguments, environment input, report integration, and shell exit policy. Application
sequencing lives in ``investigation.py`` so future interfaces can reuse the same typed
investigation without duplicating provider/domain orchestration.
"""

from __future__ import annotations

import argparse
import os
import shlex
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from .caller_signature.acquisition import AcquisitionPolicy, AcquisitionSession
from .caller_signature.sample_python import SelectedSamplePythonJob
from .ci.job_log_diagnostic import SelectedCIJob
from .github.actions import GitHubActionsClient
from .github.workflow_definition import SelectedWorkflowJob
from .caller_signature_delivery import (
    investigate_and_deliver_caller_signature, open_caller_signature_checkpoint,
    retained_report_presence, deliver_selected_workflow_report, workspace_publication_handoff,
)
from .github.api import GitHubAcquisitionError, GitHubResponseError
from .github.identity import UpgradePilotInputError, validate_commit_sha
from .investigation import investigate_public_pull_request
from .investigation_inputs import PullRequestRevisionMismatch
from .report import (
    InvestigationReport, ReportFact, ReportSource, ReportSourceUnavailable, render_investigation_report,
    render_original_source, render_report_facts, render_report_source, render_ci_report,
)
from .report_file import (
    ReportSaveError,
    ReportValidationError,
    read_report,
    save_report,
)
from .report_projection import project_investigation_report, project_selected_workflow_view
from .workspace.native_representation import NativeReconstructionError
from .workspace.checkpoint_revision import CheckpointRevision, CheckpointStorageError
from .workspace.checkpoint_store import CheckpointStore
from .workspace.lifecycle_host import InvestigationWorkspaceHost


if TYPE_CHECKING:
    from .report_ci_handoff import Capture, CapturedAttempt


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="upgradepilot",
        description=(
            "Acquire exact dependency, CI, package/upstream, artifact-serviceability, "
            "bounded semantic, and conditionally activated target evidence for a public "
            "GitHub pull request."
        ),
    )
    parser.add_argument(
        "repository", nargs="?", help="Public repository in owner/repository form."
    )
    parser.add_argument(
        "pull_number", nargs="?", type=int, help="GitHub pull-request number."
    )
    parser.add_argument(
        "--github-auth",
        choices=("anonymous", "token-env"),
        default=None,
        help=(
            "GitHub authentication mode (default: anonymous). "
            "Use token-env to explicitly read GITHUB_TOKEN from the environment."
        ),
    )
    parser.add_argument(
        "--save-report",
        metavar="PATH",
        help="Also save the complete report without replacing an existing file.",
    )
    parser.add_argument(
        "--open-report",
        metavar="PATH",
        help="Open a saved report offline without gathering new evidence.",
    )
    parser.add_argument(
        "--compare-reports", nargs=2, metavar=("LEFT", "RIGHT"),
        help="Compare the recorded proposal identity of two selected ordinary reports offline.",
    )
    parser.add_argument(
        "--compare-ci-coverage", nargs=2, metavar=("LEFT", "RIGHT"),
        help="Compare recorded declared-job coverage for the same proposal and exact CI attempt offline.",
    )
    parser.add_argument(
        "--index-reports", action="append", nargs="+", metavar="PATH",
        help="Index 1–16 explicitly selected saved reports for offline comparison selection.",
    )
    parser.add_argument(
        "--review-reports", action="append", nargs=2, metavar=("LEFT", "RIGHT"),
        help="Walk two selected saved reports through proposal and CI review gates offline.",
    )
    parser.add_argument(
        "--experimental-peer-pin", action="append", nargs=5,
        metavar=("BASE_LOCK", "HEAD_LOCK", "CHANGED_PACKAGE", "PEER_PACKAGE", "PEER_RELEASE_JSON"),
        help="Offline declaration comparison for one explicitly selected unchanged peer.",
    )
    parser.add_argument(
        "--experimental-peer-pin-report", action="append", nargs=5,
        metavar=("REPORT", "BASE_LOCK", "HEAD_LOCK", "PEER_PACKAGE", "PEER_RELEASE_JSON"),
        help="Compare one explicit peer using pin values matched to a selected saved proposal offline.",
    )
    inspection = parser.add_mutually_exclusive_group()
    inspection.add_argument(
        "--show-source", metavar="SOURCE_ID",
        help="Inspect one retained original text source in an offline report or Workspace.",
    )
    inspection.add_argument(
        "--show-facts", metavar="SOURCE_ID",
        help="Inspect saved package, artifact capability, or workflow attempt facts with --open-report.",
    )
    parser.add_argument("--evidence-profile", choices=("caller-signature", "caller-signature-ci"),
                        help="Select source-only evidence or explicit source plus exact CI job log.")
    parser.add_argument("--ci-run-id", type=int, metavar="RUN_ID",
                        help="Exact selected historical CI run (combined profile only).")
    parser.add_argument("--ci-run-attempt", type=int, metavar="ATTEMPT",
                        help="Exact selected historical run attempt (combined profile only).")
    parser.add_argument("--ci-job-id", type=int, metavar="JOB_ID",
                        help="Exact selected failed CI job (combined profile only).")
    parser.add_argument("--expected-base", type=validate_commit_sha, metavar="COMMIT_SHA",
                        help="Require this immutable PR base during live investigation.")
    parser.add_argument("--expected-head", type=validate_commit_sha, metavar="COMMIT_SHA",
                        help="Require this immutable PR head during live investigation.")
    parser.add_argument("--source-github-requests", type=int, metavar="COUNT",
                        help="Set the bounded GitHub request allowance for a live caller-signature run.")
    parser.add_argument("--sample-python-workflow", metavar="PATH",
                        help="Check adapter samples against one explicitly selected workflow at the PR head.")
    parser.add_argument("--sample-python-job", metavar="JOB_ID",
                        help="Select the static job ID in --sample-python-workflow.")
    parser.add_argument("--select-workflow", metavar="PATH",
                        help="Select one exact-head workflow for static install declaration evidence when no exact-head runs are available.")
    parser.add_argument("--select-workflow-job", metavar="JOB_ID",
                        help="Select the static job ID in --select-workflow.")
    parser.add_argument("--rank-adapter-samples", action="store_true",
                        help="Select adapter samples using the declared Python line of the selected job.")
    parser.add_argument("--follow-adapter-calls", action="store_true",
                        help="Use reached adapter calls to seek one exact changed-module pair within source limits.")
    parser.add_argument("--workspace-store", metavar="PATH",
                        help="Explicit private store for caller/signature or selected-workflow report delivery.")
    parser.add_argument("--open-workspace", metavar="PATH",
                        help="Open one exact retained Workspace revision offline.")
    parser.add_argument("--revision", metavar="REVISION_ID", help="Exact revision for --open-workspace.")
    inspection.add_argument("--preview-replay", action="store_true",
                        help="Inspect retained caller/signature inputs without replaying or opening a report.")
    inspection.add_argument("--replay-selected-workflow-projection", action="store_true",
                            help="Compare the retained selected-workflow declaration report projection offline.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.experimental_peer_pin_report is not None:
        if (len(args.experimental_peer_pin_report) != 1 or any(value is not None and value is not False
                for name, value in vars(args).items() if name != "experimental_peer_pin_report")):
            parser.error("--experimental-peer-pin-report requires one explicit selection and no other arguments")
        from .dependency.peer_pin import PeerPinView
        from .report_peer_pin import inspect_saved_proposal_peer

        path, *selection = args.experimental_peer_pin_report[0]
        _safe_print(f"Selected saved report: {path!r}.")
        try:
            report = read_report(path)
        except ReportValidationError:
            view = PeerPinView("incomplete", ("Evidence gap: selected saved report rejected or unavailable.",))
        else:
            view = inspect_saved_proposal_peer(report, *selection)
        _safe_print(view.render())
        return 6 if view.outcome == "incomplete" else 0
    if args.experimental_peer_pin is not None:
        if (len(args.experimental_peer_pin) != 1 or any(value is not None and value is not False
                for name, value in vars(args).items() if name != "experimental_peer_pin")):
            parser.error("--experimental-peer-pin requires one explicit selection and no other arguments")
        from .dependency.peer_pin import inspect_peer_pin

        view = inspect_peer_pin(*args.experimental_peer_pin[0])
        _safe_print(view.render())
        return 6 if view.outcome == "incomplete" else 0
    if args.review_reports is not None:
        if (len(args.review_reports) != 1 or any(value is not None and value is not False
                for name, value in vars(args).items() if name != "review_reports")):
            parser.error("--review-reports requires one pair and cannot combine with other modes or arguments")
        return _review_reports(*args.review_reports[0])
    if args.index_reports is not None:
        if any(value is not None and value is not False
               for name, value in vars(args).items() if name != "index_reports"):
            parser.error("--index-reports cannot be combined with any other mode or argument")
        if len(args.index_reports) != 1 or not 1 <= len(args.index_reports[0]) <= 16:
            parser.error("--index-reports requires one explicit list of 1–16 report paths")
        return _index_reports(args.index_reports[0])
    if args.compare_ci_coverage is not None:
        if any(value is not None and value is not False
               for name, value in vars(args).items() if name != "compare_ci_coverage"):
            parser.error("--compare-ci-coverage cannot be combined with any other mode or argument")
        return _compare_ci_coverage(*args.compare_ci_coverage)
    if args.compare_reports is not None:
        if any(value is not None and value is not False
               for name, value in vars(args).items() if name != "compare_reports"):
            parser.error("--compare-reports cannot be combined with any other mode or argument")
        return _compare_reports(*args.compare_reports)
    selected_workflow_job = None
    selection = (args.select_workflow, args.select_workflow_job)
    if any(value is not None for value in selection):
        if (not all(selection) or args.evidence_profile is not None
                or args.open_report is not None or args.open_workspace is not None):
            parser.error("--select-workflow and --select-workflow-job require a live ordinary investigation.")
        try:
            selected_workflow_job = SelectedWorkflowJob(*selection)
        except ValueError as error:
            parser.error(str(error))
    combined = args.evidence_profile == "caller-signature-ci"
    python_job = None
    python_selection = (args.sample_python_workflow, args.sample_python_job)
    if any(value is not None for value in python_selection):
        if (not all(python_selection) or args.evidence_profile not in {"caller-signature", "caller-signature-ci"}
                or args.open_report is not None or args.open_workspace is not None):
            parser.error("--sample-python-workflow and --sample-python-job require a live caller-signature profile.")
        try:
            python_job = SelectedSamplePythonJob(*python_selection, rank_adapters=args.rank_adapter_samples)
        except ValueError as error:
            parser.error(str(error))
    if args.rank_adapter_samples and python_job is None:
        parser.error("--rank-adapter-samples requires --sample-python-workflow and --sample-python-job.")
    if args.follow_adapter_calls and (
        args.evidence_profile not in {"caller-signature", "caller-signature-ci"}
        or args.open_report is not None or args.open_workspace is not None
    ):
        parser.error("--follow-adapter-calls requires a live caller-signature profile.")
    ci_coordinates = (args.ci_run_id, args.ci_run_attempt, args.ci_job_id)
    if combined:
        if (
            any(v is None or v <= 0 for v in ci_coordinates)
            or args.expected_base is None or args.expected_head is None
            or args.workspace_store is None
            or args.open_report is not None or args.open_workspace is not None
        ):
            parser.error(
                "caller-signature-ci requires positive --ci-run-id, --ci-run-attempt, "
                "--ci-job-id, frozen --expected-base/--expected-head and --workspace-store."
            )
    elif any(v is not None for v in ci_coordinates):
        parser.error("--ci-run-id/--ci-run-attempt/--ci-job-id require caller-signature-ci.")
    if (args.expected_base is not None or args.expected_head is not None) and (
        args.open_report is not None or args.open_workspace is not None
    ):
        parser.error("--expected-base/--expected-head require a live investigation")
    if args.source_github_requests is not None and (
        args.evidence_profile not in {"caller-signature", "caller-signature-ci"} or args.open_report is not None or args.open_workspace is not None
    ):
        parser.error("--source-github-requests requires a live caller-signature investigation")
    if args.show_source is not None and args.open_report is None and args.open_workspace is None:
        parser.error("--show-source requires --open-report or --open-workspace")
    if args.show_facts is not None and args.open_report is None:
        parser.error("--show-facts requires --open-report")
    if args.revision is not None and args.open_workspace is None:
        parser.error("--revision requires --open-workspace")
    if args.replay_selected_workflow_projection and args.open_workspace is None:
        parser.error("--replay-selected-workflow-projection requires --open-workspace and --revision")
    if args.preview_replay and (args.open_workspace is None or args.show_source is not None or args.show_facts is not None):
        parser.error("--preview-replay requires --open-workspace and cannot combine with source/fact display")
    if args.open_workspace is not None:
        if not args.revision or any(value is not None for value in (
            args.repository, args.pull_number, args.github_auth, args.save_report,
            args.open_report, args.evidence_profile, args.workspace_store,
        )):
            parser.error("--open-workspace requires --revision and cannot combine with live or report arguments")
        if args.replay_selected_workflow_projection:
            from .workspace.selected_projection_replay import replay_selected_workflow_projection
            try:
                store = CheckpointStore.open(Path(args.open_workspace), read_only=True)
                code, display = replay_selected_workflow_projection(store, args.revision)
            except CheckpointStorageError as error:
                print(f"Replay outcome: refused ({error.reason}).")
                return 9
            _safe_print(display)
            return code
        if args.preview_replay:
            from .workspace.replay_preview import render_replay_input_preview
            try:
                store = CheckpointStore.open(Path(args.open_workspace), read_only=True)
                code, display = render_replay_input_preview(store, args.revision)
            except CheckpointStorageError as error:
                print(f"Replay readiness: unestablished; store refused ({error.reason}).")
                return 9
            _safe_print(display)
            return code
        return _open_workspace(args.open_workspace, args.revision, args.show_source)
    if args.open_report is not None:
        if (
            args.repository is not None
            or args.pull_number is not None
            or args.save_report is not None
            or args.github_auth is not None
            or args.evidence_profile is not None
            or args.workspace_store is not None
        ):
            parser.error(
                "--open-report cannot be combined with investigation, save or authentication arguments"
            )
        try:
            report = read_report(args.open_report)
        except ReportValidationError as exc:
            print(f"Saved report rejected: {exc}")
            return 6
        try:
            if args.show_facts is not None:
                display = render_report_facts(report, args.show_facts)
            elif args.show_source is not None:
                display = render_report_source(report, args.show_source)
            else:
                display = render_investigation_report(report, saved=True)
        except ReportSourceUnavailable as exc:
            print(f"Source unavailable: {exc}")
            return 7
        print(display)
        return 0
    if args.repository is None or args.pull_number is None:
        parser.error("repository and pull_number are required for an investigation")
    if (args.workspace_store is not None and selected_workflow_job is None
            and args.evidence_profile not in {"caller-signature", "caller-signature-ci"}):
        parser.error("--workspace-store requires explicit caller-signature or selected workflow evidence.")
    auth_mode = args.github_auth or "anonymous"
    # Public investigations must not silently adopt an unrelated shell credential.
    token = None
    if auth_mode == "token-env":
        token = os.getenv("GITHUB_TOKEN")
        if not token:
            print(
                "Input rejected: --github-auth token-env requires GITHUB_TOKEN to be set."
            )
            return 2
    if args.evidence_profile in {"caller-signature", "caller-signature-ci"}:
        return _run_caller_signature(args, token, python_job)
    store_path = Path(args.workspace_store).absolute() if args.workspace_store else None
    host = None
    if store_path is not None:
        try:
            store = (CheckpointStore.open(store_path) if store_path.exists()
                     else CheckpointStore.create(store_path, schema_version=2))
            host = InvestigationWorkspaceHost(store=store)
        except CheckpointStorageError as error:
            print(f"Workspace publication unavailable: {error.reason}")
            return 11
    try:
        investigation = investigate_public_pull_request(
            args.repository,
            args.pull_number,
            token=token,
            expected_base=args.expected_base,
            expected_head=args.expected_head,
            **({"selected_workflow_job": selected_workflow_job} if selected_workflow_job is not None else {}),
            **({"workspace_host": host} if host is not None else {}),
        )
    except UpgradePilotInputError as exc:
        print(f"Input rejected: {exc}")
        return 2
    except GitHubAcquisitionError as exc:
        print("Acquisition failed.")
        print(f"Reason: {exc.reason}")
        print(f"Detail: {exc}")
        if exc.status_code is not None:
            print(f"HTTP status: {exc.status_code}")
        return 3
    except (GitHubResponseError, PullRequestRevisionMismatch) as exc:
        print("GitHub response could not establish the required evidence.")
        print(f"Detail: {exc}")
        return 4
    except CheckpointStorageError as exc:
        print(f"Workspace publication unavailable: {exc.reason}")
        if host is not None:
            handoff = workspace_publication_handoff(host, None, ())
            _print_workspace_handoff(handoff.recoverable_revision, store_path=store_path,
                                     attempted=handoff.attempted_revision, attempt_status=handoff.attempt_status,
                                     last_acknowledged=handoff.last_acknowledged_revision)
        return 11
    except NativeReconstructionError as exc:
        print(f"Investigation evidence rejected: {exc}")
        return 8
    except Exception:
        if host is None or not host.publication_blocked:
            raise
        handoff = workspace_publication_handoff(host, None, ())
        print("Workspace publication acknowledgement unavailable.")
        _print_workspace_handoff(handoff.recoverable_revision, store_path=store_path,
                                 attempted=handoff.attempted_revision, attempt_status=handoff.attempt_status,
                                 last_acknowledged=handoff.last_acknowledged_revision)
        return 11

    try:
        report = project_investigation_report(investigation, auth_mode=auth_mode)
    except (NativeReconstructionError, ReportValidationError) as exc:
        print(f"Report projection rejected: {exc}")
        if host is not None:
            _print_workspace_handoff(host.current, store_path=store_path)
        return 8
    print(render_investigation_report(report))
    exit_code = 3 if investigation.ci_acquisition_error is not None else 0
    if host is not None:
        delivery = deliver_selected_workflow_report(host, report)
        for problem in delivery.problems:
            _safe_print(f"Workspace report delivery problem: {problem.stage}; {problem.reason}; {problem.detail}")
            exit_code = 11 if problem.stage == "publication" else 8
        _print_workspace_handoff(delivery.recoverable_revision, store_path=store_path,
                                 attempted=delivery.attempted_revision, attempt_status=delivery.attempt_status,
                                 last_acknowledged=delivery.last_acknowledged_revision)
    if args.save_report is not None:
        try:
            save_report(report, args.save_report)
        except ReportSaveError as exc:
            print(f"Report save failed: {exc}")
            return (exit_code or 5) if host is not None else 5
        print(f"Saved report: {args.save_report}")
    return exit_code


__all__ = ("build_parser", "main")


def _safe_print(value: str) -> None:
    print("".join(c for c in value if c in "\n\t" or c.isprintable()))


def _index_reports(paths: Sequence[str]) -> int:
    from .report_identity import (
        ReportIdentityUnavailable, captured_proposal, describe_captured_proposal,
    )
    from .report_ci_handoff import CIHandoffUnavailable, captured_workflow_attempt, captured_ci_scope

    print("Saved report index: explicit paths in supplied order; offline.")
    incomplete = False
    for index, path in enumerate(paths, 1):
        _safe_print(f"\n[{index}] {path!r}")
        try:
            report = read_report(path)
        except ReportValidationError:
            print("  Saved report rejected or unavailable.")
            incomplete = True
            continue
        _safe_print(f"  Recorded action: {report.action.state}")
        _safe_print("  Reopen: " + shlex.join(("upgradepilot", "--open-report", path)))
        try:
            proposal = captured_proposal(report)
        except ReportIdentityUnavailable as exc:
            _safe_print(f"  Proposal identity not established: {exc}")
            print("  Workflow-attempt identity not admitted without proposal identity.")
            incomplete = True
            continue
        _safe_print("  Admitted proposal: " + describe_captured_proposal(proposal))
        target = proposal.target
        try:
            attempt = captured_workflow_attempt(report, target.repository, target.head_sha)
        except CIHandoffUnavailable as exc:
            _safe_print(f"  Workflow-attempt identity not established: {exc}")
            incomplete = True
            continue
        _safe_print(f"  Recorded workflow: {attempt.scope[0]} at {target.head_sha}")
        _safe_print(f"  Recorded run {attempt.scope[1]} attempt {attempt.scope[2]}")
        _print_attempt_references(path, attempt)
        try:
            scope = captured_ci_scope(report, attempt)
        except CIHandoffUnavailable as exc:
            _safe_print(f"  Declared-job comparison scope not established: {exc}")
            incomplete = True
            continue
        print(f"  Individual declared-job scope admitted: {len(scope.jobs)} recorded instances.")
    print("\nSelection aid only; no pair compared or recommended. "
          "Matching labels or identity alone do not establish pair compatibility, freshness, "
          "equal evidence or action permission.")
    print("Select two paths explicitly for --compare-reports or --compare-ci-coverage.")
    return 6 if incomplete else 0


def _compare_reports(left: str, right: str) -> int:
    from .report_identity import (
        ReportIdentityUnavailable, captured_proposal,
        compare_captured_proposals, describe_captured_proposal,
    )

    proposals = []
    for label, path in (("Left", left), ("Right", right)):
        try:
            proposal = captured_proposal(read_report(path))
        except ReportValidationError:
            print(f"{label}: saved report rejected or unavailable.")
        except ReportIdentityUnavailable as exc:
            print(f"{label}: {exc}")
        else:
            proposals.append(proposal)
            print(f"{label}: {describe_captured_proposal(proposal)}")
    if len(proposals) == 2:
        result = compare_captured_proposals(*proposals)
        print(f"Comparison: {result.state}. {result.detail}")
        comparable = result.state != "identity not established"
    else:
        print("Comparison: identity not established. Reports are not comparable.")
        comparable = False
    print("Recorded identity only; not proof of equal evidence or authenticity. "
          "No current-head claim, findings transfer, merge, or action permission.")
    return 0 if comparable else 6


def _review_reports(left: str, right: str) -> int:
    """One staged read-only review; existing typed gates remain authoritative."""
    from .report_identity import (
        ReportIdentityUnavailable, captured_proposal, compare_captured_proposals,
        describe_captured_proposal,
    )
    from .report_ci_handoff import (
        CIHandoffUnavailable, MissingJobNameFacts, captured_workflow_attempt, compare_ci_captures,
    )

    print("Saved review summary: two explicitly selected reports; offline.")
    print("1. Saved inputs and proposal identity")
    reports, proposals = [], []
    for label, path in (("Left", left), ("Right", right)):
        _safe_print(f"{label}: {path!r}")
        try:
            report = read_report(path)
        except ReportValidationError:
            print("  Saved report rejected or unavailable.")
            continue
        reports.append(report)
        _safe_print(f"  Recorded action: {report.action.state}")
        _safe_print("  Reopen: " + shlex.join(("upgradepilot", "--open-report", path)))
        try:
            proposal = captured_proposal(report)
        except ReportIdentityUnavailable as exc:
            _safe_print(f"  Proposal identity not established: {exc}")
            continue
        proposals.append(proposal)
        _safe_print("  Admitted proposal: " + describe_captured_proposal(proposal))

    if len(reports) != 2:
        print("STOP at saved inputs: both saved reports must be readable.")
        print("Proposal pair comparison, CI comparability and paired observations not evaluated.")
        return _review_limits(6)
    if len(proposals) != 2:
        print("STOP at proposal identity: identity not established for both reports.")
        print("CI comparability and paired observations not evaluated.")
        return _review_limits(6)
    identity = compare_captured_proposals(*proposals)
    print(f"Proposal comparison: {identity.state}. {identity.detail}")
    if identity.state != "same captured proposal":
        print("STOP at proposal identity: same captured proposal required.")
        print("CI comparability and paired observations not evaluated.")
        return _review_limits(6)

    print("\n2. CI comparability")
    try:
        first, second = compare_ci_captures(*reports)
    except (CIHandoffUnavailable, ReportIdentityUnavailable) as exc:
        _safe_print(f"CI comparison refused: {exc}")
        # Separate admitted attempt references explain a refusal without
        # drawing paired conclusions or using a source in the other report.
        for label, path, report, proposal in zip(("Left", "Right"), (left, right),
                                                   reports, proposals, strict=True):
            target = proposal.target
            try:
                attempt = captured_workflow_attempt(report, target.repository, target.head_sha)
            except CIHandoffUnavailable as unavailable:
                _safe_print(f"{label}: workflow-attempt identity not established: {unavailable}")
            else:
                _safe_print(f"{label}: recorded workflow {attempt.scope[0]}; "
                            f"run {attempt.scope[1]} attempt {attempt.scope[2]}.")
                _print_attempt_references(path, attempt)
        missing = exc.__cause__
        if isinstance(missing, MissingJobNameFacts):
            _safe_print(f"Missing retained evidence in refused capture: {missing.attempt.source_id} "
                        f"({missing.attempt.locator}).")
            _safe_print("  Recorded job name facts absent: " + ", ".join(
                f"job_{job_id}_name" for job_id in missing.job_ids))
            print("  Evidence for reconsideration: independently retained reported names for these job IDs "
                  "in this exact attempt, bound to its job identity facts. "
                  "Names from the other capture do not fill this gap.")
            print("  Other requirements remain unchecked; no outcome or comparability inferred.")
        print("STOP at CI comparability: no paired observations displayed.")
        return _review_limits(6)

    print("CI comparison admitted: one exact recorded workflow attempt.")
    print("\n3. Recorded capture observations (differences and unassigned observations)")
    _print_ci_capture_comparison(left, right, reports, first, second, reopen=False)
    return _review_limits(0)


def _review_limits(status: int) -> int:
    print("Review only: no freshness or equal-evidence claim, evidence merge, "
          "findings transfer, or new action permission. Recorded actions unchanged.")
    return status


def _print_attempt_references(path: str, capture: CapturedAttempt, *, reopen: bool = False) -> None:
    _safe_print(f"  Workflow reference {capture.workflow.source_id}: {capture.workflow.locator}")
    _safe_print(f"  Attempt facts {capture.attempt.source_id}: {capture.attempt.locator}")
    if reopen:
        _safe_print("  Reopen: " + shlex.join(("upgradepilot", "--open-report", path)))
    _safe_print("  Inspect attempt: " + shlex.join(("upgradepilot", "--open-report", path,
                                                   "--show-facts", capture.attempt.source_id)))


def _compare_ci_coverage(left: str, right: str) -> int:
    from .report_ci_handoff import CIHandoffUnavailable, compare_ci_captures
    from .report_identity import ReportIdentityUnavailable

    reports = []
    for label, path in (("Left", left), ("Right", right)):
        try:
            reports.append(read_report(path))
        except ReportValidationError:
            print(f"CI comparison refused: {label} saved report rejected or unavailable.")
            return 6
    try:
        first, second = compare_ci_captures(*reports)
    except (CIHandoffUnavailable, ReportIdentityUnavailable) as exc:
        _safe_print(f"CI comparison refused: {exc}")
        return 6

    print("Saved CI coverage handoff: same captured proposal; one exact recorded attempt.")
    identity = {f.name: f.value for f in reports[0].identity}
    _safe_print(f"{identity['repository']} PR #{identity['pull_number']}; "
                f"head {identity['head_sha']}; base {identity['base_sha']}")
    _print_ci_capture_comparison(left, right, reports, first, second)
    return 0


def _print_ci_capture_comparison(
    left: str, right: str, reports: Sequence[InvestigationReport],
    first: Capture, second: Capture, *, reopen: bool = True,
) -> None:
    from .report_ci_handoff import describe_observation

    _safe_print(f"Workflow {first.scope[0]}; run {first.scope[1]} attempt {first.scope[2]}. "
                f"Matching declared instances: {len(first.jobs)}.")
    for label, path, capture, report in zip(("Left", "Right"), (left, right),
                                             (first, second), reports, strict=True):
        _safe_print(f"{label}: aggregate CI {capture.coverage.state} ({capture.coverage.reason}); "
                    f"recorded action {report.action.state}.")
        for question in capture.unknown_questions:
            _safe_print(f"  Recorded unknown: {question}")
        _print_attempt_references(path, capture, reopen=reopen)
    changes = 0
    for scope, a in first.jobs.items():
        b = second.jobs[scope]
        if a.observed_fields == b.observed_fields:
            continue
        changes += 1
        coordinates = ", ".join(f"{name}={value}" for name, value in scope.coordinates)
        _safe_print(f"Declared job {scope.job}; source index {scope.source_index}, "
                    f"slot {scope.slot}; {coordinates or 'ordinary context'}")
        _safe_print(f"  Left: {describe_observation(a)} [{a.assessment_id}]")
        _safe_print(f"  Right: {describe_observation(b)} [{b.assessment_id}]")
    if not changes:
        print("No difference in the compared declared-job correspondence/lifecycle fields.")
    for label, capture in (("Left", first), ("Right", second)):
        for row in capture.unassigned:
            _safe_print(f"{label} unassigned observation: {describe_observation(row)} [{row.assessment_id}]")
    print("Recorded correspondence and lifecycle only; not proof of command execution, "
          "dependency use, installation, test success, regression, or equal evidence. "
          "No findings transferred; neither capture is refreshed or preferred.")


def _print_workspace_handoff(
    revision: CheckpointRevision | None, *, store_path: Path | None,
    attempted: CheckpointRevision | None = None, attempt_status: str = "not_attempted",
    last_acknowledged: CheckpointRevision | None = None,
) -> None:
    if attempted is not None:
        _safe_print(f"Publication attempt: {attempted.revision_id}; exact inspection: {attempt_status}")
        _safe_print(f"Last acknowledged revision: {last_acknowledged.revision_id if last_acknowledged else 'none'}")
    if revision is None:
        print("Workspace: no confirmed revision.")
        return
    families = {r.family for r in revision.boundary.records if r.outcome == "recorded"}
    _safe_print(f"Workspace lineage: {revision.lineage_id}\nConfirmed revision: {revision.revision_id}")
    if "selected_workflow" in families:
        print(f"Selected workflow observation: retained; report: {retained_report_presence(revision)}")
    else:
        print(f"Retained sources: {'caller_signature_sources' in families}; comparison: {'caller_signature_comparison' in families}; report: {retained_report_presence(revision)}")
    if store_path is None:
        print("Workspace durability: volatile-only.")
    else:
        _safe_print(f"Workspace store: {store_path}")
        command = shlex.join(("upgradepilot", "--open-workspace", str(store_path), "--revision", revision.revision_id))
        _safe_print(f"Open confirmed revision: {command}")
        if "selected_workflow" in families:
            from .workspace.selected_projection_replay import selected_projection_replay_availability
            try:
                replay_store = CheckpointStore.open(store_path, read_only=True)
                reason = selected_projection_replay_availability(replay_store, revision.revision_id)
            except CheckpointStorageError as error:
                reason = error.reason
            if reason is None:
                print("Selected projection replay: comparison inputs admitted; not replayed.")
                _safe_print(f"Compare selected projection: {command} --replay-selected-workflow-projection")
            else:
                _safe_print(f"Selected projection replay: unavailable ({reason}).")



def _run_caller_signature(
    args: argparse.Namespace, token: str | None, python_job: SelectedSamplePythonJob | None = None,
) -> int:
    try:
        policy = (AcquisitionPolicy() if args.source_github_requests is None
                  else AcquisitionPolicy(github_requests=args.source_github_requests))
    except ValueError as error:
        print(f"Input rejected: {error}")
        return 2
    store_path = Path(args.workspace_store).absolute() if args.workspace_store else None
    try:
        store = (CheckpointStore.open(store_path) if store_path.exists()
                 else CheckpointStore.create(store_path, schema_version=2)) if store_path else None
    except CheckpointStorageError as error:
        print(f"Workspace publication unavailable: {error.reason}")
        print("Workspace: no confirmed revision.")
        return 11
    host = InvestigationWorkspaceHost(store=store)
    with AcquisitionSession(token=token, policy=policy) as session:
        ci_args = {}
        if args.evidence_profile == "caller-signature-ci":
            ci_args = {
                "selected_ci_job": SelectedCIJob(
                    args.ci_run_id, args.ci_run_attempt, args.ci_job_id,
                ),
                "ci_actions_client": GitHubActionsClient(token=token),
            }
        outcome = investigate_and_deliver_caller_signature(
            args.repository, args.pull_number, session=session, host=host,
            expected_base=args.expected_base, expected_head=args.expected_head,
            selected_sample_python_job=python_job,
            follow_adapter_calls=args.follow_adapter_calls,
            **ci_args,
        )
    codes = {"input": 2, "acquisition": 3, "response": 4, "analysis": 10, "report": 8, "publication": 11}
    priority = {"input": 1, "acquisition": 1, "response": 1, "analysis": 1, "report": 2, "publication": 0}
    problems = sorted(outcome.problems, key=lambda p: priority[p.stage])
    exit_code = codes[problems[0].stage] if problems else 0
    for problem in problems:
        _safe_print(f"Operation problem: {problem.stage}; {problem.reason}; {problem.detail}")
    if outcome.report is not None:
        try:
            print(render_investigation_report(outcome.report))
        except Exception as error:
            print(f"Report rendering failed: {type(error).__name__}")
            exit_code = exit_code or 8
        if args.save_report is not None:
            try:
                save_report(outcome.report, args.save_report)
            except ReportSaveError:
                print("External report file save failed.")
                exit_code = exit_code or 5
            else:
                _safe_print(f"Saved report: {args.save_report}")
    _print_workspace_handoff(outcome.recoverable_revision, store_path=store_path,
                             attempted=outcome.attempted_revision, attempt_status=outcome.attempt_status,
                             last_acknowledged=outcome.last_acknowledged_revision)
    return exit_code


def _open_workspace(path: str, revision_id: str, source_id: str | None) -> int:
    try:
        store = CheckpointStore.open(Path(path), read_only=True)
        opened = open_caller_signature_checkpoint(store, revision_id)
    except (CheckpointStorageError, NativeReconstructionError, ReportValidationError) as error:
        print(f"Workspace revision rejected: {getattr(error, 'reason', type(error).__name__)}")
        return 9
    revision = opened.selected.revision
    if opened.report is not None:
        try:
            display = render_report_source(opened.report, source_id) if source_id else render_investigation_report(opened.report, saved=True)
        except ReportSourceUnavailable as error:
            print(f"Source unavailable: {error}")
            return 7
        print(display)
    elif opened.selected_workflow is not None:
        view = project_selected_workflow_view(opened.selected_workflow)
        if source_id:
            source = next((s for s in view.sources if s.source_id == source_id), None)
            if source is None or source.kind != "workflow_source":
                print("Source unavailable: unknown retained workflow identity.")
                return 7
            try:
                print(render_original_source(source, context=(f"Workspace revision: {revision.revision_id}",)))
            except ReportSourceUnavailable as error:
                print(f"Source unavailable: {error}")
                return 7
        else:
            print("Selected static workflow checkpoint; retained ordinary report/action absent.")
            print(render_ci_report(view))
            source = next(s for s in view.sources if s.kind == "workflow_source")
            if source.retention == "retained_text":
                print(f"Inspect retained workflow with --show-source {source.source_id}.")
    else:
        native = opened.native
        catalog = native.sources.catalog if native.sources else None
        if source_id:
            file = next((f for f in catalog.files if catalog.descriptor(f)["file_id"] == source_id), None) if catalog else None
            if file is None:
                print("Source unavailable: unknown retained file identity.")
                return 7
            descriptor = catalog.descriptor(file)
            scope = next(s for s in catalog.scopes if s.source_id == file.source_id)
            source = ReportSource(source_id, "target_source" if scope.repository == revision.boundary.target.repository else "dependency_source", None,
                                  tuple(ReportFact(k, k.replace("_", " ").capitalize(), str(descriptor[k]))
                                        for k in ("repository", "revision", "path", "content_sha256")),
                                  scope.capture_basis, None, "retained_text", file.content, scope.coverage_limit)
            print(render_original_source(source, context=(f"Workspace revision: {revision.revision_id}",)))
        else:
            print("Selected source checkpoint; retained report/action absent.")
            target = revision.boundary.target
            _safe_print(f"Repository: {target.repository}\nPR: {target.pull_number}\nBase: {target.base_sha}\nHead: {target.head_sha}")
            _safe_print(f"Dependency: {target.normalized_package} {target.old_version} -> {target.proposed_version}")
            if opened.termination is not None and opened.termination.outcome == "failed":
                _safe_print(f"Investigation ended with a failure. {opened.termination.detail}")
            print(f"Acquisition: {native.sources.acquisition.state if native.sources else 'not evaluated'}")
            print(f"Analysis: {native.comparison.state if native.comparison else 'not evaluated'}")
            if catalog:
                for file in catalog.files:
                    _safe_print(f"Retained file: {catalog.descriptor(file)['file_id']} {file.path}")
    if opened.selected_workflow is not None:
        selection = opened.selected_workflow
        print("Selected workflow source: " + ("retained text" if selection.workflow is not None else "no retained text; reference only"))
        _safe_print("Selected workflow disposition: " + ("declared" if selection.declaration is not None else "unresolved") + f" ({selection.reason})")
        print("Selected workflow alone establishes neither actual checkout, execution, installation or resolution nor maintainer advice.")
    print(f"Later revisions excluded: {len(opened.selected.excluded_successor_ids)}")
    _print_workspace_handoff(revision, store_path=Path(path).absolute())
    return 0
