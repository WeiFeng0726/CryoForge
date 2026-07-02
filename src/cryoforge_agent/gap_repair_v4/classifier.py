from __future__ import annotations

from collections.abc import Mapping

from .types import GapClassification


MAP_USABLE = {
    "map_support_usable",
    "map_supported",
    "path_density_supported",
    "map_support_partial",
}
MAP_STRONG = {"map_support_usable", "map_supported", "path_density_supported"}
MAP_LIMITED = {
    "low_half_map_support",
    "half_map_unsupported",
    "full_map_unsupported",
    "full_and_half_map_unsupported",
    "map_support_unknown",
    "unknown_or_partial",
}
REFERENCE_CONFLICT = {
    "reference_unusable_or_map_conflict_non_actionable",
    "reference_guided_blocked_map_first_reroute",
}


def _text(row: Mapping[str, object], key: str, default: str = "") -> str:
    value = row.get(key, default)
    if value is None:
        return default
    return str(value).strip()


def _num(row: Mapping[str, object], key: str, default: float = 0.0) -> float:
    value = _text(row, key)
    if not value:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def _truthy(row: Mapping[str, object], key: str) -> bool:
    return _text(row, key).lower() in {"1", "true", "yes", "y"}


def _first(row: Mapping[str, object], *keys: str) -> str:
    for key in keys:
        value = _text(row, key)
        if value:
            return value
    return ""


def _reference_locally_supported(row: Mapping[str, object]) -> bool:
    if _truthy(row, "lowconf_ref_guided_candidate_flag") or _truthy(row, "qc_gap_bridge_reference_guided_flag"):
        return True
    if _first(row, "reference_adaptation_status", "region_reference_adaptation_status") == "ok":
        pairs = _num(row, "reference_target_ca_pairs") or _num(row, "reference_anchor_pairs") or _num(row, "region_reference_target_ca_pairs")
        coverage = _num(row, "reference_target_coverage") or _num(row, "region_reference_target_coverage")
        if pairs >= 3 and coverage >= 0.3:
            return True
    reason = _first(row, "screen_reference_reason", "lowconf_preflight_release_reason", "qc_lowconf_preflight_release_reason")
    return "reference_matches_init_anchors" in reason or "local_anchor_support" in reason


def _reference_conflicts(row: Mapping[str, object]) -> bool:
    labels = {
        _text(row, "qc_gate_label"),
        _text(row, "pre_action_qc_gate_label"),
        _text(row, "screen_reference_gate"),
    }
    if labels & REFERENCE_CONFLICT:
        return True
    if _first(row, "af_map_compatibility_class", "region_af_map_compatibility_class") in {"low", "not_evaluable"} and not _reference_locally_supported(row):
        return True
    return False


def _map_class(row: Mapping[str, object]) -> str:
    return _first(
        row,
        "map_support_class",
        "region_map_support_class",
        "qc_map_support_class",
        "pre_action_combined_map_support_class",
        "region_pre_action_combined_map_support_class",
        "gap_bridge_map_support_class",
        "qc_gap_bridge_map_support_class",
    )


