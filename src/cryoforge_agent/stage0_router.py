from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Dict, Iterable, Mapping, Sequence


ROUTE_INPUT_OR_QC_INCOMPLETE = "STAGE0_INPUT_OR_QC_INCOMPLETE"
ROUTE_GLOBAL_RECOVERY = "STAGE0_GLOBAL_RECOVERY_OR_REBUILD_REQUIRED"
ROUTE_STAGE1 = "STAGE0_PASS_TO_STAGE1_CONNECTIVITY_OR_GAP"
ROUTE_STAGE2 = "STAGE0_PASS_TO_STAGE2_BACKBONE_FRAGMENT_REPAIR"
ROUTE_STAGE3 = "STAGE0_PASS_TO_STAGE3_LOCAL_DETAIL_REPAIR"
ROUTE_DATA_LIMITED = "STAGE0_DATA_LIMITED_NOT_ACTIONABLE"
ROUTE_NO_ACTION = "STAGE0_NO_ACTION_NEEDED_LIKELY_GOOD"
ROUTE_SELECTOR_AUDIT = "STAGE0_SELECTOR_AUDIT_NEEDED"

REPAIR_ROUTES = {ROUTE_STAGE1, ROUTE_STAGE2, ROUTE_STAGE3}
HARD_STOP_ROUTES = {ROUTE_INPUT_OR_QC_INCOMPLETE, ROUTE_GLOBAL_RECOVERY, ROUTE_DATA_LIMITED}
CANONICAL_ROUTES = {
    ROUTE_INPUT_OR_QC_INCOMPLETE,
    ROUTE_GLOBAL_RECOVERY,
    ROUTE_STAGE1,
    ROUTE_STAGE2,
    ROUTE_STAGE3,
    ROUTE_DATA_LIMITED,
    ROUTE_NO_ACTION,
    ROUTE_SELECTOR_AUDIT,
}

ROUTE_ALIASES = {
    "STAGE0_INPUT_INVALID": ROUTE_INPUT_OR_QC_INCOMPLETE,
    "STAGE0_REBUILD_OR_GLOBAL_RECOVERY_REQUIRED": ROUTE_GLOBAL_RECOVERY,
    "STAGE0_PASS_TO_STAGE1_UPSTREAM_REPAIR": ROUTE_STAGE1,
    "enter_stage1_upstream_repair_first": ROUTE_STAGE1,
    "enter_stage2_backbone_or_fragment_repair": ROUTE_STAGE2,
    "enter_stage3_sidechain_and_local_clash_cleanup": ROUTE_STAGE3,
    "data_limited_not_actionable": ROUTE_DATA_LIMITED,
    "no_action_needed_likely_good_or_no_local_target": ROUTE_NO_ACTION,
    "selector_audit_before_no_action": ROUTE_SELECTOR_AUDIT,
}

RUNTIME_REQUIRED_STATUS_COLUMNS = (
    "init_model_path_status",
    "full_map_path_status",
    "half_map1_path_status",
    "half_map2_path_status",
)

OK_PATH_STATUS = {"ok", "sample_level_resolved", "discovered"}
MAP_SUPPORTED_CLASSES = {
    "map_supported",
    "full_and_half_map_supported",
    "full_half_supported",
    "high",
    "good",
    "supported",
}
MAP_LIMITED_CLASSES = {
    "full_and_half_map_unsupported",
    "full_map_unsupported",
    "half_map_unsupported",
    "low_half_map_support",
    "weak",
    "low",
    "fragmented_density",
    "unknown_or_partial",
}
REFERENCE_HIGH_CLASSES = {"high", "af_reference_allowed_as_weighted_auxiliary", "local_high"}
REFERENCE_CONFLICT_CLASSES = {
    "low",
    "low_or_map_conflict",
    "map_conflict",
    "reference_conflict",
    "no_reliable_anchor",
}

