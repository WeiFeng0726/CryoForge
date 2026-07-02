#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cryoforge_agent.stage_policy import (
    ACTION_REGISTRY,
    STAGE_POLICY,
    REPAIR_ACTIONS,
    ROUTE_PREFLIGHT_ACTIONS,
    stage_for_action,
)
from cryoforge_agent.action_rule_policy import ACTION_SELECTION_RULES, select_rule_action
from cryoforge_agent.learning_policy import learning_contract
from cryoforge_agent.qc_gate import QC_GATE_POLICY


def main() -> int:
    stages = STAGE_POLICY["stages"]
    assert all(str(i) in stages for i in range(6)), "Stage policy must define stages 0-5."
    overlap = REPAIR_ACTIONS & ROUTE_PREFLIGHT_ACTIONS
    assert not overlap, f"Actions cannot be both repair and route/preflight: {sorted(overlap)}"
    for action in ACTION_REGISTRY["stage_action_mapping"]:
        stage_id = stage_for_action(action)
        assert 0 <= stage_id <= 5, f"Invalid stage id for {action}: {stage_id}"
    contract = learning_contract()
    assert "stage_id" in contract["rl_state_fields"], "RL state must be stage-aware."
    assert "stage_id" in contract["gnn_targets"], "GNN targets must include stage."
    assert ACTION_SELECTION_RULES["selection_mode"] == "priority_first_available_action"
    sample_rule = select_rule_action(
        {
            "level1_error_type": "BROKEN_BACKBONE_CONNECTIVITY",
            "level2_error_subtype": "false_link_excess_like",
            "map_support_class": "map_supported",
        },
        ["BREAK_BAD_LINK", "SPLIT_THEN_LOCAL_STITCH"],
    )
    assert sample_rule["selected_action"] == "SPLIT_THEN_LOCAL_STITCH"
    assert "map_supported_positive" in QC_GATE_POLICY["formal_effectiveness_labels"]
    assert "connectivity_or_candidate_improved_but_map_limited" in QC_GATE_POLICY["positive_signal_labels"]
    assert "low_density_reference_guided_positive" in QC_GATE_POLICY["low_confidence_effectiveness_labels"]
    print("config validation OK")
    print(f"repair_actions={len(REPAIR_ACTIONS)} route_preflight_actions={len(ROUTE_PREFLIGHT_ACTIONS)}")
    print(f"qc_gate_policy={QC_GATE_POLICY['qc_gate_policy_version']}")
    print(f"action_rule_policy={ACTION_SELECTION_RULES['rule_policy_version']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


