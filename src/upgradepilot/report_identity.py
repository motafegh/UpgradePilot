"""Read-only handoff comparison of two explicitly selected ordinary report records.

Identity is a comparison of recorded, source-linked claims, not authentication,
revision discovery, evidence equality, or permission to transfer findings.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal
from urllib.parse import quote

from packaging.version import Version

from .dependency.requirements import is_exact_requirement_file
from .github.identity import validate_commit_sha, validate_pull_number, validate_repository
from .package_identity import normalize_package_name
from .report import InvestigationReport, ReportFact
from .repository_path import repository_relative_parts
from .workspace.native_boundary import ExactInvestigationTarget


class ReportIdentityUnavailable(ValueError):
    """The recorded proposal cannot be established within this consumer's scope."""


@dataclass(frozen=True, slots=True)
class CapturedProposal:
    target: ExactInvestigationTarget
    source_paths: tuple[tuple[str, str], ...]


def _facts(facts: tuple[ReportFact, ...]) -> dict[str, str]:
    result = {fact.name: fact.value for fact in facts}
    if len(result) != len(facts):
        raise ReportIdentityUnavailable("Duplicate identity facts.")
    return result


def captured_proposal(report: InvestigationReport) -> CapturedProposal:
    """Admit only known ordinary generators and their coherent owner/source links."""
    if report.generator_version not in {"7", "8", "9", "10", "11", "12"}:
        raise ReportIdentityUnavailable("Unsupported ordinary report generator.")
    try:
        identity = _facts(report.identity)
        repository = identity["repository"]
        number = validate_pull_number(int(identity["pull_number"]))
        base, head = identity["base_sha"], identity["head_sha"]
        if (
            validate_repository(repository) != repository
            or str(number) != identity["pull_number"]
            or validate_commit_sha(base) != base
            or validate_commit_sha(head) != head
            or base == head
            or identity["author"] != "dependabot[bot]"
        ):
            raise ReportIdentityUnavailable("Exact Dependabot PR identity is not established.")
        assessment, = (a for a in report.assessments if a.assessment_id == "dependency")
        if (assessment.owner, assessment.state, assessment.status, assessment.reason) != (
            "dependency.change", "supported", "available", "recorded_owner_result"
        ):
            raise ReportIdentityUnavailable("Supported exact dependency transition is absent.")
        facts = _facts(assessment.facts)
        package, normalized = facts["package"], facts["normalized_package"]
        old, proposed = facts["old_version"], facts["proposed_version"]
        if (
            not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?", package)
            or normalize_package_name(package) != normalized
            or not all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.!+_-]*", v) for v in (old, proposed))
            or Version(old) == Version(proposed)
        ):
            raise ReportIdentityUnavailable("Exact Python package/version identity is inconsistent.")
        links = [s for s in report.sources if s.source_id in assessment.source_ids]
        pr, = (s for s in links if s.kind == "pull_request")
        producer, = (s for s in links if s.kind == "producer_assessment")
        sources = [s for s in links if s.kind == "dependency_source"]
        if (not sources or len(links) != len(sources) + 2
                or len(links) != len(assessment.source_ids)):
            raise ReportIdentityUnavailable("Required proposal source links are incomplete.")
        pr_facts = _facts(pr.identity)
        if (
            pr.locator != f"https://github.com/{repository}/pull/{number}"
            or pr.method != "exact PR base/head identity acquisition; initial PR body observation"
            or any(pr_facts.get(k) != identity[k] for k in
                   ("repository", "pull_number", "base_sha", "head_sha", "author"))
        ):
            raise ReportIdentityUnavailable("PR source disagrees with the recorded identity.")
        record = _facts(producer.identity)
        if (
            producer.method != assessment.owner
            or record != dict(facts, assessment_id="dependency", state="supported",
                              reason="recorded_owner_result")
        ):
            raise ReportIdentityUnavailable("Dependency producer and assessment disagree.")
        paths = set()
        changed = {v for k, v in facts.items() if k.startswith("changed_file_")}
        for source in sources:
            source_facts = _facts(source.identity)
            path, kind = source_facts["path"], source_facts["format"]
            parts = repository_relative_parts(path)
            supported = parts and (
                (kind == "exact_requirement" and is_exact_requirement_file(path)
                 and source.method == "changed_file_patch")
                or (kind == "uv_lock" and parts[-1] == "uv.lock"
                    and source.method == "exact_base_head_files")
                or (kind == "pyproject_optional_extra" and parts[-1] == "pyproject.toml"
                    and source.method == "exact_base_head_files")
            )
            if (
                not supported or f"{path} (modified)" not in changed
                or source_facts.get("base_sha") != base or source_facts.get("head_sha") != head
                or source.locator != f"https://github.com/{repository}/blob/{head}/{quote(path, safe='/')}"
                or (path, kind) in paths
            ):
                raise ReportIdentityUnavailable("Dependency source does not bind the exact revision.")
            paths.add((path, kind))
        # A requirements or uv.lock change must participate in the admitted
        # consensus. A pyproject edit can be neutral to dependency analysis.
        for entry in changed:
            path, sep, status = entry.rpartition(" (")
            if not sep or not status.endswith(")"):
                raise ReportIdentityUnavailable("Changed-file identity is incomplete.")
            parts = repository_relative_parts(path)
            if not parts:
                raise ReportIdentityUnavailable("Changed-file identity is invalid.")
            required = ("exact_requirement" if is_exact_requirement_file(path)
                        else "uv_lock" if parts[-1] == "uv.lock" else None)
            if required is not None and (path, required) not in paths:
                raise ReportIdentityUnavailable("An admitted changed dependency source is missing.")
        return CapturedProposal(
            ExactInvestigationTarget(repository, number, base, head, normalized, old, proposed),
            tuple(sorted(paths)),
        )
    except ReportIdentityUnavailable:
        raise
    except (KeyError, ValueError) as exc:
        raise ReportIdentityUnavailable("Required exact identity facts are absent or invalid.") from exc


@dataclass(frozen=True, slots=True)
class ReportIdentityComparison:
    state: Literal["same captured proposal", "different head/base", "identity not established"]
    detail: str


def compare_captured_proposals(left: CapturedProposal, right: CapturedProposal) -> ReportIdentityComparison:
    a, b = left.target, right.target
    if (a.repository, a.pull_number) != (b.repository, b.pull_number):
        return ReportIdentityComparison("identity not established", "Different repository or PR; not comparable.")
    if (a.base_sha, a.head_sha) != (b.base_sha, b.head_sha):
        changed = ", ".join(name for name in ("base", "head")
                            if getattr(a, name + "_sha") != getattr(b, name + "_sha"))
        return ReportIdentityComparison("different head/base", f"Captured {changed} differs.")
    if a != b or left.source_paths != right.source_paths:
        return ReportIdentityComparison("identity not established",
                                        "Same base/head but inconsistent admitted proposal identity.")
    return ReportIdentityComparison("same captured proposal",
                                    "Exact repository/PR, base/head and admitted transition agree.")


def describe_captured_proposal(proposal: CapturedProposal) -> str:
    t = proposal.target
    return (f"{t.repository} PR #{t.pull_number}\n"
            f"  Base: {t.base_sha}\n  Head: {t.head_sha}\n"
            f"  Proposal: {t.normalized_package} {t.old_version} -> {t.proposed_version}")