LEVEL1_STAGE1 = {
    "BROKEN_BACKBONE_CONNECTIVITY",
    "MISSING_OR_UNBUILT_FRAGMENT",
    "REGISTER_OR_CHAIN_CORRESPONDENCE",
    "GLOBAL_FIT_GOOD_LOCAL_CONNECTIVITY_DEFECT",
    "GLOBAL_FIT_GOOD_LOCAL_FRAGMENTATION",
    "EXTRA_OVERBUILT_FRAGMENT_OR_DOMAIN",
    "ORIENTATION_OR_TOPOLOGY_INVERSION",
    "MIXED_OR_REGION_TOO_COARSE",
}
LEVEL1_STAGE2 = {"BACKBONE_LOCAL_MISFIT"}
LEVEL1_STAGE3 = {"SIDECHAIN_OR_LOCAL_CLASH"}
LEVEL1_STAGE4 = {"UNSUPPORTED_OR_DATA_LIMITED_REGION", "WEAK_DENSITY_OR_UNSUPPORTED_FRAGMENT"}

LEVEL2_STAGE1 = {
    "false_peptide_connectivity_like",
    "false_link_excess_like",
    "fragmented_local_segment_like",
    "fragment_gap_like",
    "short_gap_missing_fragment_like",
    "missing_fragment_like",
    "missing_fragment_or_unbuilt_density_like",
    "register_shift_like",
    "chain_correspondence_like",
    "extra_overbuilt_fragment_or_domain_like",
    "orientation_topology_inversion_like",
    "mixed_split_first",
}
LEVEL2_STAGE2 = {"peptide_flip_like", "short_torsion_window_like", "local_pose_rsr_like", "delete_rebuild_fragment_like"}
LEVEL2_STAGE3 = {"sidechain_rotamer_like", "sidechain_clash_pose_like"}
LEVEL2_STAGE4 = {
    "weak_density_non_actionable",
    "weak_map_reference_probe_like",
    "fragmented_density_non_actionable_like",
    "unsupported_terminal_trim_like",
    "overbuilt_unsupported_segment",
}


@dataclass(frozen=True)
class RegionRepairability:
    stage_id: int
    repairability_status: str
    repairability_reason: str
    reference_usage_status: str
    map_support_status: str
    level1_error_class: str
    level2_error_subtype: str
    region_length: int = 0


@dataclass(frozen=True)
class RegionSummary:
    region_count: int = 0
    max_region_length: int = 0
    total_region_residues: int = 0
    max_region_severity_score: float = 0.0
    dominant_error_type_counts: str = ""
    candidate_actionability_counts: str = ""
    dominant_signal_source_counts: str = ""
    stage1_region_count: int = 0
    stage2_region_count: int = 0
    stage3_region_count: int = 0
    stage4_region_count: int = 0
    repairable_map_supported_region_count: int = 0
    repairable_low_confidence_reference_region_count: int = 0
    repairable_map_first_region_count: int = 0
    data_limited_region_count: int = 0
    selector_audit_region_count: int = 0
    action_ready_region_count: int = 0
    region_repairability_counts: str = ""
    region_reference_usage_counts: str = ""
    region_map_support_counts: str = ""

    def asdict(self) -> Dict[str, object]:
        out = asdict(self)
        out["max_region_severity_score"] = f"{self.max_region_severity_score:.4f}"
        return out


@dataclass(frozen=True)
class Stage0Decision:
    stage0_rule_route_class: str
    stage0_route_class: str
    pass_to_repair: bool
    current_stage: int
    confidence: float
    major_reasons: list[str] = field(default_factory=list)
    required_next_evidence: list[str] = field(default_factory=list)
    reference_scope_action_policy: str = ""
    rationale: str = ""
    stage0_decision_source: str = "rule"
    stage0_gnn_route_class: str = ""
    stage0_rl_route_class: str = ""
    stage0_model_route_block_reason: str = ""
    stage0_safety_gate_status: str = "rule_only"

    def asdict(self) -> Dict[str, object]:
        out = asdict(self)
        out["pass_to_repair"] = "true" if self.pass_to_repair else "false"
        out["confidence"] = f"{self.confidence:.2f}"
        out["major_reasons"] = ";".join(self.major_reasons)
        out["required_next_evidence"] = ";".join(self.required_next_evidence)
        return out


def canonical_route(route: object) -> str:
    text = str(route or "").strip()
    if not text:
        return ""
    return ROUTE_ALIASES.get(text, text)