def classify_gap(row: Mapping[str, object]) -> GapClassification:
    """Classify a gap/fragment/connectivity region for Gap Surgery v4.

    Runtime classification intentionally uses map, half-map/Q/FSC-Q, local
    reference compatibility, geometry, and connectivity signals. Gold fields,
    if present in benchmark tables, are ignored by this policy.
    """

    sample_id = _first(row, "sample_id", "qc_sample_id")
    init_mode = _first(row, "init_mode", "qc_mode")
    region_id = _first(row, "region_id", "qc_region_id")
    chain_id = _first(row, "chain_id", "region_chain_id")
    start = _first(row, "start_residue", "region_start_residue")
    end = _first(row, "end_residue", "region_end_residue")
    length = _num(row, "region_length") or _num(row, "region_region_length") or _num(row, "residue_count")
    gap_count = _num(row, "gap_count")
    level1 = _first(row, "level1_expert_error_class", "region_level1_error_type")
    level2 = _first(row, "level2_machine_error_subtype", "region_level2_error_subtype")
    dominant_error = _first(row, "dominant_error_type", "region_dominant_error_type")
    notes = " ".join(
        _text(row, key)
        for key in (
            "notes",
            "stage1_reroute_reason",
            "region_stage1_resolution_status_old",
            "stage1_stage23_candidate_reason",
            "candidate_reason",
            "qc_decision_reason",
            "selected_reason",
            "error_type_reason",
            "region_primary_supporting_metrics",
            "region_qc_gate_label",
        )
    ).lower()
    map_class = _map_class(row)
    mean_fscq = _num(row, "mean_fsc_q", default=999.0)
    if mean_fscq == 999.0:
        mean_fscq = _num(row, "region_mean_fsc_q", default=999.0)
    min_fscq = _num(row, "min_fsc_q", default=999.0)
    if min_fscq == 999.0:
        min_fscq = _num(row, "region_min_fsc_q", default=999.0)
    mean_q = _num(row, "mean_q_score", default=999.0)
    if mean_q == 999.0:
        mean_q = _num(row, "region_mean_q_score", default=999.0)
    min_q = _num(row, "min_q_score", default=999.0)
    if min_q == 999.0:
        min_q = _num(row, "region_min_q_score", default=999.0)
    geometry_density = _num(row, "geometry_outlier_density")
    severe_fraction = _num(row, "severe_residue_fraction")
    reference_ok = _reference_locally_supported(row)
    reference_conflict = _reference_conflicts(row)
    modelable = _truthy(row, "coordinate_repair_modelable_flag") or _text(row, "candidate_actionability").startswith("submit_ready")
    path_supported = _text(row, "gap_bridge_map_support_class") == "path_density_supported" or _text(
        row, "qc_gap_bridge_map_support_class"
    ) == "path_density_supported"

    reasons: list[str] = []
    if map_class:
        reasons.append(f"map={map_class}")
    if gap_count:
        reasons.append(f"gap_count={gap_count:g}")
    if length:
        reasons.append(f"length={length:g}")
    if reference_ok:
        reasons.append("local_reference_supported")
    if reference_conflict:
        reasons.append("reference_conflict_or_unusable")
    if path_supported:
        reasons.append("path_density_supported")

    map_limited = map_class in MAP_LIMITED or mean_fscq < 0.25 or min_fscq < 0.10
    map_usable = map_class in MAP_USABLE or path_supported
    map_strong = map_class in MAP_STRONG or path_supported

    false_link_signal = (
        "false_link" in level2
        or "false peptide" in notes
        or "impossible peptide" in notes
        or "cross" in notes and "domain" in notes
        or level1 == "BROKEN_BACKBONE_CONNECTIVITY" and "missing" not in level2
    )
    fragmented_signal = (
        "fragment" in level2
        or "fragment" in notes
        or severe_fraction >= 0.5
        or geometry_density >= 0.7 and gap_count >= 1
    )
    register_signal = "register" in level2 or "register" in notes or "correspondence" in level2 or "correspondence" in notes
    unbuilt_signal = "unbuilt" in level2 or "missing_fragment" in level2 or "missing" in notes

    if "domain" in notes or "global" in notes:
        gap_class = "GLOBAL_OR_DOMAIN_RECOVERY"
        status = "GLOBAL_RECOVERY_REQUIRED"
        confidence = "do_not_local_repair"
        strategy = "stage0_global_recovery"
    elif false_link_signal and not unbuilt_signal:
        gap_class = "FALSE_LINK"
        status = "CLEAN_THEN_REBUILD_REQUIRED"
        confidence = "map_first"
        strategy = "split_clean_anchor_then_optional_stitch"
    elif register_signal:
        gap_class = "REGISTER_AMBIGUOUS_GAP"
        status = "ROUTE_PREFLIGHT_REQUIRED"
        confidence = "diagnostic_first"
        strategy = "register_anchor_scan_before_coordinate_repair"
    elif gap_count >= 1 and 1 <= length <= 8 and map_usable:
        gap_class = "SHORT_MISSING_GAP"
        status = "MAP_FIRST_REPAIRABLE"
        confidence = "high_confidence" if map_strong else "medium_confidence"
        strategy = "map_first_short_gap_multi_candidate"
    elif gap_count >= 1 and 1 <= length <= 12 and map_limited and reference_ok and not reference_conflict:
        gap_class = "LOW_DENSITY_GAP"
        status = "REFERENCE_GUIDED_LOWCONF_REPAIRABLE"
        confidence = "low_confidence_reference_guided"
        strategy = "low_confidence_reference_guided_bridge"
    elif unbuilt_signal and map_usable and length <= 24:
        gap_class = "UNBUILT_DENSITY"
        status = "MAP_FIRST_REPAIRABLE"
        confidence = "medium_confidence"
        strategy = "map_first_unbuilt_density_candidates"
    elif fragmented_signal and map_usable:
        gap_class = "FRAGMENTED_LOCAL_MODEL"
        status = "CLEAN_THEN_REBUILD_REQUIRED"
        confidence = "medium_confidence"
        strategy = "clean_fragments_then_anchor_rebuild"
    elif unbuilt_signal and reference_ok and not reference_conflict and length <= 24:
        gap_class = "LONG_MISSING_FRAGMENT"
        status = "REFERENCE_GUIDED_LOWCONF_REPAIRABLE" if map_limited else "ROUTE_PREFLIGHT_REQUIRED"
        confidence = "low_confidence_reference_guided" if map_limited else "diagnostic_first"
        strategy = "anchor_to_anchor_reference_or_map_candidate_generation"
    elif map_limited and not reference_ok:
        gap_class = "NON_ACTIONABLE_GAP"
        status = "STAGE4_NON_ACTIONABLE"
        confidence = "data_limited"
        strategy = "keep_uncertain_or_expert_review"
    else:
        gap_class = "MIXED_GAP_AUDIT"
        status = "ROUTE_PREFLIGHT_REQUIRED"
        confidence = "diagnostic_first"
        strategy = "gap_context_audit_before_repair"

    evidence = {
        "level1_expert_error_class": level1,
        "level2_machine_error_subtype": level2,
        "dominant_error_type": dominant_error,
        "map_support_class": map_class,
        "mean_fsc_q": _text(row, "mean_fsc_q"),
        "min_fsc_q": _text(row, "min_fsc_q"),
        "mean_q_score": _text(row, "mean_q_score"),
        "min_q_score": _text(row, "min_q_score"),
        "geometry_outlier_density": _text(row, "geometry_outlier_density"),
        "reference_target_coverage": _text(row, "reference_target_coverage"),
        "reference_anchor_pairs": _first(row, "reference_anchor_pairs", "region_reference_target_ca_pairs"),
        "screen_reference_reason": _text(row, "screen_reference_reason"),
        "candidate_actionability": _text(row, "candidate_actionability"),
        "coordinate_repair_modelable_flag": _text(row, "coordinate_repair_modelable_flag"),
        "modelable_signal": "1" if modelable else "0",
        "map_limited_signal": "1" if map_limited else "0",
        "map_usable_signal": "1" if map_usable else "0",
        "reference_local_support_signal": "1" if reference_ok else "0",
        "reference_conflict_signal": "1" if reference_conflict else "0",
    }

    return GapClassification(
        sample_id=sample_id,
        init_mode=init_mode,
        region_id=region_id,
        chain_id=chain_id,
        start_residue=start,
        end_residue=end,
        gap_class=gap_class,
        repairability_status=status,
        confidence_label=confidence,
        primary_strategy=strategy,
        reasons=tuple(reasons),
        evidence=evidence,
    )

