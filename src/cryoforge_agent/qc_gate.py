from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
import json
from typing import Mapping, Sequence

from .stage_policy import action_kind


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]


def _config_dir() -> Path:
    candidates = [
        REPO_ROOT / "configs",
        PACKAGE_ROOT / "configs",
    ]
    for candidate in candidates:
        if (candidate / "qc_gate_policy.json").exists():
            return candidate
    return candidates[0]


CONFIG_DIR = _config_dir()
QC_GATE_POLICY = json.loads((CONFIG_DIR / "qc_gate_policy.json").read_text(encoding="utf-8"))

POLICY_VERSION = str(QC_GATE_POLICY["qc_gate_policy_version"])
POSITIVE_OUTCOMES = set(QC_GATE_POLICY["positive_outcomes"])
MIXED_OUTCOMES = set(QC_GATE_POLICY["mixed_outcomes"])
NEUTRAL_OUTCOMES = set(QC_GATE_POLICY["neutral_outcomes"])
NON_EVALUABLE_OUTCOMES = set(QC_GATE_POLICY["non_evaluable_outcomes"])
MAP_SUPPORTED_CLASSES = set(QC_GATE_POLICY["map_supported_classes"])
MAP_UNSUPPORTED_CLASSES = set(QC_GATE_POLICY["map_unsupported_classes"])
TRUE_REGRESSION_WORSE_SUBCLASSES = set(QC_GATE_POLICY["true_regression_worse_subclasses"])
DENSITY_LIMITED_WORSE_SUBCLASSES = set(QC_GATE_POLICY["density_limited_worse_subclasses"])
AF_HIGH_CONFIDENCE_CLASSES = set(QC_GATE_POLICY["af_high_confidence_classes"])
AF_CONTEXT_ONLY_CLASSES = set(QC_GATE_POLICY["af_context_only_classes"])
AF_DO_NOT_WEIGHT_CLASSES = set(QC_GATE_POLICY["af_do_not_weight_classes"])
FORMAL_EFFECTIVENESS_LABELS = set(QC_GATE_POLICY["formal_effectiveness_labels"])
LOW_CONFIDENCE_EFFECTIVENESS_LABELS = set(QC_GATE_POLICY["low_confidence_effectiveness_labels"])
POSITIVE_SIGNAL_LABELS = set(QC_GATE_POLICY["positive_signal_labels"])
LOW_DENSITY_POLICY = dict(QC_GATE_POLICY["low_density_repairability"])
REFERENCE_GUIDED_ACTIONS = set(QC_GATE_POLICY["reference_guided_actions"])
LOW_CONFIDENCE_REFERENCE_GUIDED_ACTIONS = set(QC_GATE_POLICY.get("low_confidence_reference_guided_actions", []))
BACKBONE_ONLY_LOW_DENSITY_ACTIONS = set(QC_GATE_POLICY["backbone_only_low_density_actions"])
SIDECHAIN_DETAIL_ACTIONS = set(QC_GATE_POLICY["sidechain_detail_actions"])
LOW_CONFIDENCE_SIDECHAIN_COMPLETION_ACTIONS = set(QC_GATE_POLICY.get("low_confidence_sidechain_completion_actions", []))


@dataclass(frozen=True)
class QCGateDecision:
    qc_gate_label: str
    qc_gate_decision: str
    qc_gate_training_label: str
    qc_gate_repairability_status: str
    qc_gate_reason: str
    qc_gate_map_support_class: str
    qc_gate_af_use_policy: str
    qc_gate_effectiveness_denominator_flag: str
    qc_gate_low_confidence_effectiveness_flag: str
    qc_gate_formal_positive_flag: str
    qc_gate_positive_signal_flag: str
    qc_gate_true_regression_flag: str
    qc_gate_actionability_class: str
    qc_gate_policy_version: str = POLICY_VERSION


def _clean(value: object) -> str:
    return str(value or "").strip()


def _truthy(value: object) -> bool:
    return _clean(value).lower() in {"1", "true", "yes", "y"}