def safe_float(value: object, default: float = 0.0) -> float:
    try:
        parsed = float(str(value or "").strip())
    except ValueError:
        return default
    if parsed != parsed:
        return default
    return parsed


def safe_int(value: object, default: int = 0) -> int:
    try:
        return int(round(float(str(value or "").strip())))
    except ValueError:
        return default


def bool_text(value: object) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "y", "ok"}


def clean(value: object) -> str:
    return str(value or "").strip()


def first(row: Mapping[str, object], names: Sequence[str], default: str = "") -> str:
    for name in names:
        value = clean(row.get(name, ""))
        if value:
            return value
    return default


def status_ok(value: object) -> bool:
    return clean(value) in OK_PATH_STATUS


def runtime_missing_inputs(mode_row: Mapping[str, object]) -> list[str]:
    return [name for name in RUNTIME_REQUIRED_STATUS_COLUMNS if not status_ok(mode_row.get(name, ""))]


def qc_incomplete(metric_row: Mapping[str, object]) -> bool:
    q_flag = clean(metric_row.get("qscore_reliability_flag", "")).lower()
    f_flag = clean(metric_row.get("fscq_reliability_flag", "")).lower()
    f_usable = clean(metric_row.get("fscq_usable_flag", "")).lower()
    mean_q = clean(metric_row.get("mean_q_score", ""))
    mean_f = clean(metric_row.get("mean_fsc_q", ""))
    if q_flag in {"missing", "failed", "unusable", "false", "0"}:
        return True
    if f_flag in {"missing", "failed", "unusable", "false", "0"}:
        return True
    if f_usable in {"false", "0", "no"}:
        return True
    return not mean_q or not mean_f


def reference_usage_policy(mode_row: Mapping[str, object], reference_row: Mapping[str, object] | None = None) -> tuple[str, list[str]]:
    reference_row = reference_row or {}
    reasons: list[str] = []
    af_status = clean(mode_row.get("AF_model_path_status", ""))
    if not status_ok(af_status):
        return "reference_missing_map_first", ["af_reference_missing_or_unresolved"]

    klass = first(
        reference_row,
        ["af_map_compatibility_class", "reference_map_compatibility_class", "af_map_adaptation_class"],
        "",
    ).lower()
    if not klass:
        reasons.append("af_reference_present_local_compatibility_unknown")
        return "reference_context_only_require_local_preflight", reasons
    if klass in REFERENCE_HIGH_CLASSES:
        reasons.append("af_reference_map_compatible_high")
        return "reference_allowed_when_region_map_compatible", reasons
    if klass in {"medium", "local_medium"}:
        reasons.append("af_reference_map_compatible_medium_context_only")
        return "reference_context_only_map_first", reasons
    if klass in REFERENCE_CONFLICT_CLASSES:
        reasons.append("af_reference_conflicts_or_unanchored_map_first")
        return "reference_blocked_for_coordinate_copy_map_first", reasons
    reasons.append(f"af_reference_compatibility_{klass}")
    return "reference_context_only_map_first", reasons


def level1_error(row: Mapping[str, object]) -> str:
    return first(
        row,
        ["level1_error_class", "level1_expert_error_class", "level1_error_type", "primary_error_class", "gold_primary_error_class"],
        "",
    )


def level2_error(row: Mapping[str, object]) -> str:
    return first(row, ["level2_error_subtype", "level2_machine_error_subtype", "level2_error_type", "gold_region_error_type"], "")


def mapped_error_from_legacy(row: Mapping[str, object]) -> tuple[str, str]:
    level1 = level1_error(row)
    level2 = level2_error(row)
    if level1 or level2:
        return level1, level2
    dominant = clean(row.get("dominant_error_type", ""))
    if dominant == "register_assignment_like":
        return "REGISTER_OR_CHAIN_CORRESPONDENCE", "register_shift_like"
    if dominant == "backbone_tracing_like":
        metrics = clean(row.get("primary_supporting_metrics", ""))
        length = safe_int(row.get("region_length", row.get("residue_count", "")))
        if "correspondence_gap" in metrics or safe_int(row.get("gap_count", "")) > 0 or length >= 25:
            return "BROKEN_BACKBONE_CONNECTIVITY", "fragment_gap_like"
        return "BACKBONE_LOCAL_MISFIT", "local_pose_rsr_like"
    if dominant == "sidechain_packing_like":
        return "SIDECHAIN_OR_LOCAL_CLASH", "sidechain_rotamer_like"
    if dominant == "weak_density_loop_like":
        return "UNSUPPORTED_OR_DATA_LIMITED_REGION", "weak_density_non_actionable"
    if dominant == "mixed":
        return "MIXED_OR_REGION_TOO_COARSE", "mixed_split_first"
    return "", ""


