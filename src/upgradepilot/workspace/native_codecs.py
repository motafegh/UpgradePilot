"""Versioned native family contracts used by capture and offline projections.

The roots admit CI/runtime, Python-support and caller/signature material.
Domain-owned layout tables preserve results rather than recomputing them. Unsupported
family/version support is explicit; a readable payload is not decoder authority.
"""

from dataclasses import dataclass, replace

from ..ci.dependency_exercise import DependencyCICoverageResult
from ..ci.dependency_state import RuntimeDependencyStateResult
from ..ci.native_codec import COVERAGE_V2_LAYOUTS, COVERAGE_V3_LAYOUTS, LAYOUTS as CI_LAYOUTS
from ..ci.native_scoped_codec import (
    association_ci_layouts, job_name_prefix_ci_layouts, scoped_ci_layouts,
    shell_execution_ci_layouts,
)
from ..impact.python_support_codec import LAYOUTS as IMPACT_LAYOUTS
from ..caller_signature.source_codec import decode_sources, encode_sources
from ..caller_signature.comparison_codec import decode_comparison, encode_comparison
from ..caller_signature.source_evidence import CallerSignatureSources
from .native_inputs_codec import LAYOUTS as INPUT_LAYOUTS
from .native_representation import (
    Either,
    NativeReconstructionError,
    NativeValueCodec,
    ObjectFields,
    RecordRef,
    SequenceOf,
)


@dataclass(frozen=True, slots=True)
class NativeFamilyContract:
    """Fixed primitive layout or explicit domain codec, plus actual input edges.

    Caller/signature families use their owner codecs (shape=None), because
    normalized cross-file facts require their exact retained source basis.
    Only their tested producer pairs have semantic-version support here.
    """
    owner: str
    shape: object
    inputs: tuple[str, ...]
    producer_method: str | None = None
    producer_version: str | None = None


def _optional(variant: str) -> Either:
    return Either((RecordRef(variant), type(None)))


