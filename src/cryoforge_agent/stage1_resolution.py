from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Mapping

from .qc_gate import _clean


MAP_SUPPORTED_POSITIVE = {"map_supported_positive"}
LOW_CONFIDENCE_POSITIVE = {
    "low_density_reference_guided_positive",
    "low_density_backbone_only_positive",
}
PARTIAL_OR_CAUTION_POSITIVE = {
    "connectivity_or_candidate_improved_but_map_limited",
}
MANUAL_REVIEW_LABELS = {
    "manual_review_map_supported_conflict",
    "manual_review_data_limited_conflict",
    "low_density_reference_guided_manual_review",
    "low_density_backbone_only_manual_review",
    "unknown_action_or_label_requires_audit",
}
DATA_LIMITED_LABELS = {
    "data_limited_not_actionable",
    "attempted_on_data_limited_region",
    "low_density_sidechain_not_actionable_trim_or_polyala",
}
REFERENCE_GUIDED_BLOCK_LABELS = {
    "reference_guided_blocked_map_first_reroute",
    "reference_unusable_or_map_conflict_non_actionable",
}
BACKEND_NOT_READY_LABELS = {
    "backend_or_action_not_ready",
    "low_density_reference_guided_candidate_not_executed",
    "low_density_backbone_only_candidate_not_executed",
}
REGRESSION_LABELS = {
    "true_action_regression_on_map_supported_region",
    "low_density_reference_guided_regression",
    "low_density_backbone_only_regression",
}
NEUTRAL_LABELS = {
    "neutral_map_supported_no_clear_change",
    "low_density_reference_guided_neutral",
    "low_density_backbone_only_neutral",
}

POSITIVE_STATUSES = {
    "STAGE1_RESOLVED_READY_FOR_STAGE2",
    "STAGE1_LOW_CONFIDENCE_RESOLVED_READY_FOR_STAGE2",
    "STAGE1_PARTIAL_RESOLVED_MASK_REMAINDER",
    "STAGE1_IMPROVED_BUT_NOT_READY",
}
READY_STATUSES = {
    "STAGE1_RESOLVED_READY_FOR_STAGE2",
    "STAGE1_LOW_CONFIDENCE_RESOLVED_READY_FOR_STAGE2",
}


@dataclass(frozen=True)
class Stage1ResolutionDecision:
    stage1_resolution_status: str
    stage1_resolution_decision: str
    stage1_resolution_reason: str
    stage1_ready_for_stage2_flag: str
    stage1_positive_signal_flag: str
    stage1_mask_unresolved_region_flag: str
    stage1_resolution_confidence: str


def _truthy(value: object) -> bool:
    return _clean(value).lower() in {"1", "true", "yes", "y"}


def _is_partial_outcome(row: Mapping[str, object]) -> bool:
    outcome = _clean(row.get("deployable_outcome", "")) or _clean(row.get("oracle_outcome", ""))
    return outcome == "partial_improved"