def stage_for_error(level1: str, level2: str) -> int:
    if level2 in LEVEL2_STAGE1 or level1 in LEVEL1_STAGE1:
        return 1
    if level2 in LEVEL2_STAGE2 or level1 in LEVEL1_STAGE2:
        return 2
    if level2 in LEVEL2_STAGE3 or level1 in LEVEL1_STAGE3:
        return 3
    if level2 in LEVEL2_STAGE4 or level1 in LEVEL1_STAGE4:
        return 4
    return 2


def map_support_status(row: Mapping[str, object]) -> str:
    support = first(
        row,
        [
            "pre_action_combined_map_support_class",
            "combined_map_support_class",
            "map_support_class",
            "local_map_support_class",
            "worse_density_support_class",
        ],
        "",
    ).lower()
    if support in MAP_SUPPORTED_CLASSES:
        return "map_supported"
    if support in MAP_LIMITED_CLASSES or "unsupported" in support or "weak" in support or "low" in support:
        return "map_limited_or_partial"
    return "map_support_unknown"


def reference_locally_supported(row: Mapping[str, object]) -> bool:
    klass = first(row, ["af_map_compatibility_class", "reference_map_compatibility_class", "af_reference_map_compatibility_class"], "").lower()
    if klass in REFERENCE_HIGH_CLASSES:
        return True
    coverage = safe_float(row.get("reference_target_coverage", row.get("af_reference_target_coverage", 0)))
    pairs = safe_float(row.get("reference_target_ca_pairs", row.get("af_reference_target_ca_pairs", 0)))
    status = clean(row.get("reference_adaptation_status", "")).lower()
    return status in {"ok", "pass", "passed"} and (coverage >= 0.45 or pairs >= 4)


def classify_region_repairability(row: Mapping[str, object]) -> RegionRepairability:
    level1, level2 = mapped_error_from_legacy(row)
    stage_id = safe_int(row.get("repair_stage_id", ""), stage_for_error(level1, level2))
    length = safe_int(row.get("region_length", row.get("residue_count", "")))
    actionability = clean(row.get("candidate_actionability", "")).lower()
    repairability_class = clean(row.get("repairability_class", "")).lower()
    entry_decision = canonical_route(row.get("entry_decision", ""))
    support = map_support_status(row)
    ref_ok = reference_locally_supported(row)
    modelable = bool_text(row.get("coordinate_repair_modelable_flag", "")) or length <= 12

    if stage_id == 4:
        status = "NOT_REPAIRABLE_WEAK_DENSITY"
        reason = "stage4_data_limited_or_unsupported_region"
    elif "repair_or_route_candidate" in repairability_class or entry_decision in REPAIR_ROUTES:
        status = "REPAIRABLE_MAP_FIRST_PREFLIGHT_REQUIRED"
        reason = "released_stage_candidate_requires_route_preflight_and_local_map_gate"
    elif support == "map_supported":
        status = "REPAIRABLE_MAP_SUPPORTED"
        reason = "local_full_or_half_map_supports_coordinate_repair"
    elif support == "map_limited_or_partial" and modelable and ref_ok:
        status = "REPAIRABLE_LOW_CONFIDENCE_REFERENCE_GUIDED"
        reason = "short_or_modelable_low_density_region_with_local_reference_support"
    elif support == "map_limited_or_partial":
        status = "NOT_REPAIRABLE_WEAK_DENSITY"
        reason = "map_or_half_map_limited_without_sufficient_local_reference_support"
    elif ref_ok and actionability not in {"low", "none", "not_actionable"}:
        status = "REPAIRABLE_WITH_REFERENCE_SUPPORT"
        reason = "map_support_unknown_but_reference_anchor_support_available"
    elif actionability in {"high", "medium"}:
        status = "AUDIT_REQUIRED"
        reason = "region_released_but_map_support_or_reference_evidence_incomplete"
    else:
        status = "AUDIT_REQUIRED"
        reason = "insufficient_repairability_evidence"

    if status == "REPAIRABLE_MAP_SUPPORTED":
        ref_status = "reference_optional_context"
    elif status == "REPAIRABLE_MAP_FIRST_PREFLIGHT_REQUIRED":
        ref_status = "reference_context_only_until_local_preflight"
    elif status in {"REPAIRABLE_LOW_CONFIDENCE_REFERENCE_GUIDED", "REPAIRABLE_WITH_REFERENCE_SUPPORT"}:
        ref_status = "reference_allowed_after_local_preflight"
    else:
        ref_status = "reference_not_action_driver"

    return RegionRepairability(
        stage_id=stage_id,
        repairability_status=status,
        repairability_reason=reason,
        reference_usage_status=ref_status,
        map_support_status=support,
        level1_error_class=level1,
        level2_error_subtype=level2,
        region_length=length,
    )