FAMILY_CONTRACTS = {
    "investigation_inputs": NativeFamilyContract(
        "investigation",
        ObjectFields(
            (
                ("pull_request", RecordRef("pull_request_identity")),
                ("changed_files", SequenceOf(RecordRef("changed_file"))),
                (
                    "dependency_result",
                    Either(
                        (
                            RecordRef("dependency_version_change"),
                            RecordRef("dependency_change_problem"),
                        )
                    ),
                ),
                (
                    "source_contexts",
                    SequenceOf(
                        Either(
                            (
                                RecordRef("requirements_file_dependency_context"),
                                RecordRef("constraints_file_dependency_context"),
                                RecordRef("uv_lock_dependency_context"),
                                RecordRef(
                                    "pyproject_optional_extra_dependency_context"
                                ),
                                RecordRef("pyproject_dependency_group_context"),
                            )
                        )
                    ),
                ),
            )
        ),
        (),
    ),
    "ci_inputs": NativeFamilyContract(
        "ci.dependency_exercise",
        SequenceOf(RecordRef("workflow_dependency_coverage_input")),
        ("investigation_inputs",),
    ),
    "ci_coverage": NativeFamilyContract(
        "ci.dependency_exercise",
        _optional("dependency_ci_coverage_result"),
        ("investigation_inputs", "ci_inputs"),
    ),
    "runtime_dependency_state": NativeFamilyContract(
        "ci.dependency_state",
        _optional("runtime_dependency_state_result"),
        ("investigation_inputs", "ci_inputs", "ci_coverage"),
    ),
    "upstream_authority": NativeFamilyContract(
        "upstream.interval",
        Either(
            (
                RecordRef("authoritative_upstream_interval_evidence"),
                RecordRef("upstream_interval_authority_problem"),
                type(None),
            )
        ),
        ("investigation_inputs",),
    ),
    "upstream_support_drop": NativeFamilyContract(
        "upstream.claim",
        Either(
            (
                RecordRef("grounded_python_support_drop_claim"),
                RecordRef("upstream_support_drop_claim_problem"),
                type(None),
            )
        ),
        ("investigation_inputs", "upstream_authority"),
    ),
    "python_support_pre_assessment": NativeFamilyContract(
        "impact.python_support",
        _optional("python_support_drop_impact_assessment"),
        ("investigation_inputs", "upstream_support_drop"),
    ),
    "python_support_selection": NativeFamilyContract(
        "impact.python_support",
        _optional("python_support_drop_investigation_selection"),
        ("python_support_pre_assessment",),
    ),
    "target_python": NativeFamilyContract(
        "target.python",
        ObjectFields(
            (
                (
                    "source",
                    Either(
                        (
                            RecordRef("repository_text_file"),
                            RecordRef("unavailable_repository_file"),
                            type(None),
                        )
                    ),
                ),
                (
                    "result",
                    Either(
                        (
                            RecordRef("target_python_declaration"),
                            RecordRef("target_python_declaration_problem"),
                            type(None),
                        )
                    ),
                ),
            )
        ),
        ("investigation_inputs", "python_support_selection"),
    ),
    "target_relevance": NativeFamilyContract(
        "target.relevance",
        _optional("target_python_relevance_result"),
        ("upstream_support_drop", "target_python"),
    ),
    "python_support_post_assessment": NativeFamilyContract(
        "impact.python_support",
        _optional("python_support_drop_impact_assessment"),
        ("python_support_pre_assessment", "target_relevance"),
    ),
    "pull_request_description": NativeFamilyContract(
        "github.pull_request",
        _optional("pull_request_description_observation"),
        ("investigation_inputs",),
    ),
    "caller_signature_sources": NativeFamilyContract(
        "caller_signature.acquisition", None, ("investigation_inputs",),
        "workspace.native_capture.NativeInvestigationCapture.capture_caller_signature_sources", "1",
    ),
    "caller_signature_comparison": NativeFamilyContract(
        "caller_signature.analysis", None, ("investigation_inputs", "caller_signature_sources"),
        "workspace.native_capture.NativeInvestigationCapture.capture_caller_signature_comparison", "1",
    ),
}

# Opt-in, additional native material is not a new default capture placeholder.
# Existing family ordering/count and historical default snapshots stay unchanged.
_OPTIONAL_FAMILY_CONTRACTS = {
    "selected_workflow": NativeFamilyContract(
        "ci.selected_workflow", RecordRef("selected_workflow_observation"),
        ("investigation_inputs", "ci_coverage"),
        "workspace.native_capture.NativeInvestigationCapture.capture_selected_workflow", "1",
    ),
    "ci_job_log_diagnostic": NativeFamilyContract(
        "ci.job_log_diagnostic", _optional("ci_job_log_diagnostic"),
        ("investigation_inputs",),
        "workspace.native_capture.NativeInvestigationCapture.capture_ci_job_log", "1",
    ),
}