def classify_stage1_resolution(row: Mapping[str, object]) -> Stage1ResolutionDecision:
    """Convert QC-Gate labels into Stage1 progression decisions.

    The classifier deliberately keeps `improved` separate from `resolved`.
    A row can carry a positive Stage1 signal without being ready for Stage2/3
    if map support is weak, the signal is partial, or manual review is needed.
    """

    label = _clean(row.get("qc_gate_label", ""))
    deployable = _clean(row.get("deployable_outcome", ""))
    training = _clean(row.get("qc_gate_training_label", "")) or _clean(row.get("training_label", ""))
    user_class = _clean(row.get("user_visible_qc_class", ""))

    if label in MAP_SUPPORTED_POSITIVE:
        if _is_partial_outcome(row):
            return Stage1ResolutionDecision(
                "STAGE1_PARTIAL_RESOLVED_MASK_REMAINDER",
                "partial_accept_mask_remainder",
                "map-supported Stage1 action improved only part of the region; keep improved edit, mask unresolved residue span",
                "0",
                "1",
                "1",
                "high",
            )
        return Stage1ResolutionDecision(
            "STAGE1_RESOLVED_READY_FOR_STAGE2",
            "accept_and_release_to_stage2",
            "map-supported Stage1 defect resolved without QC-Gate regression",
            "1",
            "1",
            "0",
            "high",
        )

    if label in LOW_CONFIDENCE_POSITIVE:
        if _is_partial_outcome(row):
            return Stage1ResolutionDecision(
                "STAGE1_PARTIAL_RESOLVED_MASK_REMAINDER",
                "partial_accept_low_confidence_mask_remainder",
                "low-density/modelable Stage1 region improved partially; preserve edit but keep unresolved mask",
                "0",
                "1",
                "1",
                "low",
            )
        return Stage1ResolutionDecision(
            "STAGE1_LOW_CONFIDENCE_RESOLVED_READY_FOR_STAGE2",
            "accept_low_confidence_and_release_to_stage2_with_caution",
            "short/modelable low-density Stage1 defect improved and map did not worsen; release with low-confidence flag",
            "1",
            "1",
            "0",
            "low",
        )

    if label in PARTIAL_OR_CAUTION_POSITIVE:
        return Stage1ResolutionDecision(
            "STAGE1_IMPROVED_BUT_NOT_READY",
            "keep_improvement_but_do_not_release",
            "connectivity/candidate improved but local map support is limited; do not let Stage2/3 assume the blocker is resolved",
            "0",
            "1",
            "1",
            "low",
        )

    if label in DATA_LIMITED_LABELS:
        return Stage1ResolutionDecision(
            "STAGE1_DATA_LIMITED_DO_NOT_FORCE",
            "route_stage4_keep_uncertain_trim_or_review",
            "local map/half-map evidence is insufficient or the attempted repair belongs in uncertainty management",
            "0",
            "0",
            "1",
            "low",
        )

    if label in REFERENCE_GUIDED_BLOCK_LABELS:
        return Stage1ResolutionDecision(
            "STAGE1_REFERENCE_GUIDED_BLOCKED_MAP_FIRST_REROUTE",
            "block_reference_guided_action_reroute_map_first",
            "reference is missing, unusable, or locally conflicts with map; block reference-guided action only and reroute to map-first repairability checks",
            "0",
            "0",
            "1",
            "unknown",
        )

    if label in BACKEND_NOT_READY_LABELS or training == "exclude_backend_or_action_not_ready":
        return Stage1ResolutionDecision(
            "STAGE1_BACKEND_NOT_READY",
            "exclude_from_effectiveness_and_fix_backend",
            "region appears potentially repairable, but the selected backend/candidate did not produce evaluable coordinates",
            "0",
            "0",
            "0",
            "unknown",
        )

    if label in REGRESSION_LABELS or training in {"negative_hard_safety_fail", "negative_low_confidence_backbone_only", "negative_low_confidence_reference_guided"}:
        return Stage1ResolutionDecision(
            "STAGE1_UNRESOLVED_KEEP_OR_REVIEW",
            "rollback_and_keep_stage1_mask",
            "executed Stage1 repair regressed under QC-Gate; rollback and keep region unresolved",
            "0",
            "0",
            "1",
            "high" if label == "true_action_regression_on_map_supported_region" else "low",
        )

    if label in MANUAL_REVIEW_LABELS or "manual" in training:
        return Stage1ResolutionDecision(
            "STAGE1_REVIEW_REQUIRED",
            "manual_review_before_release",
            "QC-Gate returned conflicting or incomplete evidence; do not release to Stage2/3 automatically",
            "0",
            "0",
            "1",
            "unknown",
        )

    if label in NEUTRAL_LABELS or deployable in {"unchanged", "inconclusive"} or user_class == "no_clear_improvement":
        return Stage1ResolutionDecision(
            "STAGE1_NO_CLEAR_CHANGE_RETRY_OR_REVIEW",
            "hold_or_retry_with_adjusted_parameters",
            "action produced no clear Stage1 resolution signal",
            "0",
            "0",
            "1",
            "unknown",
        )

    if _truthy(row.get("qc_gate_positive_signal_flag", "")):
        return Stage1ResolutionDecision(
            "STAGE1_IMPROVED_BUT_NOT_READY",
            "keep_improvement_but_require_review",
            "positive signal exists, but QC-Gate label is not a release condition",
            "0",
            "1",
            "1",
            "unknown",
        )

    return Stage1ResolutionDecision(
        "STAGE1_STATUS_UNKNOWN_AUDIT",
        "audit_before_use",
        f"unrecognized QC-Gate label `{label or 'blank'}`",
        "0",
        "0",
        "1",
        "unknown",
    )


def classify_stage1_resolution_dict(row: Mapping[str, object]) -> dict[str, str]:
    return {key: str(value) for key, value in asdict(classify_stage1_resolution(row)).items()}

