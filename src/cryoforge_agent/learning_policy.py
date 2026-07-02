from __future__ import annotations

from typing import Dict, List


GNN_TARGETS: List[str] = [
    "region_boundary_quality",
    "stage_id",
    "level1_expert_error_class",
    "level2_machine_error_subtype",
    "repairability_status",
    "action_applicability",
    "expected_gain",
    "execution_risk",
    "stage_transition_likelihood",
    "final_delivery_likelihood",
]


RL_STATE_FIELDS: List[str] = [
    "stage_id",
    "level1_error_class",
    "level2_error_subtype",
    "region_size",
    "map_support_class",
    "halfmap_support_class",
    "af_map_compatibility_class",
    "sequence_support",
    "prior_availability",
    "connectivity_burden",
    "unresolved_stage1_mask",
    "previous_action_history",
    "timeout_history",
    "rollback_history",
    "no_effect_history",
]


REWARD_COMPONENTS: Dict[str, float] = {
    "quality_gain": 1.0,
    "stage_progress_reward": 0.7,
    "connectivity_gain_reward": 0.6,
    "map_support_reward": 0.5,
    "reference_consistency_reward": 0.25,
    "compute_penalty": -0.15,
    "timeout_penalty": -1.0,
    "rollback_penalty": -0.8,
    "neighbor_damage_penalty": -1.0,
    "stage_mismatch_penalty": -0.7,
    "heavy_action_penalty": -0.2,
}


def learning_contract() -> Dict[str, object]:
    return {
        "gnn_targets": GNN_TARGETS,
        "rl_state_fields": RL_STATE_FIELDS,
        "reward_components": REWARD_COMPONENTS,
        "principle": (
            "GNN learns stage-aware region boundaries, error types, repairability, and action priors. "
            "RL/bandit chooses only among legal, stage-eligible actions after QC-Gate and deterministic "
            "error-to-action rule masks. The deterministic rule policy is the formal baseline, not the "
            "learning target itself."
        ),
    }

