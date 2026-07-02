#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys
from typing import Iterable, Mapping, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cryoforge_agent.pre_action_qc_gate import classify_pre_action_qc_gate_dict
from cryoforge_agent.qc_gate import QC_GATE_POLICY
from cryoforge_agent.stage_policy import action_maturity


KEY_COLS = ("sample_id", "init_mode", "region_id")
PANEL_VERSION = "qc_gate_first_stage1_v5p0_gapfill_v2b_20260608"
ACTION_REGISTRY_VERSION = "action_registry_v5_0_gapfill_v2b_stage1_20260608"

POSITIVE_LABELS = {
    "map_supported_positive",
    "low_density_reference_guided_positive",
    "low_density_backbone_only_positive",
    "connectivity_or_candidate_improved_but_map_limited",
}

REPAIRABLE_LABELS = set(QC_GATE_POLICY["formal_effectiveness_labels"]) | set(QC_GATE_POLICY["low_confidence_effectiveness_labels"]) | {
    "backend_or_action_not_ready",
    "low_density_reference_guided_candidate_not_executed",
    "low_density_backbone_only_candidate_not_executed",
    "manual_review_map_supported_conflict",
}

NON_ACTIONABLE_LABELS = {
    "data_limited_not_actionable",
    "attempted_on_data_limited_region",
    "manual_review_data_limited_conflict",
    "low_density_sidechain_not_actionable_trim_or_polyala",
}

REFERENCE_MAP_FIRST_REROUTE_LABELS = {
    "reference_guided_blocked_map_first_reroute",
    "reference_unusable_or_map_conflict_non_actionable",
}

ROUTE_ACTIONS = (
    "FRAGMENT_GRAPH_BUILD",
    "FRAGMENT_STITCH_PREFLIGHT",
    "GAP_BOUNDARY_ANCHOR_SCAN",
)

NEW_REPAIR_ACTIONS = (
    "FALSE_LINK_SPLIT_ONLY",
    "SPLIT_THEN_LOCAL_STITCH",
    "DELETE_WRONG_TRACE_AND_REBUILD_FROM_ANCHORS",
    "GAPFILL_V2B_CONNECTIVITY_REPAIR",
    "LOCAL_BACKBONE_STITCH",
    "SHORT_GAP_POLYALA_BUILD",
)

REFERENCE_REBUILD_ACTIONS = (
    "MISSING_FRAGMENT_BUILD",
    "ANCHOR_TO_ANCHOR_BACKBONE_REBUILD",
)

PLANNED_REFERENCE_ACTIONS = (
    "AF_RESTRAINTED_LOCAL_RSR",
)
REFERENCE_GUIDED_ACTIONS = set(QC_GATE_POLICY["reference_guided_actions"])


def read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [
            {str(k).strip(): "" if v is None else str(v).strip() for k, v in row.items() if k is not None}
            for row in csv.DictReader(handle, delimiter="\t")
        ]


def write_tsv(path: Path, rows: Sequence[Mapping[str, object]], columns: Sequence[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if columns is None:
        columns = union_columns(rows)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(columns), delimiter="\t", extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in columns})


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def union_columns(rows: Iterable[Mapping[str, object]]) -> list[str]:
    seen: set[str] = set()
    cols: list[str] = []
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                cols.append(key)
    return cols


def key(row: Mapping[str, str]) -> tuple[str, str, str]:
    return tuple(row.get(col, "") for col in KEY_COLS)  # type: ignore[return-value]


def truthy(row: Mapping[str, str], col: str) -> bool:
    return str(row.get(col, "")).strip().lower() in {"1", "true", "yes", "y"}


def clean(value: object) -> str:
    return str(value or "").strip()


def safe_int(value: object, default: int = 0) -> int:
    try:
        return int(float(clean(value)))
    except Exception:
        return default


def choose_base_row(rows: Sequence[Mapping[str, str]]) -> dict[str, str]:
    def score(row: Mapping[str, str]) -> int:
        preferred = [
            "pre_action_combined_map_support_class",
            "coordinate_repair_modelable_flag",
            "af_map_compatibility_class",
            "reference_adaptation_status",
            "reference_target_ca_pairs",
            "level1_expert_error_class",
            "level2_machine_error_subtype",
            "region_length",
            "sample_id",
            "init_mode",
            "region_id",
        ]
        return sum(1 for col in preferred if clean(row.get(col, "")))

    return dict(max(rows, key=score))