def _float(value: object, default: float = 0.0) -> float:
    try:
        return float(_clean(value))
    except Exception:
        return default


def _int(value: object, default: int = 0) -> int:
    try:
        return int(float(_clean(value)))
    except Exception:
        return default


def _first(row: Mapping[str, object], keys: Sequence[str]) -> str:
    for key in keys:
        value = _clean(row.get(key, ""))
        if value:
            return value
    return ""


def source_outcome(row: Mapping[str, object], outcome_column: str = "") -> tuple[str, str]:
    if outcome_column:
        return _clean(row.get(outcome_column, "")), outcome_column
    for key in QC_GATE_POLICY["source_outcome_columns"]:
        value = _clean(row.get(str(key), ""))
        if value:
            return value, str(key)
    return "", ""


def combined_map_support_class(row: Mapping[str, object]) -> str:
    return _first(
        row,
        [
            "pre_action_combined_map_support_class",
            "combined_map_support_class",
            "map_support_class",
            "pre_action_map_support_class",
        ],
    )


def map_support_state(row: Mapping[str, object]) -> str:
    klass = combined_map_support_class(row)
    if klass in MAP_SUPPORTED_CLASSES:
        return "map_supported"
    if klass in MAP_UNSUPPORTED_CLASSES:
        return "map_unsupported"
    return "map_support_unknown_or_partial"


def af_use_policy(row: Mapping[str, object]) -> str:
    klass = _first(row, ["af_map_compatibility_class", "reference_map_compatibility_class", "af_reference_map_compatibility_class"])
    weighted = _clean(row.get("af_weight_applied_flag", "")).lower() in {"1", "true", "yes"}
    if klass in AF_HIGH_CONFIDENCE_CLASSES or weighted:
        return "af_reference_allowed_as_weighted_auxiliary"
    if klass in AF_CONTEXT_ONLY_CLASSES:
        return "af_reference_context_only_map_first"
    if klass in AF_DO_NOT_WEIGHT_CLASSES:
        return "af_reference_not_weighted_map_first"
    return "af_reference_unknown_map_first"


def is_short_region(row: Mapping[str, object]) -> bool:
    return _int(row.get("region_length", 0)) <= int(LOW_DENSITY_POLICY["short_region_max_length"])


def has_modelable_low_density_signal(row: Mapping[str, object]) -> bool:
    modelable_status = set(LOW_DENSITY_POLICY["modelable_map_signal_status"])
    return _truthy(row.get("coordinate_repair_modelable_flag", "")) or _clean(row.get("pre_action_map_signal_status", "")) in modelable_status


def reference_adaptation_ok(row: Mapping[str, object]) -> bool:
    ok_status = set(LOW_DENSITY_POLICY["reference_adaptation_ok_status"])
    return _clean(row.get("reference_adaptation_status", "")) in ok_status


def reference_anchor_like_support(row: Mapping[str, object]) -> bool:
    pairs = _float(row.get("reference_target_ca_pairs", 0))
    coverage = _float(row.get("reference_target_coverage", 0))
    return (
        pairs >= float(LOW_DENSITY_POLICY["min_reference_target_ca_pairs"])
        or coverage >= float(LOW_DENSITY_POLICY["min_reference_target_coverage"])
    )


def reference_anchor_strict_support(row: Mapping[str, object]) -> bool:
    pairs = _float(row.get("reference_target_ca_pairs", 0))
    coverage = _float(row.get("reference_target_coverage", 0))
    return (
        pairs >= float(LOW_DENSITY_POLICY["min_reference_target_ca_pairs"])
        and coverage >= float(LOW_DENSITY_POLICY["min_reference_target_coverage"])
    )


def reference_locally_compatible(row: Mapping[str, object]) -> bool:
    klass = _first(row, ["af_map_compatibility_class", "reference_map_compatibility_class", "af_reference_map_compatibility_class"])
    return (klass in AF_HIGH_CONFIDENCE_CLASSES or _truthy(row.get("af_weight_applied_flag", ""))) and reference_adaptation_ok(row) and reference_anchor_like_support(row)