_CI_COVERAGE_V2 = replace(
    FAMILY_CONTRACTS["ci_coverage"], shape=_optional("dependency_ci_coverage_result_v2")
)
_CI_COVERAGE_V3 = replace(
    FAMILY_CONTRACTS["ci_coverage"], shape=_optional("dependency_ci_coverage_result_v3")
)
_CALLER_SIGNATURE_SOURCES_V2 = replace(FAMILY_CONTRACTS["caller_signature_sources"], producer_version="2")
_CALLER_SIGNATURE_SOURCES_V3 = replace(FAMILY_CONTRACTS["caller_signature_sources"], producer_version="3")
_CALLER_SIGNATURE_SOURCES_V4 = replace(FAMILY_CONTRACTS["caller_signature_sources"], producer_version="4")
_CALLER_SIGNATURE_SOURCES_V5 = replace(FAMILY_CONTRACTS["caller_signature_sources"], producer_version="5")
_VALUES = NativeValueCodec(
    INPUT_LAYOUTS + CI_LAYOUTS + COVERAGE_V2_LAYOUTS + COVERAGE_V3_LAYOUTS + IMPACT_LAYOUTS
)
_SCOPED_LAYOUTS = scoped_ci_layouts(
    INPUT_LAYOUTS + CI_LAYOUTS + COVERAGE_V2_LAYOUTS + COVERAGE_V3_LAYOUTS
)
_SCOPED_VALUES = NativeValueCodec(_SCOPED_LAYOUTS)
# Scoped CI inputs retain prepared workflow instances across all admitted runs.
# A captured 86-job case used 319,041 structural tokens in this family alone.
_SCOPED_CI_INPUT_VALUES = NativeValueCodec(
    _SCOPED_LAYOUTS, structural_token_limit=512 * 1024,
)
_ASSOCIATION_LAYOUTS = association_ci_layouts(_SCOPED_LAYOUTS)
_ASSOCIATION_VALUES = NativeValueCodec(_ASSOCIATION_LAYOUTS)
_SHELL_EXECUTION_LAYOUTS = shell_execution_ci_layouts(_ASSOCIATION_LAYOUTS)
_SHELL_EXECUTION_VALUES = NativeValueCodec(_SHELL_EXECUTION_LAYOUTS)
_JOB_NAME_PREFIX_VALUES = NativeValueCodec(job_name_prefix_ci_layouts(_SHELL_EXECUTION_LAYOUTS))
SCOPED_CI_FAMILIES = {
    "ci_inputs": (2, "investigation_inputs.prepare_ci_evidence"),
    "ci_coverage": (4, "ci.dependency_exercise.evaluate_dependency_ci_coverage"),
    "runtime_dependency_state": (2, "ci.dependency_state.evaluate_runtime_dependency_state"),
}
SCOPED_CI_PRODUCER_VERSION = "1"
ASSOCIATION_COVERAGE_CODEC = 5
ASSOCIATION_PRODUCER_VERSION = "2"
SHELL_EXECUTION_CI_CODECS = {"ci_coverage": 6, "runtime_dependency_state": 3}
JOB_NAME_PREFIX_COVERAGE_CODEC = 7


def uses_shell_execution_codec(family: str, version: int) -> bool:
    return type(version) is int and SHELL_EXECUTION_CI_CODECS.get(family) == version


def requires_shell_execution_layout(
    coverage: DependencyCICoverageResult | None, runtime: RuntimeDependencyStateResult | None,
) -> bool:
    if runtime is not None and any(item.execution is not None for item in runtime.assessments):
        return True
    return coverage is not None and any(
        item.whole_step_relation == "later_ordinary_command_in_straight_line_script"
        or item.shell_startup_blocker is not None
        for workflow in coverage.workflows
        for item in (*workflow.consumptions, *workflow.invocations)
    )


def _scoped_family(family: str, version: int) -> bool:
    return type(version) is int and family in SCOPED_CI_FAMILIES and (
        version == SCOPED_CI_FAMILIES[family][0]
    )