def region_summary(rows: Sequence[Mapping[str, str]]) -> dict[str, object]:
    base = choose_base_row(rows)
    labels = Counter(clean(row.get("qc_gate_label", "")) for row in rows)
    actions = Counter(clean(row.get("action_name", "")) for row in rows)
    has_positive = any(clean(row.get("qc_gate_label", "")) in POSITIVE_LABELS or truthy(row, "qc_gate_positive_signal_flag") for row in rows)
    has_formal_denominator = any(truthy(row, "qc_gate_effectiveness_denominator_flag") for row in rows)
    has_low_conf_denominator = any(truthy(row, "qc_gate_low_confidence_effectiveness_flag") for row in rows)
    has_true_regression = any(truthy(row, "qc_gate_true_regression_flag") for row in rows)
    has_repairable = any(clean(row.get("qc_gate_label", "")) in REPAIRABLE_LABELS for row in rows)
    has_reference_map_first_reroute = any(
        clean(row.get("qc_gate_label", "")) in REFERENCE_MAP_FIRST_REROUTE_LABELS for row in rows
    )
    all_non_actionable = bool(rows) and all(clean(row.get("qc_gate_label", "")) in NON_ACTIONABLE_LABELS for row in rows if clean(row.get("qc_gate_label", "")))
    support_labels = Counter(clean(row.get("qc_gate_map_support_class", "")) or clean(row.get("pre_action_combined_map_support_class", "")) for row in rows)
    inferred_level1, inferred_level2, inferred_reason = infer_stage1_region_class(base, labels, actions)
    if not clean(base.get("level1_expert_error_class", "")):
        base["level1_expert_error_class"] = inferred_level1
    if not clean(base.get("level2_machine_error_subtype", "")):
        base["level2_machine_error_subtype"] = inferred_level2

    base.update(
        {
            "region_qc_gate_labels": ";".join(f"{k}:{v}" for k, v in sorted(labels.items()) if k),
            "region_action_counts_seen": ";".join(f"{k}:{v}" for k, v in sorted(actions.items()) if k),
            "region_map_support_seen": ";".join(f"{k}:{v}" for k, v in sorted(support_labels.items()) if k),
            "region_has_positive_signal": "1" if has_positive else "0",
            "region_has_formal_effectiveness_denominator": "1" if has_formal_denominator else "0",
            "region_has_low_confidence_denominator": "1" if has_low_conf_denominator else "0",
            "region_has_true_regression": "1" if has_true_regression else "0",
            "region_is_repairable_by_qc_gate": "1" if has_repairable and not all_non_actionable else "0",
            "region_requires_map_first_reroute": "1" if has_reference_map_first_reroute else "0",
            "region_all_rows_non_actionable": "1" if all_non_actionable else "0",
            "region_class_inference_reason": inferred_reason,
        }
    )
    return base


