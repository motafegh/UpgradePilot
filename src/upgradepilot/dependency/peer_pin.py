"""Experimental, explicit offline co-pin declaration inspection.

Only caller-selected local artifacts are read. No report, CI, resolver, acquisition,
or maintainer-action owner consumes this result.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass
from typing import Literal

from packaging.requirements import InvalidRequirement, Requirement
from packaging.version import InvalidVersion, Version

from ..package_identity import normalize_package_name

_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?")
_PIN = re.compile(r"([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)==([A-Za-z0-9][A-Za-z0-9.!+_-]*)")
_MAX_LOCK_BYTES = 1024 * 1024
_MAX_RELEASE_BYTES = 8 * 1024 * 1024
_MAX_REQUIREMENT_LENGTH = 4096


class EvidenceUnavailable(ValueError):
    """A premise of the narrow declaration comparison is missing or unsupported."""


@dataclass(frozen=True, slots=True)
class ExactPin:
    version: Version
    line: int


@dataclass(frozen=True, slots=True)
class PeerPinView:
    outcome: Literal["satisfies", "conflicts", "incomplete"]
    observations: tuple[str, ...]
    base_outcome: Literal["satisfies", "conflicts", "incomplete"] = "incomplete"

    @property
    def transition(self) -> str:
        if "incomplete" in (self.base_outcome, self.outcome):
            return "not established"
        return {
            ("satisfies", "satisfies"): "both satisfy",
            ("satisfies", "conflicts"): "new exclusion under this declaration",
            ("conflicts", "satisfies"): "exclusion removed under this declaration",
            ("conflicts", "conflicts"): "both excluded under this declaration",
        }[(self.base_outcome, self.outcome)]

    def render(self) -> str:
        return "\n".join((
            "Experimental offline explicit-peer declaration view",
            *self.observations,
            f"Base pin relation to same declaration: {self.base_outcome}.",
            f"Declared constraint relation: {self.outcome}.",
            f"Declared relation transition: {self.transition}.",
            "Limits: supplied file identities only; no proof of repository revision, "
            "CI consumption, effective index, artifact or installed environment.",
            "No resolution, CI failure causation, compatibility verdict or "
            "recommendation inferred; existing admission and abstention unchanged.",
        ))


def _name(value: object) -> str:
    if not isinstance(value, str) or len(value) > 256 or not _NAME.fullmatch(value):
        raise EvidenceUnavailable("Valid plain distribution name required.")
    return normalize_package_name(value)


def _read(path: str, label: str, limit: int, observations: list[str]) -> str:
    # Require regular files, and bound actual bytes read even if a file grows.
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise EvidenceUnavailable(f"{label}: regular local file required.")
            raw = stream.read(limit + 1)
    except OSError:
        raise EvidenceUnavailable(f"{label}: selected local file missing or unreadable.") from None
    if len(raw) > limit:
        raise EvidenceUnavailable(f"{label}: byte limit exceeded.")
    observations.append(f"{label}: {path!r}; SHA-256 {hashlib.sha256(raw).hexdigest()}")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise EvidenceUnavailable(f"{label}: invalid UTF-8.") from None


def _exact_pins(text: str, label: str) -> dict[str, ExactPin]:
    pins: dict[str, ExactPin] = {}
    for number, line in enumerate(text.splitlines(), 1):
        value = line.strip()
        if not value or value.startswith("#"):
            continue
        match = _PIN.fullmatch(value)
        if not match or len(value) > _MAX_REQUIREMENT_LENGTH:
            raise EvidenceUnavailable(f"{label} line {number}: unsupported non-plain exact pin.")
        name = _name(match[1])
        if name in pins:
            raise EvidenceUnavailable(f"{label} line {number}: duplicate normalized pin for {name}.")
        try:
            version = Version(match[2])
        except InvalidVersion:
            raise EvidenceUnavailable(f"{label} line {number}: invalid exact version.") from None
        pins[name] = ExactPin(version, number)
    return pins


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise EvidenceUnavailable("Peer release metadata: duplicate JSON key.")
        result[key] = value
    return result


def _invalid_constant(value: str) -> None:
    raise EvidenceUnavailable("Peer release metadata: non-JSON numeric constant.")


def _declared_requirement(
    text: str, peer: str, version: Version, changed: str,
) -> tuple[Requirement, str, int]:
    try:
        payload = json.loads(text, object_pairs_hook=_unique_object, parse_constant=_invalid_constant)
    except (ValueError, RecursionError) as error:
        if isinstance(error, EvidenceUnavailable):
            raise
        raise EvidenceUnavailable("Peer release metadata: malformed JSON.") from None
    info = payload.get("info") if isinstance(payload, dict) else None
    if not isinstance(info, dict):
        raise EvidenceUnavailable("Peer release metadata: info object missing or malformed.")
    try:
        recorded = info.get("version")
        exact_identity = (
            _name(info.get("name")) == peer
            and isinstance(recorded, str) and len(recorded) <= _MAX_REQUIREMENT_LENGTH
            and Version(recorded) == version
        )
    except (InvalidVersion, EvidenceUnavailable):
        exact_identity = False
    if not exact_identity:
        raise EvidenceUnavailable("Peer release metadata: exact unchanged peer name/version not established.")
    requirements = info.get("requires_dist")
    if not isinstance(requirements, list):
        raise EvidenceUnavailable("Peer release metadata: info.requires_dist missing or malformed.")
    matches = []
    for index, raw in enumerate(requirements):
        if not isinstance(raw, str) or not raw or len(raw) > _MAX_REQUIREMENT_LENGTH:
            raise EvidenceUnavailable(f"Peer release metadata: invalid info.requires_dist[{index}].")
        try:
            requirement = Requirement(raw)
        except InvalidRequirement:
            raise EvidenceUnavailable(f"Peer release metadata: malformed info.requires_dist[{index}].") from None
        if normalize_package_name(requirement.name) == changed:
            matches.append((requirement, raw, index))
    if not matches:
        raise EvidenceUnavailable("Peer release metadata: no declared requirement for selected changed package.")
    if len(matches) != 1:
        raise EvidenceUnavailable("Peer release metadata: multiple declarations for selected changed package.")
    return matches[0]


def inspect_peer_pin(
    base_lock: str, head_lock: str, changed_package: str, peer_package: str, peer_release: str,
    *, expected_versions: tuple[Version, Version] | None = None,
) -> PeerPinView:
    observations: list[str] = []
    try:
        changed, peer = _name(changed_package), _name(peer_package)
        if changed == peer:
            raise EvidenceUnavailable("Changed package and unchanged peer must be distinct.")
        observations.append(f"Selected changed package: {changed}; selected peer: {peer}.")
        base = _exact_pins(_read(base_lock, "Base lock", _MAX_LOCK_BYTES, observations), "Base lock")
        head = _exact_pins(_read(head_lock, "Head lock", _MAX_LOCK_BYTES, observations), "Head lock")
        for name in (changed, peer):
            for label, pins in (("Base lock", base), ("Head lock", head)):
                if name not in pins:
                    raise EvidenceUnavailable(f"{label}: exact pin for {name} missing.")
            observations.append(
                f"{name}: base {base[name].version} (line {base[name].line}); "
                f"head {head[name].version} (line {head[name].line})."
            )
        if base[changed].version == head[changed].version:
            raise EvidenceUnavailable("Changed package: distinct proposed pin not established.")
        if expected_versions is not None:
            if (base[changed].version, head[changed].version) != expected_versions:
                raise EvidenceUnavailable("Supplied changed pins do not match recorded proposal values.")
            observations.append("Saved proposal alignment: supplied changed pin values match.")
        if base[peer].version != head[peer].version:
            raise EvidenceUnavailable("Selected peer: unchanged exact pin not established.")
        metadata = _read(peer_release, "Peer release metadata", _MAX_RELEASE_BYTES, observations)
        requirement, raw, index = _declared_requirement(metadata, peer, head[peer].version, changed)
        observations.append(f"Release identity matched: {peer}=={head[peer].version} (info.name, info.version).")
        observations.append(f"Exact peer declaration (info.requires_dist[{index}]): {raw!r}")
        if requirement.marker is not None or requirement.extras or requirement.url:
            raise EvidenceUnavailable("Peer declaration: marker, extras or direct URL applicability unsupported.")
        if not requirement.specifier or any(s.operator == "===" for s in requirement.specifier):
            raise EvidenceUnavailable("Peer declaration: supported version constraint missing.")
        # Membership only, including explicit prerelease pins; this is not resolver policy.
        base_satisfies = requirement.specifier.contains(base[changed].version, prereleases=True)
        head_satisfies = requirement.specifier.contains(head[changed].version, prereleases=True)
        return PeerPinView(
            "satisfies" if head_satisfies else "conflicts",
            tuple(observations),
            "satisfies" if base_satisfies else "conflicts",
        )
    except EvidenceUnavailable as error:
        observations.append(f"Evidence gap: {error}")
        return PeerPinView("incomplete", tuple(observations))