def counter_text(counter: Counter[str]) -> str:
    return ";".join(f"{key}:{value}" for key, value in counter.most_common() if key)


def summarize_regions(region_rows: Sequence[Mapping[str, object]]) -> RegionSummary:
    legacy_error_counts: Counter[str] = Counter()
    actionability_counts: Counter[str] = Counter()
    signal_counts: Counter[str] = Counter()
    repairability_counts: Counter[str] = Counter()
    reference_counts: Counter[str] = Counter()
    map_support_counts: Counter[str] = Counter()
    stage_counts: Counter[int] = Counter()

    max_len = 0
    max_severity = 0.0
    total_residues = 0
    for row in region_rows:
        legacy_error_counts[clean(row.get("dominant_error_type", "")) or "unknown"] += 1
        actionability_counts[clean(row.get("candidate_actionability", "")) or "unknown"] += 1
        signal_counts[clean(row.get("dominant_signal_source", "")) or "unknown"] += 1
        length = safe_int(row.get("region_length", row.get("residue_count", "")))
        max_len = max(max_len, length)
        total_residues += safe_int(row.get("residue_count", length))
        max_severity = max(max_severity, safe_float(row.get("region_severity_score", ""), 0.0))
        decision = classify_region_repairability(row)
        stage_counts[decision.stage_id] += 1
        repairability_counts[decision.repairability_status] += 1
        reference_counts[decision.reference_usage_status] += 1
        map_support_counts[decision.map_support_status] += 1

    action_ready = (
        repairability_counts["REPAIRABLE_MAP_SUPPORTED"]
        + repairability_counts["REPAIRABLE_WITH_REFERENCE_SUPPORT"]
        + repairability_counts["REPAIRABLE_LOW_CONFIDENCE_REFERENCE_GUIDED"]
        + repairability_counts["REPAIRABLE_MAP_FIRST_PREFLIGHT_REQUIRED"]
    )
    return RegionSummary(
        region_count=len(region_rows),
        max_region_length=max_len,
        total_region_residues=total_residues,
        max_region_severity_score=max_severity,
        dominant_error_type_counts=counter_text(legacy_error_counts),
        candidate_actionability_counts=counter_text(actionability_counts),
        dominant_signal_source_counts=counter_text(signal_counts),
        stage1_region_count=stage_counts[1],
        stage2_region_count=stage_counts[2],
        stage3_region_count=stage_counts[3],
        stage4_region_count=stage_counts[4],
        repairable_map_supported_region_count=repairability_counts["REPAIRABLE_MAP_SUPPORTED"],
        repairable_low_confidence_reference_region_count=repairability_counts["REPAIRABLE_LOW_CONFIDENCE_REFERENCE_GUIDED"],
        repairable_map_first_region_count=repairability_counts["REPAIRABLE_MAP_SUPPORTED"],
        data_limited_region_count=repairability_counts["NOT_REPAIRABLE_WEAK_DENSITY"],
        selector_audit_region_count=repairability_counts["AUDIT_REQUIRED"],
        action_ready_region_count=action_ready,
        region_repairability_counts=counter_text(repairability_counts),
        region_reference_usage_counts=counter_text(reference_counts),
        region_map_support_counts=counter_text(map_support_counts),
    )