def infer_stage1_region_class(
    row: Mapping[str, object],
    labels: Counter[str],
    actions: Counter[str],
) -> tuple[str, str, str]:
    level1 = clean(row.get("level1_expert_error_class", ""))
    level2 = clean(row.get("level2_machine_error_subtype", ""))
    if level1 and level2:
        return level1, level2, "provided_by_input"

    dominant = clean(row.get("dominant_error_type", ""))
    length = safe_int(row.get("region_length") or row.get("residue_count"), 0)
    gap_count = safe_int(row.get("gap_count", 0), 0)
    notes = " ".join(
        clean(row.get(col, ""))
        for col in (
            "notes",
            "primary_supporting_metrics",
            "dominant_signal_source",
            "region_qc_gate_labels",
        )
    ).lower()

    saw_break = (
        actions.get("FALSE_LINK_SPLIT_ONLY", 0) > 0
        or actions.get("SPLIT_THEN_LOCAL_STITCH", 0) > 0
        or actions.get("BREAK_BAD_LINK", 0) > 0
    )
    saw_rebuild = actions.get("MISSING_FRAGMENT_BUILD", 0) > 0 or actions.get("ANCHOR_TO_ANCHOR_BACKBONE_REBUILD", 0) > 0
    if gap_count > 0 and 1 <= length <= 8:
        return "MISSING_OR_UNBUILT_FRAGMENT", "short_gap_missing_fragment_like", "inferred_from_short_gap_count"
    if saw_break or gap_count > 0 or "gap=" in notes or "false" in notes and "link" in notes:
        return "BROKEN_BACKBONE_CONNECTIVITY", "false_link_excess_like", "inferred_from_split_first_or_gap_signal"
    if saw_rebuild:
        return "MISSING_OR_UNBUILT_FRAGMENT", "missing_fragment_or_unbuilt_density_like", "inferred_from_missing_fragment_rebuild_action_seen"
    if dominant == "backbone_tracing_like":
        if length >= 25:
            return "GLOBAL_FIT_GOOD_LOCAL_FRAGMENTATION", "fragmented_local_segment_like", "inferred_from_long_backbone_tracing_region"
        if 1 <= length <= 12:
            return "BROKEN_BACKBONE_CONNECTIVITY", "false_link_excess_like", "inferred_short_stage1_backbone_tracing_candidate"
        return "GLOBAL_FIT_GOOD_LOCAL_FRAGMENTATION", "fragmented_local_segment_like", "inferred_fallback_backbone_tracing_fragmentation"
    return level1 or "MIXED_OR_REGION_TOO_COARSE", level2 or "mixed_split_first", "fallback_missing_stage1_class"


def action_family_for_region(row: Mapping[str, object]) -> list[dict[str, str]]:
    level2 = clean(row.get("level2_machine_error_subtype", ""))
    level1 = clean(row.get("level1_expert_error_class", ""))
    length = safe_int(row.get("region_length") or row.get("residue_count"), 0)
    has_positive = clean(row.get("region_has_positive_signal", "")) == "1"
    out: list[dict[str, str]] = []

    def add(
        action: str,
        reason: str,
        status: str = "qc_gate_candidate",
        *,
        execution_role: str = "independent_candidate",
        parent_action: str = "",
        chain_order: int = 1,
        followup_policy: str = "",
    ) -> None:
        out.append(
            {
                "action_name": action,
                "candidate_reason": reason,
                "dryrun_status": status,
                "action_execution_role": execution_role,
                "parent_action_name": parent_action,
                "followup_after_action": parent_action,
                "followup_action_name": "",
                "default_followup_role": "",
                "action_chain_order": str(int(chain_order)),
                "action_chain_policy": followup_policy,
                "action_chain_id": "",
            }
        )

    for route_action in ROUTE_ACTIONS:
        add(route_action, "QC-Gate-first route/preflight before coordinate repair", "route_preflight")

    if has_positive:
        return out

    false_link = level2 in {"false_peptide_connectivity_like", "false_link_excess_like"} or level1 == "BROKEN_BACKBONE_CONNECTIVITY"
    short_gap = safe_int(row.get("gap_count", 0), 0) > 0 and 1 <= length <= 8
    missing_or_fragment = short_gap or level2 in {
        "fragmented_local_segment_like",
        "fragment_gap_like",
        "short_gap_missing_fragment_like",
        "missing_fragment_like",
        "missing_fragment_build_like",
        "missing_fragment_or_unbuilt_density_like",
        "weak_density_chainbreak_rebuild_like",
    } or level1 in {"MISSING_OR_UNBUILT_FRAGMENT", "GLOBAL_FIT_GOOD_LOCAL_FRAGMENTATION"}

    if false_link and 1 <= length <= 12:
        add(
            "FALSE_LINK_SPLIT_ONLY",
            "split impossible peptide/domain link without forced reconnect; preserve uncertain gap for later anchored repair",
            "ready_for_materialization",
            execution_role="primary_stage1_split_first_connectivity_edit",
            chain_order=1,
        )
        add(
            "SPLIT_THEN_LOCAL_STITCH",
            "split first, then stitch only if local anchors and map path remain admissible",
            "ready_for_materialization",
            execution_role="stage1_split_first_composite_repair",
            chain_order=2,
            followup_policy="candidate may stitch only after split and local anchor/map preflight; otherwise keep split-only or route Stage4",
        )
        add(
            "DELETE_WRONG_TRACE_AND_REBUILD_FROM_ANCHORS",
            "delete suspect trace and rebuild from anchors only for map-supported or short/modelable windows",
            "experimental_coordinate_repair",
            execution_role="stage1_anchor_rebuild_candidate",
            chain_order=3,
        )

    if missing_or_fragment and 1 <= length <= 12:
        add(
            "GAPFILL_V2B_CONNECTIVITY_REPAIR",
            "Stage1 v2 default gap/connectivity action: sequential targeted gap fill with sequence-aware insertion, optional reference-guided/low-confidence bridge, backbone-only RSR, strict gap QC, and unresolved-mask output",
            "ready_for_materialization",
            execution_role="primary_stage1_gapfill_v2b_connectivity_repair",
            chain_order=1,
            followup_policy="execute before Stage2; accept high/low-confidence connectivity gain, emit unresolved masks for long/data-limited gaps",
        )
        add(
            "SHORT_GAP_POLYALA_BUILD",
            "legacy fallback for older benchmark compatibility; Stage1 v2 should prefer GAPFILL_V2B_CONNECTIVITY_REPAIR",
            "legacy_fallback_not_default",
            execution_role="legacy_stage1_short_gap_fill",
            chain_order=4,
            followup_policy="do not use as default in Stage1 v2 unless v2b backend is unavailable",
        )
        add(
            "LOCAL_BACKBONE_STITCH",
            "legacy conservative local anchor stitch retained for ablation/fallback; Stage1 v2 default is GAPFILL_V2B_CONNECTIVITY_REPAIR",
            "legacy_fallback_not_default",
            execution_role="legacy_stage1_short_gap_stitch_candidate",
            chain_order=5,
            followup_policy="only use for ablation or backend fallback",
        )
        add(
            "BACKBONE_ONLY_RSR",
            "optional micro-regularizer only after an accepted stitch/split candidate; not a default Stage1 repair",
            "planned_backend_not_submit_ready",
            execution_role="optional_stage1_micro_regularizer",
        )
        for action in REFERENCE_REBUILD_ACTIONS:
            add(action, "reference-guided rebuild only if reference is locally map-compatible", "experimental_coordinate_repair")
        for action in PLANNED_REFERENCE_ACTIONS:
            add(action, "planned reference-restraint local RSR; keep out of full submission until backend is verified", "planned_backend_not_submit_ready")

    if level2 == "mixed_split_first" or length > 12:
        add("SPLIT_REGION", "coarse/mixed region must be split before coordinate repair", "route_preflight")

    return out


