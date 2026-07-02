from __future__ import annotations

from .types import GapCandidatePlan, GapQCContract


COMMON_HARD_GATES = (
    "target_region_only_or_declared_child_region",
    "anchors_not_displaced_beyond_threshold",
    "no_new_severe_clash_or_geometry_outlier",
    "neighbor_regions_not_degraded",
    "candidate_coordinates_exist_and_are_parseable",
)


def qc_contract_for_plan(plan: GapCandidatePlan) -> GapQCContract:
    if plan.repairability_status == "REFERENCE_GUIDED_LOWCONF_REPAIRABLE":
        return GapQCContract(
            contract_name="gap_qc_v4_lowconf_reference_guided",
            hard_gates=COMMON_HARD_GATES
            + (
                "local_reference_compatible_with_anchors",
                "map_nonconflict_required_not_map_improvement_required",
                "output_labeled_low_confidence_reference_guided",
            ),
            primary_success_metrics=(
                "gap_closed_or_connectivity_improved",
                "backbone_geometry_improved_or_stable",
                "reference_backbone_similarity_improved_where_reference_is_allowed",
                "full_or_half_map_not_worse_when_available",
            ),
            supporting_metrics=(
                "inserted_residue_count",
                "anchor_ca_rmsd",
                "local_clash_delta",
                "local_q_score_delta_if_available",
                "local_fsc_q_delta_if_available",
            ),
            acceptance_labels=(
                "low_confidence_reference_guided_gap_filled",
                "connectivity_only_improved_lowconf",
                "partial_improved_mask_remainder",
            ),
            rollback_labels=(
                "reference_map_conflict",
                "anchor_displaced",
                "geometry_regression",
                "neighbor_damage",
                "candidate_outside_target",
            ),
        )
    if plan.repairability_status == "MAP_FIRST_REPAIRABLE":
        return GapQCContract(
            contract_name="gap_qc_v4_map_first",
            hard_gates=COMMON_HARD_GATES
            + (
                "local_path_density_supported_or_partial",
                "full_or_half_map_nonconflict",
            ),
            primary_success_metrics=(
                "gap_closed_or_connectivity_improved",
                "ca_distance_break_reduced",
                "peptide_connectivity_reasonable",
                "local_map_fit_improved_or_stable",
                "backbone_geometry_improved_or_stable",
            ),
            supporting_metrics=(
                "local_q_score_delta",
                "local_fsc_q_delta",
                "anchor_ca_rmsd",
                "local_clash_delta",
                "inserted_residue_count",
            ),
            acceptance_labels=(
                "high_confidence_gap_repaired",
                "map_supported_connectivity_improved",
                "partial_improved_mask_remainder",
            ),
            rollback_labels=(
                "map_supported_true_regression",
                "anchor_displaced",
                "geometry_regression",
                "neighbor_damage",
                "candidate_outside_target",
            ),
        )
    if plan.repairability_status == "CLEAN_THEN_REBUILD_REQUIRED":
        return GapQCContract(
            contract_name="gap_qc_v4_clean_then_rebuild",
            hard_gates=COMMON_HARD_GATES
            + (
                "false_link_removed_or_fragment_cleaned",
                "no_forced_reconnect_without_anchor_support",
            ),
            primary_success_metrics=(
                "impossible_link_removed",
                "fragmentation_reduced",
                "gap_closed_when_anchor_path_is_unique",
                "backbone_geometry_improved_or_stable",
            ),
            supporting_metrics=(
                "deleted_unsupported_atom_count",
                "ca_distance_break_delta",
                "local_clash_delta",
                "anchor_ca_rmsd",
            ),
            acceptance_labels=(
                "cleaned_unsupported_fragment",
                "false_link_removed",
                "split_then_gap_repaired",
                "partial_improved_mask_remainder",
            ),
            rollback_labels=(
                "overcleaned_supported_density",
                "anchor_displaced",
                "neighbor_damage",
                "geometry_regression",
            ),
        )
    return GapQCContract(
        contract_name="gap_qc_v4_route_preflight_or_deferred",
        hard_gates=("route_evidence_written", "no_coordinate_commit_without_repairability"),
        primary_success_metrics=(
            "repairability_reclassified",
            "action_space_reduced",
            "stage4_or_expert_review_triggered_when_unsafe",
        ),
        supporting_metrics=("anchor_report", "fragment_graph", "reference_compatibility_report"),
        acceptance_labels=("route_helpful", "repairability_reclassified", "deferred_safely"),
        rollback_labels=("route_inconclusive",),
    )