def reference_conflicts_with_map(row: Mapping[str, object]) -> bool:
    klass = _first(row, ["af_map_compatibility_class", "reference_map_compatibility_class", "af_reference_map_compatibility_class"])
    if klass in AF_DO_NOT_WEIGHT_CLASSES:
        return True
    return False


def low_density_reference_guided_allowed(row: Mapping[str, object], action: str) -> bool:
    if map_support_state(row) != "map_unsupported" or action not in REFERENCE_GUIDED_ACTIONS:
        return False
    if not (is_short_region(row) and has_modelable_low_density_signal(row)):
        return False
    if action in LOW_CONFIDENCE_REFERENCE_GUIDED_ACTIONS:
        return reference_adaptation_ok(row) and reference_anchor_strict_support(row)
    return reference_locally_compatible(row)


def low_density_backbone_only_allowed(row: Mapping[str, object], action: str) -> bool:
    return (
        map_support_state(row) == "map_unsupported"
        and action in BACKBONE_ONLY_LOW_DENSITY_ACTIONS
        and is_short_region(row)
        and has_modelable_low_density_signal(row)
    )


def sequence_context_available(row: Mapping[str, object]) -> bool:
    return (
        _clean(row.get("init_mode", "")) == "with_sequence"
        or _truthy(row.get("sequence_available_flag", ""))
        or bool(_clean(row.get("fasta_path", "")))
        or bool(_clean(row.get("inserted_residue_sequence", "")))
    )


def backbone_stable_for_stage3(row: Mapping[str, object]) -> bool:
    confidence = _first(
        row,
        [
            "release_confidence",
            "stage2_acceptance_label",
            "stage2_region_status",
            "best_combo_status",
            "confidence_label",
        ],
    )
    stable_labels = {
        "high_confidence_map_supported",
        "low_confidence_geometry_only",
        "partial_stage1_connectivity_improve",
        "stage1_gap_inserted",
        "stable_acceptable",
        "improved_accept",
        "stage2_stable_acceptable",
        "stage2_improved_accept",
    }
    return (
        confidence in stable_labels
        or _truthy(row.get("backbone_stable_flag", ""))
        or _truthy(row.get("stage1_gap_resolved_flag", ""))
        or _truthy(row.get("stage2_ready_with_mask_flag", ""))
    )


def low_density_sidechain_completion_allowed(row: Mapping[str, object], action: str) -> bool:
    if map_support_state(row) != "map_unsupported" or action not in LOW_CONFIDENCE_SIDECHAIN_COMPLETION_ACTIONS:
        return False
    if action in LOW_CONFIDENCE_REFERENCE_GUIDED_ACTIONS:
        return low_density_reference_guided_allowed(row, action)
    if not is_short_region(row):
        return False
    if not (has_modelable_low_density_signal(row) or sequence_context_available(row)):
        return False
    return backbone_stable_for_stage3(row)


def low_density_sidechain_not_actionable(action: str, row: Mapping[str, object]) -> bool:
    return (
        map_support_state(row) == "map_unsupported"
        and action in SIDECHAIN_DETAIL_ACTIONS
        and not low_density_sidechain_completion_allowed(row, action)
    )


def _decision(
    label: str,
    decision: str,
    training_label: str,
    repairability_status: str,
    reason: str,
    row: Mapping[str, object],
    actionability_class: str,
) -> QCGateDecision:
    label_effective = label in FORMAL_EFFECTIVENESS_LABELS
    low_confidence_effective = label in LOW_CONFIDENCE_EFFECTIVENESS_LABELS
    return QCGateDecision(
        qc_gate_label=label,
        qc_gate_decision=decision,
        qc_gate_training_label=training_label,
        qc_gate_repairability_status=repairability_status,
        qc_gate_reason=reason,
        qc_gate_map_support_class=combined_map_support_class(row),
        qc_gate_af_use_policy=af_use_policy(row),
        qc_gate_effectiveness_denominator_flag="1" if label_effective else "0",
        qc_gate_low_confidence_effectiveness_flag="1" if low_confidence_effective else "0",
        qc_gate_formal_positive_flag="1" if label == "map_supported_positive" else "0",
        qc_gate_positive_signal_flag="1" if label in POSITIVE_SIGNAL_LABELS else "0",
        qc_gate_true_regression_flag="1" if label == "true_action_regression_on_map_supported_region" else "0",
        qc_gate_actionability_class=actionability_class,
    )