def build_panels(rows: Sequence[Mapping[str, str]]) -> tuple[list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    grouped: dict[tuple[str, str, str], list[Mapping[str, str]]] = defaultdict(list)
    for row in rows:
        grouped[key(row)].append(row)

    summaries = [region_summary(group) for group in grouped.values()]
    allowed_current_rows: list[dict[str, object]] = []
    next_rows: list[dict[str, object]] = []

    for row in rows:
        action = clean(row.get("action_name", ""))
        decision = classify_pre_action_qc_gate_dict(row, action)
        merged = dict(row)
        merged.update(decision)
        if decision["pre_action_qc_gate_allowed_flag"] == "1":
            allowed_current_rows.append(merged)

    for summary in summaries:
        if (
            clean(summary.get("region_is_repairable_by_qc_gate", "")) != "1"
            and clean(summary.get("region_requires_map_first_reroute", "")) != "1"
        ):
            continue
        chain_base = "|".join(str(summary.get(col, "")) for col in KEY_COLS)
        for action_record in action_family_for_region(summary):
            action = action_record["action_name"]
            status = action_record["dryrun_status"]
            candidate = dict(summary)
            candidate.update(
                {
                    "action_name": action,
                    "candidate_reason": action_record["candidate_reason"],
                    "dryrun_status": status,
                    "exhaustive_panel_version": PANEL_VERSION,
                    "action_registry_version": ACTION_REGISTRY_VERSION,
                    "action_maturity": action_maturity(action),
                    "stage1_coordinate_commit_policy": "pre_action_qc_gate_then_post_action_qc_accept_or_rollback",
                    "source_label": "qc_gate_first_stage1_v4p5_split_first_next_panel",
                }
            )
            candidate.update(
                {
                    key: (f"{chain_base}|{action}|stage1_split_first_v4p5" if key == "action_chain_id" and action_record.get(key, "") == "" else value)
                    for key, value in action_record.items()
                    if key != "action_name"
                }
            )
            candidate.update(classify_pre_action_qc_gate_dict(candidate, action))
            reference_guided_blocked = (
                action in REFERENCE_GUIDED_ACTIONS
                and candidate["pre_action_qc_gate_allowed_flag"] != "1"
            )
            if status == "legacy_fallback_not_default":
                continue
            if (
                candidate["pre_action_qc_gate_allowed_flag"] == "1"
                or status == "route_preflight"
                or (status == "planned_backend_not_submit_ready" and not reference_guided_blocked)
            ):
                next_rows.append(candidate)

    return summaries, allowed_current_rows, next_rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a QC-Gate-first Stage1 action panel from enriched action-QC rows.")
    parser.add_argument("--input-qc-gate-tsv", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--prefix", default="stage1_qc_gate_first_v4p5_split_first")
    args = parser.parse_args()

    input_path = Path(args.input_qc_gate_tsv)
    output_dir = Path(args.output_dir)
    rows = read_tsv(input_path)
    summaries, allowed_current_rows, next_rows = build_panels(rows)

    summary_path = output_dir / f"{args.prefix}.summary.json"
    region_path = output_dir / f"{args.prefix}.repairable_region_summary.tsv"
    current_path = output_dir / f"{args.prefix}.current_actions_allowed_by_pre_gate.tsv"
    next_path = output_dir / f"{args.prefix}.next_stage1_action_panel.tsv"
    submit_ready_path = output_dir / f"{args.prefix}.submit_ready_stage1_action_panel.tsv"
    planned_path = output_dir / f"{args.prefix}.planned_backend_action_panel.tsv"
    submit_ready_rows = [row for row in next_rows if clean(row.get("dryrun_status", "")) != "planned_backend_not_submit_ready"]
    planned_rows = [row for row in next_rows if clean(row.get("dryrun_status", "")) == "planned_backend_not_submit_ready"]

    write_tsv(region_path, summaries)
    write_tsv(current_path, allowed_current_rows)
    write_tsv(next_path, next_rows)
    write_tsv(submit_ready_path, submit_ready_rows)
    write_tsv(planned_path, planned_rows)

    payload = {
        "input_qc_gate_tsv": str(input_path),
        "qc_gate_policy_version": QC_GATE_POLICY["qc_gate_policy_version"],
        "n_input_rows": len(rows),
        "n_regions": len(summaries),
            "n_repairable_regions": sum(1 for row in summaries if clean(row.get("region_is_repairable_by_qc_gate", "")) == "1"),
            "n_reference_blocked_map_first_reroute_regions": sum(
                1 for row in summaries if clean(row.get("region_requires_map_first_reroute", "")) == "1"
            ),
        "n_regions_with_positive_signal": sum(1 for row in summaries if clean(row.get("region_has_positive_signal", "")) == "1"),
        "n_current_action_rows_allowed_by_pre_gate": len(allowed_current_rows),
        "n_next_panel_rows": len(next_rows),
        "n_submit_ready_panel_rows": len(submit_ready_rows),
        "n_planned_backend_panel_rows": len(planned_rows),
        "next_panel_action_counts": dict(Counter(clean(row.get("action_name", "")) for row in next_rows)),
        "next_panel_dryrun_status_counts": dict(Counter(clean(row.get("dryrun_status", "")) for row in next_rows)),
        "pre_action_gate_label_counts_current_rows": dict(Counter(clean(row.get("pre_action_qc_gate_label", "")) for row in allowed_current_rows)),
        "outputs": {
            "region_summary_tsv": str(region_path),
            "current_actions_allowed_tsv": str(current_path),
            "next_stage1_action_panel_tsv": str(next_path),
            "submit_ready_stage1_action_panel_tsv": str(submit_ready_path),
            "planned_backend_action_panel_tsv": str(planned_path),
            "summary_json": str(summary_path),
        },
    }
    write_json(summary_path, payload)
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


