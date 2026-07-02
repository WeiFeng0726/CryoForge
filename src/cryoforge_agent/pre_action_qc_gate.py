from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Mapping

from .qc_gate import (
    POLICY_VERSION,
    REFERENCE_GUIDED_ACTIONS,
    BACKBONE_ONLY_LOW_DENSITY_ACTIONS,
    SIDECHAIN_DETAIL_ACTIONS,
    LOW_CONFIDENCE_SIDECHAIN_COMPLETION_ACTIONS,
    _clean,
    af_use_policy,
    combined_map_support_class,
    is_short_region,
    has_modelable_low_density_signal,
    low_density_backbone_only_allowed,
    low_density_reference_guided_allowed,
    low_density_sidechain_completion_allowed,
    reference_conflicts_with_map,
    reference_locally_compatible,
    map_support_state,
)
from .stage_policy import action_kind


@dataclass(frozen=True)
class PreActionGateDecision:
    pre_action_qc_gate_label: str
    pre_action_qc_gate_decision: str
    pre_action_qc_gate_actionability_class: str
    pre_action_qc_gate_reason: str
    pre_action_qc_gate_map_support_class: str
    pre_action_qc_gate_af_use_policy: str
    pre_action_qc_gate_allowed_flag: str
    pre_action_qc_gate_low_confidence_flag: str
    pre_action_qc_gate_stage4_route_flag: str
    pre_action_qc_gate_policy_version: str = POLICY_VERSION


def _decision(
    label: str,
    decision: str,
    actionability_class: str,
    reason: str,
    row: Mapping[str, object],
    *,
    allowed: bool,
    low_confidence: bool = False,
    stage4: bool = False,
) -> PreActionGateDecision:
    return PreActionGateDecision(
        pre_action_qc_gate_label=label,
        pre_action_qc_gate_decision=decision,
        pre_action_qc_gate_actionability_class=actionability_class,
        pre_action_qc_gate_reason=reason,
        pre_action_qc_gate_map_support_class=combined_map_support_class(row),
        pre_action_qc_gate_af_use_policy=af_use_policy(row),
        pre_action_qc_gate_allowed_flag="1" if allowed else "0",
        pre_action_qc_gate_low_confidence_flag="1" if low_confidence else "0",
        pre_action_qc_gate_stage4_route_flag="1" if stage4 else "0",
    )