def classify_qc_gate(row: Mapping[str, object], outcome_column: str = "") -> QCGateDecision:
    """Classify one action-QC row under the independent QC-Gate policy.

    This classifier intentionally separates action execution status from
    biological repair quality. It does not treat `not_executed` or a
    data-limited region as a scientific negative.
    """

    action = _clean(row.get("action_name", ""))
    kind = action_kind(action)
    outcome, source_column = source_outcome(row, outcome_column=outcome_column)
    support_state = map_support_state(row)
    worse_density = _clean(row.get("worse_density_support_class", ""))
    source_note = f"source_outcome={source_column or 'none'}:{outcome or 'blank'}"

    if kind == "route_preflight":
        return _decision(
            "route_preflight_not_structural_qc",
            "record_route_preflight_only",
            "route_preflight_not_structural_label",
            "route_preflight_not_coordinate_repair",
            f"{source_note}; action_kind=route_preflight",
            row,
            "route_preflight",
        )

    if kind != "repair":
        return _decision(
            "unknown_action_or_label_requires_audit",
            "manual_audit_required",
            "unknown_label_requires_audit",
            "unknown_action_kind",
            f"{source_note}; action={action or 'blank'}",
            row,
            "unknown",
        )

    if outcome in NON_EVALUABLE_OUTCOMES or outcome == "not_executed":
        if support_state == "map_unsupported":
            if low_density_sidechain_completion_allowed(row, action):
                return _decision(
                    "low_density_sidechain_completion_candidate_not_executed",
                    "exclude_backend_or_action_not_ready_low_confidence_candidate",
                    "exclude_backend_or_action_not_ready",
                    "repairable_low_confidence_sidechain_completion_but_not_executed",
                    f"{source_note}; short_stage3_sidechain_completion_candidate",
                    row,
                    "low_confidence_sidechain_completion",
                )
            if low_density_sidechain_not_actionable(action, row):
                return _decision(
                    "low_density_sidechain_not_actionable_trim_or_polyala",
                    "route_stage4_trim_polyala_or_keep_uncertain",
                    "exclude_low_density_sidechain_not_actionable",
                    "not_repairable_sidechain_density_weak",
                    f"{source_note}; sidechain_detail_not_allowed_without_density_support",
                    row,
                    "low_density_sidechain_management",
                )
            if low_density_reference_guided_allowed(row, action):
                return _decision(
                    "low_density_reference_guided_candidate_not_executed",
                    "exclude_backend_or_action_not_ready_low_confidence_candidate",
                    "exclude_backend_or_action_not_ready",
                    "repairable_low_confidence_reference_guided_but_not_executed",
                    f"{source_note}; short_modelable_reference_compatible_low_density_candidate",
                    row,
                    "low_confidence_reference_guided",
                )
            if action in REFERENCE_GUIDED_ACTIONS and reference_conflicts_with_map(row) and not reference_locally_compatible(row):
                return _decision(
                    "reference_guided_blocked_map_first_reroute",
                    "block_reference_guided_action_reroute_map_first",
                    "exclude_reference_guided_action_blocked_map_first",
                    "reference_unusable_for_guidance_region_may_be_map_first_repairable",
                    f"{source_note}; reference_not_locally_map_compatible_or_unavailable; reroute_region_to_map_first_repairability_check",
                    row,
                    "reference_guided_blocked_map_first",
                )
            if low_density_backbone_only_allowed(row, action):
                return _decision(
                    "low_density_backbone_only_candidate_not_executed",
                    "exclude_backend_or_action_not_ready_low_confidence_candidate",
                    "exclude_backend_or_action_not_ready",
                    "repairable_low_confidence_backbone_only_but_not_executed",
                    f"{source_note}; short_modelable_low_density_backbone_candidate",
                    row,
                    "low_confidence_backbone_only",
                )
            return _decision(
                "data_limited_not_actionable",
                "stage4_no_forced_repair",
                "exclude_data_limited_not_actionable",
                "not_repairable_data_limited",
                f"{source_note}; not_executed_or_masked_on_map_unsupported_region",
                row,
                "data_limited",
            )
        if support_state == "map_supported":
            return _decision(
                "backend_or_action_not_ready",
                "exclude_backend_or_action_not_ready",
                "exclude_backend_or_action_not_ready",
                "repairable_but_backend_not_ready",
                f"{source_note}; map_supported_target_but_candidate_or_execution_missing",
                row,
                "map_supported",
            )
        return _decision(
            "backend_or_action_not_ready",
            "exclude_backend_or_action_not_ready",
            "exclude_backend_or_action_not_ready",
            "repairability_unknown_backend_not_ready",
            f"{source_note}; map_support_unknown_or_partial",
            row,
            "unknown",
        )

    if outcome == "worse":
        if worse_density in TRUE_REGRESSION_WORSE_SUBCLASSES or support_state == "map_supported":
            return _decision(
                "true_action_regression_on_map_supported_region",
                "rollback_true_regression",
                "negative_hard_safety_fail",
                "repairable_map_supported_but_action_regressed",
                f"{source_note}; map_supported_candidate_worse",
                row,
                "map_supported",
            )
        if support_state == "map_unsupported":
            if low_density_sidechain_completion_allowed(row, action):
                return _decision(
                    "low_density_sidechain_completion_regression",
                    "rollback_low_confidence_sidechain_completion_regression",
                    "negative_low_confidence_sidechain_completion",
                    "repairable_low_confidence_sidechain_completion_but_regressed",
                    f"{source_note}; low_density_sidechain_completion_attempt_worse",
                    row,
                    "low_confidence_sidechain_completion",
                )
            if low_density_sidechain_not_actionable(action, row):
                return _decision(
                    "low_density_sidechain_not_actionable_trim_or_polyala",
                    "rollback_and_route_stage4_trim_polyala",
                    "exclude_low_density_sidechain_not_actionable",
                    "not_repairable_sidechain_density_weak",
                    f"{source_note}; sidechain_detail_worse_without_density_support",
                    row,
                    "low_density_sidechain_management",
                )
            if low_density_reference_guided_allowed(row, action):
                return _decision(
                    "low_density_reference_guided_regression",
                    "rollback_low_confidence_reference_guided_regression",
                    "negative_low_confidence_reference_guided",
                    "repairable_low_confidence_reference_guided_but_regressed",
                    f"{source_note}; low_density_reference_guided_attempt_worse",
                    row,
                    "low_confidence_reference_guided",
                )
            if action in REFERENCE_GUIDED_ACTIONS and reference_conflicts_with_map(row) and not reference_locally_compatible(row):
                return _decision(
                    "reference_guided_blocked_map_first_reroute",
                    "rollback_reference_guided_attempt_reroute_map_first",
                    "exclude_reference_guided_action_blocked_map_first",
                    "reference_unusable_for_guidance_region_may_be_map_first_repairable",
                    f"{source_note}; reference_guided_attempt_without local low-confidence or high-confidence compatibility; reroute_region_to_map_first_repairability_check",
                    row,
                    "reference_guided_blocked_map_first",
                )
            if low_density_backbone_only_allowed(row, action):
                return _decision(
                    "low_density_backbone_only_regression",
                    "rollback_low_confidence_backbone_only_regression",
                    "negative_low_confidence_backbone_only",
                    "repairable_low_confidence_backbone_only_but_regressed",
                    f"{source_note}; low_density_backbone_only_attempt_worse",
                    row,
                    "low_confidence_backbone_only",
                )
        if worse_density in DENSITY_LIMITED_WORSE_SUBCLASSES or support_state == "map_unsupported":
            return _decision(
                "attempted_on_data_limited_region",
                "rollback_and_stage4_data_limited",
                "exclude_data_limited_attempt",
                "not_repairable_data_limited",
                f"{source_note}; worse_reclassified_as_attempted_on_data_limited_region",
                row,
                "data_limited",
            )
        return _decision(
            "unknown_action_or_label_requires_audit",
            "manual_audit_required",
            "unknown_label_requires_audit",
            "repairability_unknown_worse_support_missing",
            f"{source_note}; worse_density_support={worse_density or 'blank'}",
            row,
            "unknown",
        )

    if outcome in POSITIVE_OUTCOMES:
        if support_state == "map_unsupported":
            if low_density_sidechain_completion_allowed(row, action):
                return _decision(
                    "low_density_sidechain_completion_positive",
                    "partial_accept_low_confidence_sidechain_completion",
                    "positive_low_confidence_sidechain_completion",
                    "repairable_low_confidence_sidechain_completion",
                    f"{source_note}; sidechain completeness/geometry improved without map/FSC-Q regression",
                    row,
                    "low_confidence_sidechain_completion",
                )
            if low_density_sidechain_not_actionable(action, row):
                return _decision(
                    "low_density_sidechain_not_actionable_trim_or_polyala",
                    "route_stage4_trim_polyala_or_keep_uncertain",
                    "exclude_low_density_sidechain_not_actionable",
                    "not_repairable_sidechain_density_weak",
                    f"{source_note}; do_not_force_rotamer_without_density_support",
                    row,
                    "low_density_sidechain_management",
                )
            if low_density_reference_guided_allowed(row, action):
                return _decision(
                    "low_density_reference_guided_positive",
                    "partial_accept_low_confidence_reference_guided",
                    "positive_low_confidence_reference_guided",
                    "repairable_low_confidence_reference_guided",
                    f"{source_note}; short_modelable_reference_compatible_low_density_improvement",
                    row,
                    "low_confidence_reference_guided",
                )
            if action in REFERENCE_GUIDED_ACTIONS and reference_conflicts_with_map(row) and not reference_locally_compatible(row):
                return _decision(
                    "reference_guided_blocked_map_first_reroute",
                    "block_reference_guided_positive_reroute_map_first",
                    "exclude_reference_guided_action_blocked_map_first",
                    "reference_unusable_for_guidance_region_may_be_map_first_repairable",
                    f"{source_note}; apparent_positive_not_accepted_as_reference_guided_because_reference_unusable_or_conflicts_with_map; reroute_region_to_map_first_repairability_check",
                    row,
                    "reference_guided_blocked_map_first",
                )
            if low_density_backbone_only_allowed(row, action):
                return _decision(
                    "low_density_backbone_only_positive",
                    "partial_accept_low_confidence_backbone_only",
                    "positive_low_confidence_backbone_only",
                    "repairable_low_confidence_backbone_only",
                    f"{source_note}; low_density_backbone_or_connectivity_improved_without_map_worsening",
                    row,
                    "low_confidence_backbone_only",
                )
            return _decision(
                "connectivity_or_candidate_improved_but_map_limited",
                "partial_accept_with_data_limited_caution",
                "positive_stage_signal_with_data_limited_caution",
                "technical_improvement_but_data_limited",
                f"{source_note}; improvement_signal_but_full_or_half_map_support_limited",
                row,
                "data_limited_positive_signal",
            )
        if support_state == "map_supported":
            return _decision(
                "map_supported_positive",
                "accept_or_continue",
                "positive_for_training",
                "repairable_map_supported",
                f"{source_note}; improvement_on_map_supported_region",
                row,
                "map_supported",
            )
        return _decision(
            "manual_review_map_supported_conflict",
            "manual_review_before_accept",
            "conflict_manual_review",
            "repairability_unknown_positive_support_missing",
            f"{source_note}; positive_signal_but_map_support_unknown_or_partial",
            row,
            "unknown",
        )

    if outcome in MIXED_OUTCOMES:
        if support_state == "map_unsupported":
            if low_density_sidechain_completion_allowed(row, action):
                return _decision(
                    "low_density_sidechain_completion_manual_review",
                    "manual_review_low_confidence_sidechain_completion",
                    "conflict_manual_review",
                    "repairable_low_confidence_sidechain_completion_conflicting_signal",
                    f"{source_note}; mixed_signal_low_density_sidechain_completion",
                    row,
                    "low_confidence_sidechain_completion",
                )
            if low_density_reference_guided_allowed(row, action):
                return _decision(
                    "low_density_reference_guided_manual_review",
                    "manual_review_low_confidence_reference_guided",
                    "conflict_manual_review",
                    "repairable_low_confidence_reference_guided_conflicting_signal",
                    f"{source_note}; mixed_signal_low_density_reference_guided",
                    row,
                    "low_confidence_reference_guided",
                )
            if low_density_backbone_only_allowed(row, action):
                return _decision(
                    "low_density_backbone_only_manual_review",
                    "manual_review_low_confidence_backbone_only",
                    "conflict_manual_review",
                    "repairable_low_confidence_backbone_only_conflicting_signal",
                    f"{source_note}; mixed_signal_low_density_backbone_only",
                    row,
                    "low_confidence_backbone_only",
                )
            return _decision(
                "manual_review_data_limited_conflict",
                "manual_review_or_stage4",
                "conflict_manual_review",
                "data_limited_conflicting_signal",
                f"{source_note}; mixed_signal_with_data_limited_context",
                row,
                "data_limited",
            )
        return _decision(
            "manual_review_map_supported_conflict",
            "manual_review_before_accept",
            "conflict_manual_review",
            "repairable_but_conflicting_signal",
            f"{source_note}; mixed_signal_on_map_supported_or_unknown_region",
            row,
            "map_supported" if support_state == "map_supported" else "unknown",
        )

    if outcome in NEUTRAL_OUTCOMES:
        if support_state == "map_unsupported":
            if low_density_sidechain_completion_allowed(row, action):
                return _decision(
                    "low_density_sidechain_completion_neutral",
                    "hold_low_confidence_sidechain_completion_neutral",
                    "neutral_for_training",
                    "repairable_low_confidence_sidechain_completion_no_clear_change",
                    f"{source_note}; neutral_low_density_sidechain_completion",
                    row,
                    "low_confidence_sidechain_completion",
                )
            if low_density_reference_guided_allowed(row, action):
                return _decision(
                    "low_density_reference_guided_neutral",
                    "hold_low_confidence_reference_guided_neutral",
                    "neutral_for_training",
                    "repairable_low_confidence_reference_guided_no_clear_change",
                    f"{source_note}; neutral_low_density_reference_guided",
                    row,
                    "low_confidence_reference_guided",
                )
            if low_density_backbone_only_allowed(row, action):
                return _decision(
                    "low_density_backbone_only_neutral",
                    "hold_low_confidence_backbone_only_neutral",
                    "neutral_for_training",
                    "repairable_low_confidence_backbone_only_no_clear_change",
                    f"{source_note}; neutral_low_density_backbone_only",
                    row,
                    "low_confidence_backbone_only",
                )
            return _decision(
                "data_limited_not_actionable",
                "stage4_no_forced_repair",
                "exclude_data_limited_not_actionable",
                "not_repairable_data_limited",
                f"{source_note}; neutral_on_data_limited_region",
                row,
                "data_limited",
            )
        return _decision(
            "neutral_map_supported_no_clear_change",
            "hold_neutral_or_retry",
            "neutral_for_training",
            "repairable_but_no_clear_change",
            f"{source_note}; no_clear_change_on_map_supported_or_unknown_region",
            row,
            "map_supported" if support_state == "map_supported" else "unknown",
        )

    return _decision(
        "unknown_action_or_label_requires_audit",
        "manual_audit_required",
        "unknown_label_requires_audit",
        "unknown_outcome",
        source_note,
        row,
        "unknown",
    )


def classify_qc_gate_dict(row: Mapping[str, object], outcome_column: str = "") -> dict[str, str]:
    return {key: str(value) for key, value in asdict(classify_qc_gate(row, outcome_column=outcome_column)).items()}

