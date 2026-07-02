from __future__ import annotations

from pathlib import Path
import json
from typing import Mapping

from .stage_policy import action_kind


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]


def _config_dir() -> Path:
    candidates = [
        REPO_ROOT / "configs",
        PACKAGE_ROOT / "configs",
    ]
    for candidate in candidates:
        if (candidate / "reporting_policy.json").exists():
            return candidate
    return candidates[0]


CONFIG_DIR = _config_dir()
REPORTING_POLICY = json.loads((CONFIG_DIR / "reporting_policy.json").read_text(encoding="utf-8"))

STRICT_POSITIVE = set(REPORTING_POLICY["positive_outcomes_strict"])
REVIEW_POSITIVE = set(REPORTING_POLICY["positive_outcomes_with_review"])
NON_EVALUABLE = set(REPORTING_POLICY["non_evaluable_outcomes"])
WORSE_SUBCLASSES = set(REPORTING_POLICY["worse_subclasses"])


def outcome_label(row: Mapping[str, object]) -> str:
    for key in (
        "final_outcome_label",
        "benchmark_outcome",
        "benchmark_qc_outcome",
        "outcome",
        "deployable_outcome",
        "oracle_outcome",
        "legacy_outcome_label",
        "decision_label",
        "label",
    ):
        value = str(row.get(key, "") or "").strip()
        if value:
            return value
    return ""


def is_strict_positive(label: str) -> bool:
    return str(label or "").strip() in STRICT_POSITIVE


def is_review_positive(label: str) -> bool:
    return str(label or "").strip() in REVIEW_POSITIVE


def is_non_evaluable(label: str) -> bool:
    return str(label or "").strip() in NON_EVALUABLE


def training_label(row: Mapping[str, object]) -> str:
    label = outcome_label(row)
    action = str(row.get("action_name", "") or "")
    kind = action_kind(action)

    if kind == "route_preflight":
        return "route_preflight_not_structural_label"
    if label in STRICT_POSITIVE:
        return "positive_for_training"
    if label == "mixed":
        return "conflict_manual_review"
    if label in NON_EVALUABLE or label == "not_executed":
        return "exclude_not_executed"
    if label in WORSE_SUBCLASSES:
        if label == "worse_map_supported_true_regression":
            return "negative_hard_safety_fail"
        return "negative_or_exclude_by_density_support"
    if label == "worse":
        return "negative_requires_worse_subclass"
    if label in {"unchanged", "inconclusive"}:
        return "neutral_for_training"
    return "unknown_label_requires_audit"


def deployable_acceptance_summary(row: Mapping[str, object]) -> str:
    """Deployable acceptance never relies on benchmark gold."""

    label = outcome_label(row)
    if label in STRICT_POSITIVE:
        return "accept_or_continue_by_deployable_qc"
    if label == "mixed":
        return "manual_review_before_accept"
    if label == "worse_map_supported_true_regression":
        return "rollback_true_regression"
    if label in WORSE_SUBCLASSES:
        return "rollback_or_stage4_due_to_density_support"
    if label in NON_EVALUABLE or label == "not_executed":
        return "not_attempted_or_unavailable"
    return "hold_for_qc_audit"