def rule_stage0_decision(
    mode_row: Mapping[str, object],
    metric_row: Mapping[str, object],
    region_summary: RegionSummary,
    reference_row: Mapping[str, object] | None = None,
) -> Stage0Decision:
    missing_inputs = runtime_missing_inputs(mode_row)
    reference_policy, reference_reasons = reference_usage_policy(mode_row, reference_row)
    if missing_inputs or qc_incomplete(metric_row):
        reasons = []
        if missing_inputs:
            reasons.append("missing_or_invalid_runtime_inputs:" + ",".join(missing_inputs))
        if qc_incomplete(metric_row):
            reasons.append("qscore_or_fscq_incomplete_or_unreliable")
        return Stage0Decision(
            stage0_rule_route_class=ROUTE_INPUT_OR_QC_INCOMPLETE,
            stage0_route_class=ROUTE_INPUT_OR_QC_INCOMPLETE,
            pass_to_repair=False,
            current_stage=0,
            confidence=0.95,
            major_reasons=reasons + reference_reasons,
            required_next_evidence=["fix_inputs_or_recompute_qscore_fscq"],
            reference_scope_action_policy=reference_policy,
            rationale="Required runtime inputs or core QC are incomplete; local repair routing is unsafe.",
        )

    q = safe_float(metric_row.get("mean_q_score", ""), 0.0)
    f = safe_float(metric_row.get("mean_fsc_q", ""), 0.0)
    chain_breaks = safe_int(metric_row.get("chain_break_count", ""))
    geometry_count = safe_int(metric_row.get("geometry_outlier_count", ""))
    clash_count = safe_int(metric_row.get("clash_count", ""))
    severe_count = safe_int(metric_row.get("severe_error_residue_count", ""))
    pred_residues = max(1, safe_int(metric_row.get("pred_residue_count", "")))
    severe_fraction = severe_count / pred_residues

    if region_summary.region_count == 0:
        if q >= 0.55 and f >= 0.20 and chain_breaks == 0 and severe_fraction < 0.05:
            return Stage0Decision(
                stage0_rule_route_class=ROUTE_NO_ACTION,
                stage0_route_class=ROUTE_NO_ACTION,
                pass_to_repair=False,
                current_stage=0,
                confidence=0.80,
                major_reasons=["no_released_region", "good_sample_qc"] + reference_reasons,
                required_next_evidence=["none"],
                reference_scope_action_policy=reference_policy,
                rationale="No released local repair region and sample-level QC is acceptable.",
            )
        return Stage0Decision(
            stage0_rule_route_class=ROUTE_SELECTOR_AUDIT,
            stage0_route_class=ROUTE_SELECTOR_AUDIT,
            pass_to_repair=False,
            current_stage=0,
            confidence=0.70,
            major_reasons=["no_released_region_but_qc_not_clearly_good"] + reference_reasons,
            required_next_evidence=["selector_audit_or_region_detection"],
            reference_scope_action_policy=reference_policy,
            rationale="No region was released, but sample-level QC does not justify no-action.",
        )

    if region_summary.data_limited_region_count >= max(1, int(0.75 * region_summary.region_count)) and q < 0.45 and f < 0.08:
        return Stage0Decision(
            stage0_rule_route_class=ROUTE_DATA_LIMITED,
            stage0_route_class=ROUTE_DATA_LIMITED,
            pass_to_repair=False,
            current_stage=4,
            confidence=0.75,
            major_reasons=["regions_dominated_by_weak_density_or_data_limited_signal"] + reference_reasons,
            required_next_evidence=["local_map_halfmap_review"],
            reference_scope_action_policy=reference_policy,
            rationale="Most detected regions are data-limited; forced coordinate repair is unsafe.",
        )

    if q < 0.18 and f < 0.02 and severe_fraction > 0.70 and region_summary.region_count > 50 and region_summary.max_region_length > 80:
        return Stage0Decision(
            stage0_rule_route_class=ROUTE_GLOBAL_RECOVERY,
            stage0_route_class=ROUTE_GLOBAL_RECOVERY,
            pass_to_repair=False,
            current_stage=0,
            confidence=0.72,
            major_reasons=["very_low_map_support", "widespread_severe_regions"] + reference_reasons,
            required_next_evidence=["global_fit_or_rebuild_review"],
            reference_scope_action_policy=reference_policy,
            rationale="Errors are too widespread for local staged repair to be the first move.",
        )

    if region_summary.action_ready_region_count == 0:
        return Stage0Decision(
            stage0_rule_route_class=ROUTE_SELECTOR_AUDIT,
            stage0_route_class=ROUTE_SELECTOR_AUDIT,
            pass_to_repair=False,
            current_stage=0,
            confidence=0.67,
            major_reasons=["detected_regions_but_none_action_ready"] + reference_reasons,
            required_next_evidence=["repairability_gate_or_selector_audit"],
            reference_scope_action_policy=reference_policy,
            rationale="Regions were detected, but current map/reference evidence does not release a coordinate-changing action.",
        )

    if region_summary.stage1_region_count > 0 or chain_breaks > 0 or region_summary.max_region_length >= 25:
        return Stage0Decision(
            stage0_rule_route_class=ROUTE_STAGE1,
            stage0_route_class=ROUTE_STAGE1,
            pass_to_repair=True,
            current_stage=1,
            confidence=0.86,
            major_reasons=[
                f"stage1_regions={region_summary.stage1_region_count}",
                f"chain_breaks={chain_breaks}",
                f"max_region_length={region_summary.max_region_length}",
            ]
            + reference_reasons,
            required_next_evidence=["connectivity_fragment_register_preflight"],
            reference_scope_action_policy=reference_policy,
            rationale="Upstream connectivity/gap/register/fragment blockers should be handled before lower-stage cleanup.",
        )

    if region_summary.stage2_region_count > 0 or geometry_count > 0:
        return Stage0Decision(
            stage0_rule_route_class=ROUTE_STAGE2,
            stage0_route_class=ROUTE_STAGE2,
            pass_to_repair=True,
            current_stage=2,
            confidence=0.82,
            major_reasons=[
                f"stage2_regions={region_summary.stage2_region_count}",
                f"geometry_outliers={geometry_count}",
                f"max_severity={region_summary.max_region_severity_score:.3f}",
            ]
            + reference_reasons,
            required_next_evidence=["backbone_local_pose_qc"],
            reference_scope_action_policy=reference_policy,
            rationale="No dominant upstream blocker; backbone/local-pose repair is the next appropriate stage.",
        )

    if region_summary.stage3_region_count > 0 or clash_count > 0:
        return Stage0Decision(
            stage0_rule_route_class=ROUTE_STAGE3,
            stage0_route_class=ROUTE_STAGE3,
            pass_to_repair=True,
            current_stage=3,
            confidence=0.78,
            major_reasons=[f"stage3_regions={region_summary.stage3_region_count}", f"clashes={clash_count}"] + reference_reasons,
            required_next_evidence=["sidechain_clash_local_density_qc"],
            reference_scope_action_policy=reference_policy,
            rationale="Detected defects are local-detail dominated.",
        )

    return Stage0Decision(
        stage0_rule_route_class=ROUTE_SELECTOR_AUDIT,
        stage0_route_class=ROUTE_SELECTOR_AUDIT,
        pass_to_repair=False,
        current_stage=0,
        confidence=0.60,
        major_reasons=["released_regions_do_not_map_cleanly_to_stage_policy"] + reference_reasons,
        required_next_evidence=["selector_and_error_type_audit"],
        reference_scope_action_policy=reference_policy,
        rationale="Regions exist but current evidence does not support a confident stage route.",
    )