def classify_pre_action_qc_gate(row: Mapping[str, object], action_name: str = "") -> PreActionGateDecision:
    """Classify a candidate action before job submission.

    This gate is intentionally independent of any post-action gold/benchmark
    label. It only asks whether this action is admissible for the current
    region under map, half-map/FSC-Q, local modelability, and local reference
    compatibility evidence.
    """

    action = _clean(action_name or row.get("action_name", ""))
    kind = action_kind(action)
    support_state = map_support_state(row)
    short_region = is_short_region(row)
    modelable = has_modelable_low_density_signal(row)
    ref_ok = reference_locally_compatible(row)
    ref_conflict = reference_conflicts_with_map(row)

    if kind == "route_preflight":
        return _decision(
            "route_preflight_allowed",
            "allow_route_preflight",
            "route_preflight",
            "route/preflight actions may run before structural repair because they do not commit coordinates",
            row,
            allowed=True,
        )

    if kind != "repair":
        return _decision(
            "unknown_action_blocked",
            "block_unknown_action",
            "unknown",
            f"unknown action kind for {action or 'blank'}",
            row,
            allowed=False,
        )

    if support_state == "map_supported":
        return _decision(
            "map_supported_repair_allowed",
            "allow_high_confidence_repair",
            "map_supported",
            "local full/half-map support is sufficient for high-confidence action testing",
            row,
            allowed=True,
        )

    if support_state == "map_unsupported":
        if action in LOW_CONFIDENCE_SIDECHAIN_COMPLETION_ACTIONS:
            if low_density_sidechain_completion_allowed(row, action):
                return _decision(
                    "low_density_sidechain_completion_allowed",
                    "allow_low_confidence_sidechain_completion",
                    "low_confidence_sidechain_completion",
                    "short/stable low-density Stage3 sidechain completion may improve completeness and geometry without claiming map-resolved sidechain density",
                    row,
                    allowed=True,
                    low_confidence=True,
                )
            return _decision(
                "low_density_sidechain_completion_blocked",
                "route_stage4_trim_polyala_or_keep_uncertain",
                "low_density_sidechain_management",
                "low-confidence sidechain completion requires short/stable backbone and sequence or locally compatible reference context",
                row,
                allowed=False,
                stage4=True,
            )
        if action in SIDECHAIN_DETAIL_ACTIONS:
            return _decision(
                "low_density_sidechain_blocked",
                "route_stage4_trim_polyala_or_keep_uncertain",
                "low_density_sidechain_management",
                "sidechain detail repair is not admissible without local density support",
                row,
                allowed=False,
                stage4=True,
            )
        if action in REFERENCE_GUIDED_ACTIONS:
            if low_density_reference_guided_allowed(row, action):
                return _decision(
                    "low_density_reference_guided_allowed",
                    "allow_low_confidence_reference_guided_repair",
                    "low_confidence_reference_guided",
                    "short/modelable low-density region with local reference-anchor compatibility",
                    row,
                    allowed=True,
                    low_confidence=True,
                )
            if ref_conflict and not ref_ok:
                return _decision(
                    "reference_guided_blocked_map_first_reroute",
                    "block_reference_guided_action_reroute_map_first",
                    "reference_guided_blocked_map_first",
                    "reference is not locally compatible with the map; block only this reference-guided action and reroute region to map-first repairability checks",
                    row,
                    allowed=False,
                    stage4=False,
                )
            return _decision(
                "low_density_reference_guided_blocked",
                "route_stage4_or_manual_review",
                "data_limited",
                "reference-guided repair requires short/modelable anchors and local reference-map compatibility",
                row,
                allowed=False,
                stage4=True,
            )
        if action in BACKBONE_ONLY_LOW_DENSITY_ACTIONS:
            if low_density_backbone_only_allowed(row, action):
                return _decision(
                    "low_density_backbone_only_allowed",
                    "allow_low_confidence_backbone_only_repair",
                    "low_confidence_backbone_only",
                    "short/modelable low-density region may accept backbone/connectivity improvement if map does not worsen",
                    row,
                    allowed=True,
                    low_confidence=True,
                )
            return _decision(
                "low_density_backbone_only_blocked",
                "route_stage4_or_manual_review",
                "data_limited",
                "low-density backbone repair requires a short/modelable anchored region",
                row,
                allowed=False,
                stage4=True,
            )
        return _decision(
            "low_density_unmatched_action_blocked",
            "route_stage4_no_forced_repair",
            "data_limited",
            "action is not in the low-density admissible action set",
            row,
            allowed=False,
            stage4=True,
        )

    if action in SIDECHAIN_DETAIL_ACTIONS:
        return _decision(
            "map_support_unknown_sidechain_blocked",
            "manual_review_or_rescore_before_sidechain_repair",
            "unknown",
            "sidechain detail repair needs explicit local density support",
            row,
            allowed=False,
        )

    if short_region and modelable:
        return _decision(
            "map_support_unknown_modelable_probe_allowed",
            "allow_audited_low_confidence_probe",
            "unknown_but_modelable",
            "map support is partial/unknown, but short/modelable backbone action may be used as an audited probe",
            row,
            allowed=True,
            low_confidence=True,
        )

    return _decision(
        "map_support_unknown_blocked",
        "rescore_or_manual_review_before_forced_repair",
        "unknown",
        "map/half-map support is incomplete and region is not clearly short/modelable",
        row,
        allowed=False,
    )


def classify_pre_action_qc_gate_dict(row: Mapping[str, object], action_name: str = "") -> dict[str, str]:
    return {key: str(value) for key, value in asdict(classify_pre_action_qc_gate(row, action_name)).items()}

