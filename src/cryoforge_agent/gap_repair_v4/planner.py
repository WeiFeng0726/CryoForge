from __future__ import annotations

from .types import CandidateStep, GapCandidatePlan, GapClassification


def _base_audit_steps() -> list[CandidateStep]:
    return [
        CandidateStep(1, "context_audit", "route_preflight", "GAP_CONTEXT_AUDIT", "gap_context_report", "classify local gap, surrounding fragments, map/ref support, and unsafe neighbors"),
        CandidateStep(2, "anchor_scan", "route_preflight", "GAP_BOUNDARY_ANCHOR_SCAN", "anchor_report", "lock stable left/right anchors before any coordinate edit"),
        CandidateStep(3, "fragment_graph", "route_preflight", "FRAGMENT_GRAPH_BUILD", "fragment_graph", "detect nearby fragments, false edges, and candidate insertion paths"),
    ]


def _step(order: int, name: str, kind: str, action: str, output: str, rationale: str, max_candidates: int = 1) -> CandidateStep:
    return CandidateStep(order, name, kind, action, output, rationale, max_candidates)


def build_candidate_plan(classification: GapClassification, *, max_candidates_per_generator: int = 6) -> GapCandidatePlan:
    cls = classification.gap_class
    status = classification.repairability_status
    if status in {"STAGE4_NON_ACTIONABLE", "GLOBAL_RECOVERY_REQUIRED"}:
        return GapCandidatePlan(
            sample_id=classification.sample_id,
            init_mode=classification.init_mode,
            region_id=classification.region_id,
            gap_class=cls,
            repairability_status=status,
            confidence_label=classification.confidence_label,
            primary_strategy=classification.primary_strategy,
            plan_status="deferred",
            steps=tuple(_base_audit_steps()),
            deferred_reason="not_safe_for_local_gap_surgery" if status == "STAGE4_NON_ACTIONABLE" else "requires_global_or_domain_recovery",
        )

    steps = _base_audit_steps()
    order = len(steps) + 1

    if cls in {"FALSE_LINK", "FRAGMENTED_LOCAL_MODEL"}:
        steps.extend(
            [
                _step(order, "clean_wrong_context", "coordinate_preparation", "GAP_CONTEXT_CLEAN", "cleaned_local_model", "delete/trim wrong local fragments and split impossible peptide links before bridge generation"),
                _step(order + 1, "split_first_candidate", "coordinate_probe", "FALSE_LINK_SPLIT_ONLY", "split_only_candidate", "commit only the split when the current link is physically impossible"),
                _step(order + 2, "split_then_stitch_candidates", "coordinate_probe", "SPLIT_THEN_LOCAL_STITCH", "split_then_stitch_candidates", "generate local bridge candidates only after split/anchor checks pass", max_candidates_per_generator),
                _step(order + 3, "backbone_regularize", "local_relax", "BACKBONE_ONLY_RSR", "regularized_backbone_candidates", "geometry-only rescue after accepted split/stitch candidate, not a primary repair"),
            ]
        )
    elif cls in {"SHORT_MISSING_GAP", "UNBUILT_DENSITY"}:
        steps.extend(
            [
                _step(order, "clean_wrong_context", "coordinate_preparation", "GAP_CONTEXT_CLEAN", "cleaned_local_model", "remove unsupported atoms around gap before rebuilding"),
                _step(order + 1, "polyala_gap_candidates", "coordinate_probe", "SHORT_GAP_POLYALA_BUILD", "polyala_backbone_candidates", "build conservative backbone-only poly-Ala candidates under map/anchor constraints", max_candidates_per_generator),
                _step(order + 2, "local_stitch_candidates", "coordinate_probe", "LOCAL_BACKBONE_STITCH", "stitched_backbone_candidates", "generate map-first stitch candidates for short anchor-to-anchor gaps", max_candidates_per_generator),
                _step(order + 3, "backbone_regularize", "local_relax", "BACKBONE_ONLY_RSR", "regularized_backbone_candidates", "regularize backbone without sidechain forcing"),
            ]
        )
    elif cls in {"LOW_DENSITY_GAP", "LONG_MISSING_FRAGMENT"} and status == "REFERENCE_GUIDED_LOWCONF_REPAIRABLE":
        steps.extend(
            [
                _step(order, "clean_wrong_context", "coordinate_preparation", "GAP_CONTEXT_CLEAN", "cleaned_local_model", "trim unsupported fragments while preserving stable anchors"),
                _step(order + 1, "reference_graft_candidates", "coordinate_probe", "REF_GUIDED_GAP_BRIDGE_LOWCONF", "low_confidence_reference_bridge_candidates", "use reference only where local anchors/ref trend are compatible and map does not conflict", max_candidates_per_generator),
                _step(order + 2, "polyala_fallback_candidates", "coordinate_probe", "SHORT_GAP_POLYALA_BUILD", "polyala_fallback_candidates", "fallback backbone-only bridge if reference graft is overcommitted", max(2, max_candidates_per_generator // 2)),
                _step(order + 3, "backbone_regularize", "local_relax", "BACKBONE_ONLY_RSR", "regularized_lowconf_candidates", "regularize low-confidence bridge while keeping anchors fixed"),
            ]
        )
    elif cls == "REGISTER_AMBIGUOUS_GAP":
        steps.extend(
            [
                _step(order, "register_anchor_scan", "route_preflight", "REGISTER_SHIFT_REALIGN", "register_anchor_report", "test sequence/register shifts before coordinate repair"),
                _step(order + 1, "reference_anchor_scan", "route_preflight", "PRIOR_PREFLIGHT", "reference_anchor_report", "check whether AF/PDB prior supports a unique register"),
            ]
        )
    else:
        steps.extend(
            [
                _step(order, "split_mixed_region", "route_preflight", "SPLIT_REGION", "child_regions", "split mixed/coarse gap window into independently repairable children"),
                _step(order + 1, "anchor_to_anchor_probe", "coordinate_probe", "ANCHOR_TO_ANCHOR_BACKBONE_REBUILD", "anchor_bridge_candidates", "try only after audit confirms a unique modelable path", max(2, max_candidates_per_generator // 2)),
            ]
        )

    steps.append(
        _step(
            len(steps) + 1,
            "candidate_select_commit",
            "selection",
            "GAP_QC_SELECT",
            "selected_gap_patch_or_rollback",
            "rank candidates with gap-specific QC, commit only if hard gates pass; otherwise rollback or Stage4",
        )
    )
    return GapCandidatePlan(
        sample_id=classification.sample_id,
        init_mode=classification.init_mode,
        region_id=classification.region_id,
        gap_class=classification.gap_class,
        repairability_status=classification.repairability_status,
        confidence_label=classification.confidence_label,
        primary_strategy=classification.primary_strategy,
        plan_status="submit_ready_plan",
        steps=tuple(steps),
    )