def current_stage_for_route(route: str) -> int:
    route = canonical_route(route)
    if route == ROUTE_STAGE1:
        return 1
    if route == ROUTE_STAGE2:
        return 2
    if route == ROUTE_STAGE3:
        return 3
    if route == ROUTE_DATA_LIMITED:
        return 4
    return 0


def confidence_for_model_route(model_route: str, rule_decision: Stage0Decision) -> float:
    if model_route == rule_decision.stage0_rule_route_class:
        return max(rule_decision.confidence, 0.86)
    if model_route in REPAIR_ROUTES and rule_decision.stage0_rule_route_class in REPAIR_ROUTES:
        return 0.82
    return 0.72


def finalize_with_model_routes(
    rule_decision: Stage0Decision,
    region_summary: RegionSummary,
    prediction_row: Mapping[str, object] | None = None,
) -> Stage0Decision:
    prediction_row = prediction_row or {}
    gnn_route = canonical_route(first(prediction_row, ["gnn_route_label", "stage0_gnn_route_label", "gnn_predicted_route_label"], ""))
    rl_route = canonical_route(first(prediction_row, ["rl_q_route_label", "stage0_rl_route_label", "q_policy_route_label"], ""))
    preferred = rl_route or gnn_route

    if rule_decision.stage0_rule_route_class in HARD_STOP_ROUTES:
        return Stage0Decision(
            **{
                **asdict(rule_decision),
                "stage0_gnn_route_class": gnn_route,
                "stage0_rl_route_class": rl_route,
                "stage0_model_route_block_reason": "hard_safety_gate_kept_rule_route",
                "stage0_safety_gate_status": "hard_safety_gate",
            }
        )

    if preferred not in CANONICAL_ROUTES:
        return Stage0Decision(
            **{
                **asdict(rule_decision),
                "stage0_gnn_route_class": gnn_route,
                "stage0_rl_route_class": rl_route,
                "stage0_model_route_block_reason": "no_valid_model_route_available",
                "stage0_safety_gate_status": "rule_fallback",
            }
        )

    if preferred in REPAIR_ROUTES and region_summary.action_ready_region_count == 0:
        return Stage0Decision(
            stage0_rule_route_class=rule_decision.stage0_rule_route_class,
            stage0_route_class=ROUTE_SELECTOR_AUDIT,
            pass_to_repair=False,
            current_stage=0,
            confidence=0.70,
            major_reasons=rule_decision.major_reasons + ["model_requested_repair_but_no_action_ready_region"],
            required_next_evidence=["selector_repairability_audit_before_repair"],
            reference_scope_action_policy=rule_decision.reference_scope_action_policy,
            rationale="Model requested a repair route, but independent repairability gate found no action-ready region.",
            stage0_decision_source="safety_gate",
            stage0_gnn_route_class=gnn_route,
            stage0_rl_route_class=rl_route,
            stage0_model_route_block_reason="repair_route_blocked_no_action_ready_region",
            stage0_safety_gate_status="independent_qc_gate",
        )

    source = "gnn_rl_q_policy" if rl_route else "gnn_route_head"
    return Stage0Decision(
        stage0_rule_route_class=rule_decision.stage0_rule_route_class,
        stage0_route_class=preferred,
        pass_to_repair=preferred in REPAIR_ROUTES,
        current_stage=current_stage_for_route(preferred),
        confidence=confidence_for_model_route(preferred, rule_decision),
        major_reasons=rule_decision.major_reasons + [f"model_route={preferred}"],
        required_next_evidence=rule_decision.required_next_evidence,
        reference_scope_action_policy=rule_decision.reference_scope_action_policy,
        rationale="Final Stage0 route uses model recommendation within hard safety and independent repairability gates.",
        stage0_decision_source=source,
        stage0_gnn_route_class=gnn_route,
        stage0_rl_route_class=rl_route,
        stage0_model_route_block_reason="",
        stage0_safety_gate_status="model_route_within_safety_gate",
    )


def prediction_lookup_key(row: Mapping[str, object]) -> tuple[str, str]:
    return clean(row.get("sample_id", "")), clean(row.get("init_mode", ""))


def lookup_by_sample_mode(rows: Iterable[Mapping[str, object]]) -> Dict[tuple[str, str], Mapping[str, object]]:
    return {prediction_lookup_key(row): row for row in rows}

