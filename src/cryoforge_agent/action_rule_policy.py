from __future__ import annotations

from typing import Dict, Iterable, List, Mapping, Sequence, Tuple

from .stage_policy import (
    ACTION_REGISTRY,
    CONFIG_DIR,
    action_kind,
    action_maturity,
    stage_for_region,
)
from .stage_policy import _load_json


ACTION_SELECTION_RULES = _load_json("action_selection_rules.json")


def _clean(value: object) -> str:
    return str(value or "").strip()


def _unique(items: Iterable[str]) -> List[str]:
    out: List[str] = []
    for item in items:
        text = _clean(item)
        if text and text not in out:
            out.append(text)
    return out


def _priority_list(row: Mapping[str, object]) -> List[str]:
    level2 = _clean(row.get("level2_error_subtype"))
    level1 = _clean(row.get("level1_error_type") or row.get("level1_expert_error_class") or row.get("dominant_error_type"))
    stage = str(stage_for_region(level1, level2))
    rules = ACTION_SELECTION_RULES
    level2_rules = rules.get("level2_action_priority", {})
    level1_rules = rules.get("level1_action_priority", {})
    stage_rules = rules.get("stage_default_action_priority", {})
    priority: List[str] = []
    if isinstance(level2_rules, Mapping):
        priority.extend(level2_rules.get(level2, []) or [])
    if isinstance(level1_rules, Mapping):
        priority.extend(level1_rules.get(level1, []) or [])
    if isinstance(stage_rules, Mapping):
        priority.extend(stage_rules.get(stage, []) or [])
    if _low_confidence_reference_gap_usable(row):
        priority = list(ACTION_SELECTION_RULES.get("low_confidence_reference_guided_actions", []) or []) + priority
    priority.extend(ACTION_REGISTRY.get("repair_actions", []) or [])
    return _unique(priority)


def _map_override_allowed(row: Mapping[str, object]) -> List[str]:
    support = _clean(
        row.get("map_support_class")
        or row.get("pre_action_combined_map_support_class")
        or row.get("pre_action_map_support_class")
    )
    overrides = ACTION_SELECTION_RULES.get("map_support_action_overrides", {})
    if isinstance(overrides, Mapping) and support in overrides:
        return _unique(overrides.get(support, []) or [])
    return []


def _reference_usable(row: Mapping[str, object]) -> bool:
    if not ACTION_SELECTION_RULES.get("reference_guided_requires_local_map_compatibility", True):
        return True
    ref_class = _clean(row.get("af_map_compatibility_class") or row.get("reference_map_compatibility_class"))
    usable = set(ACTION_SELECTION_RULES.get("usable_reference_classes", []) or [])
    return ref_class in usable


def _as_float(value: object) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


def _low_confidence_reference_gap_usable(row: Mapping[str, object]) -> bool:
    gate = ACTION_SELECTION_RULES.get("low_confidence_reference_guided_gate", {})
    if not isinstance(gate, Mapping):
        return False

    labels = {
        _clean(row.get("qc_gate_label")),
        _clean(row.get("region_repairability_label")),
        _clean(row.get("candidate_reason")),
    }
    if labels & set(gate.get("block_labels", []) or []):
        return False

    status = _clean(row.get("reference_adaptation_status") or row.get("local_reference_adaptation_status"))
    ok_statuses = set(gate.get("reference_adaptation_ok_statuses", []) or [])
    if status not in ok_statuses:
        return False

    coverage = _as_float(row.get("reference_target_coverage") or row.get("local_reference_target_coverage"))
    ca_pairs = _as_float(row.get("reference_target_ca_pairs") or row.get("local_reference_target_ca_pairs"))
    if coverage < float(gate.get("min_reference_target_coverage", 0.0)):
        return False
    if ca_pairs < float(gate.get("min_reference_target_ca_pairs", 0.0)):
        return False

    max_length = float(gate.get("max_region_length", 0.0) or 0.0)
    region_length = _as_float(row.get("region_length") or row.get("residue_count"))
    if max_length and region_length == region_length and region_length > max_length:
        return False

    support = _clean(
        row.get("map_support_class")
        or row.get("pre_action_combined_map_support_class")
        or row.get("pre_action_map_support_class")
    )
    allowed_support = set(gate.get("allowed_map_limited_classes", []) or [])
    if not support or support not in allowed_support:
        return False

    return True