def family_contract(family: str, version: int = 1) -> NativeFamilyContract:
    if type(version) is int and version == JOB_NAME_PREFIX_COVERAGE_CODEC and family == "ci_coverage":
        return replace(
            _CI_COVERAGE_V3,
            producer_method=SCOPED_CI_FAMILIES[family][1],
            producer_version="4",
        )
    if uses_shell_execution_codec(family, version):
        return replace(
            _CI_COVERAGE_V3 if family == "ci_coverage" else FAMILY_CONTRACTS[family],
            producer_method=SCOPED_CI_FAMILIES[family][1],
            producer_version="3" if family == "ci_coverage" else "2",
        )
    if type(version) is int and version == ASSOCIATION_COVERAGE_CODEC and family == "ci_coverage":
        return replace(
            _CI_COVERAGE_V3,
            producer_method=SCOPED_CI_FAMILIES[family][1],
            producer_version=ASSOCIATION_PRODUCER_VERSION,
        )
    if _scoped_family(family, version):
        return replace(
            _CI_COVERAGE_V3 if family == "ci_coverage" else FAMILY_CONTRACTS[family],
            producer_method=SCOPED_CI_FAMILIES[family][1],
            producer_version=SCOPED_CI_PRODUCER_VERSION,
        )
    if type(version) is int and version == 3 and family == "ci_coverage":
        return _CI_COVERAGE_V3
    if type(version) is int and version == 2 and family == "ci_coverage":
        return _CI_COVERAGE_V2
    if type(version) is int and version == 2 and family == "caller_signature_sources":
        return _CALLER_SIGNATURE_SOURCES_V2
    if type(version) is int and version == 3 and family == "caller_signature_sources":
        return _CALLER_SIGNATURE_SOURCES_V3
    if type(version) is int and version == 4 and family == "caller_signature_sources":
        return _CALLER_SIGNATURE_SOURCES_V4
    if type(version) is int and version == 5 and family == "caller_signature_sources":
        return _CALLER_SIGNATURE_SOURCES_V5
    if type(version) is not int or version != 1:
        raise NativeReconstructionError(
            "unsupported_native_codec",
            f"No admitted {family!r} codec version {version!r}.",
        )
    if family in _OPTIONAL_FAMILY_CONTRACTS:
        return _OPTIONAL_FAMILY_CONTRACTS[family]
    if family not in FAMILY_CONTRACTS:
        raise NativeReconstructionError(
            "unsupported_native_codec",
            f"No admitted {family!r} codec version {version!r}.",
        )
    return FAMILY_CONTRACTS[family]


def _value_codec(family: str, version: int) -> NativeValueCodec:
    if family == "ci_coverage" and version == JOB_NAME_PREFIX_COVERAGE_CODEC:
        return _JOB_NAME_PREFIX_VALUES
    if uses_shell_execution_codec(family, version):
        return _SHELL_EXECUTION_VALUES
    if family == "ci_coverage" and version == ASSOCIATION_COVERAGE_CODEC:
        return _ASSOCIATION_VALUES
    if family == "ci_inputs" and _scoped_family(family, version):
        return _SCOPED_CI_INPUT_VALUES
    return _SCOPED_VALUES if _scoped_family(family, version) else _VALUES


def encode_native_value(
    family: str, value: object, *, version: int = 1, sources: CallerSignatureSources | None = None,
) -> bytes:
    contract = family_contract(family, version)
    if (
        family == "ci_coverage" and version != JOB_NAME_PREFIX_COVERAGE_CODEC
        and isinstance(value, DependencyCICoverageResult) and value.has_job_name_prefix_exclusions
    ):
        raise NativeReconstructionError(
            "unsupported_native_codec", "CI coverage layout cannot retain job-name prefix exclusions."
        )
    if family == "ci_coverage" and version == 1 and isinstance(value, DependencyCICoverageResult):
        if any(item.version_requests is not None or item.version_request_jobs for item in value.workflows):
            raise NativeReconstructionError(
                "unsupported_native_codec", "Version 1 cannot retain static version requests."
            )
    if family == "caller_signature_sources":
        return encode_sources(value, version=version)
    if family == "caller_signature_comparison":
        return encode_comparison(value, sources)
    return _value_codec(family, version).encode(value, contract.shape)


def decode_native_value(family: str, version: int, payload: bytes, *, sources: CallerSignatureSources | None = None) -> object:
    contract = family_contract(family, version)
    if family == "caller_signature_sources":
        return decode_sources(payload, version=version)
    if family == "caller_signature_comparison":
        return decode_comparison(payload, sources)
    return _value_codec(family, version).decode(payload, contract.shape)