def action_is_allowed_by_rule(action_name: str, row: Mapping[str, object], *, repair_baseline: bool = True) -> Tuple[bool, str]:
    action = _clean(action_name)
    if not action:
        return False, "empty_action"

    if repair_baseline and ACTION_SELECTION_RULES.get("exclude_route_preflight_for_repair_baseline", True):
        if action_kind(action) == "route_preflight":
            return False, "route_preflight_excluded_from_repair_baseline"

    reference_actions = set(ACTION_SELECTION_RULES.get("reference_guided_actions", []) or [])
    if action in reference_actions and not _reference_usable(row):
        low_conf_actions = set(ACTION_SELECTION_RULES.get("low_confidence_reference_guided_actions", []) or [])
        if action not in low_conf_actions or not _low_confidence_reference_gap_usable(row):
            return False, "reference_guided_blocked_reference_not_map_compatible"

    map_allowed = _map_override_allowed(row)
    if map_allowed and action not in map_allowed:
        return False, "blocked_by_map_support_override"

    return True, "allowed"


def rank_actions_for_region(
    row: Mapping[str, object],
    available_actions: Sequence[str],
    *,
    repair_baseline: bool = True,
) -> List[Dict[str, object]]:
    priority = _priority_list(row)
    priority_index = {action: index for index, action in enumerate(priority)}
    maturity_rank = ACTION_SELECTION_RULES.get("maturity_rank", {})
    ranked: List[Dict[str, object]] = []
    for action in _unique(available_actions):
        allowed, reason = action_is_allowed_by_rule(action, row, repair_baseline=repair_baseline)
        maturity = action_maturity(action)
        ranked.append(
            {
                "action_name": action,
                "rule_allowed": allowed,
                "rule_block_reason": reason,
                "rule_priority": priority_index.get(action, 10_000),
                "maturity": maturity,
                "maturity_rank": int(maturity_rank.get(maturity, 99)) if isinstance(maturity_rank, Mapping) else 99,
            }
        )
    ranked.sort(
        key=lambda item: (
            0 if item["rule_allowed"] else 1,
            int(item["rule_priority"]),
            int(item["maturity_rank"]),
            str(item["action_name"]),
        )
    )
    return ranked


def select_rule_action(
    row: Mapping[str, object],
    available_actions: Sequence[str],
    *,
    repair_baseline: bool = True,
) -> Dict[str, object]:
    ranked = rank_actions_for_region(row, available_actions, repair_baseline=repair_baseline)
    if not ranked:
        return {
            "selected_action": "",
            "selection_status": "no_available_action",
            "selection_reason": "no actions were supplied for this region",
            "ranked_actions": "",
        }
    first_allowed = next((item for item in ranked if item["rule_allowed"]), None)
    chosen = first_allowed or ranked[0]
    status = "selected_allowed_action" if first_allowed else "fallback_no_rule_allowed_action"
    return {
        "selected_action": chosen["action_name"],
        "selection_status": status,
        "selection_reason": chosen["rule_block_reason"],
        "ranked_actions": ",".join(
            f"{item['action_name']}:{'allow' if item['rule_allowed'] else item['rule_block_reason']}" for item in ranked
        ),
    }


def rule_policy_contract() -> Dict[str, object]:
    return {
        "rule_policy_version": ACTION_SELECTION_RULES["rule_policy_version"],
        "role": ACTION_SELECTION_RULES["role"],
        "principle": "The rule policy is a deterministic baseline and legality mask. It does not use action outcomes; GNN/RL is evaluated against it and learns only within the legal action set.",
        "config_path": str(CONFIG_DIR / "action_selection_rules.json"),
    }

