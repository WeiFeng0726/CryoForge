#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys
from typing import Iterable, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cryoforge_agent.stage1_resolution import (  # noqa: E402
    POSITIVE_STATUSES,
    READY_STATUSES,
    classify_stage1_resolution_dict,
)

RAW_DEPLOYABLE_POSITIVE_OUTCOMES = {"improved", "partial_improved", "map_only_improved"}

NO_MORE_STAGE1_SPACE_NEXT_ACTIONS = {
    "manual_audit_before_training",
    "manual_review_or_stage4_uncertainty_management",
    "route_to_stage4_keep_uncertain_trim_or_manual_review",
    "tune_backbone_only_rsr_or_skip_followup_for_subtype",
}

STAGE1_REROUTE_NEXT_ACTIONS = {
    "reroute_to_split_region_fragment_graph_or_anchor_check",
    "implement_or_fix_candidate_generation_backend",
    "inspect_subtype_and_add_targeted_action_or_gate",
    "reroute_to_map_first_break_backbone_or_anchor_scan",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Add Stage1 resolution/release labels to a QC-Gate action table and "
            "summarize row, region, and sample-mode readiness."
        )
    )
    parser.add_argument("--input", required=True, help="Fused Stage1 action-QC TSV.")
    parser.add_argument("--output-dir", required=True, help="Directory for labeled TSV and reports.")
    parser.add_argument("--prefix", default="stage1_resolution")
    return parser.parse_args()


def read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [
            {str(k).strip(): "" if v is None else str(v).strip() for k, v in row.items() if k is not None}
            for row in csv.DictReader(handle, delimiter="\t")
        ]


def write_tsv(path: Path, rows: list[Mapping[str, object]]) -> None:
    columns: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for column in row:
            if column not in seen:
                seen.add(column)
                columns.append(column)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, delimiter="\t", extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in columns})


def key_sample(row: Mapping[str, str]) -> tuple[str, str]:
    return row.get("sample_id", ""), row.get("init_mode", "")


def key_region(row: Mapping[str, str]) -> tuple[str, str, str]:
    return row.get("sample_id", ""), row.get("init_mode", ""), row.get("region_id", "") or row.get("region_key", "")


def rate(num: int, den: int) -> float:
    return 0.0 if den == 0 else num / den


def is_effectiveness_denominator(row: Mapping[str, str]) -> bool:
    """Return the fixed denominator used for Stage1 exhaustive effectiveness.

    This preserves the fused-table convention: rows whose old benchmark label is
    `exclude_not_executed` are not counted as executed/evaluable action rows.
    QC-Gate still records why they were excluded.
    """

    return row.get("training_label", "") != "exclude_not_executed"


def is_raw_deployable_positive(row: Mapping[str, str]) -> bool:
    return row.get("deployable_outcome", "") in RAW_DEPLOYABLE_POSITIVE_OUTCOMES


STATUS_PRIORITY = {
    "STAGE1_RESOLVED_READY_FOR_STAGE2": 0,
    "STAGE1_LOW_CONFIDENCE_RESOLVED_READY_FOR_STAGE2": 1,
    "STAGE1_PARTIAL_RESOLVED_MASK_REMAINDER": 2,
    "STAGE1_IMPROVED_BUT_NOT_READY": 3,
    "STAGE1_REVIEW_REQUIRED": 4,
    "STAGE1_UNRESOLVED_KEEP_OR_REVIEW": 5,
    "STAGE1_NO_CLEAR_CHANGE_RETRY_OR_REVIEW": 6,
    "STAGE1_DATA_LIMITED_DO_NOT_FORCE": 7,
    "STAGE1_REFERENCE_GUIDED_BLOCKED_MAP_FIRST_REROUTE": 8,
    "STAGE1_BACKEND_NOT_READY": 9,
    "STAGE1_STATUS_UNKNOWN_AUDIT": 10,
}


def best_row(rows: Iterable[Mapping[str, str]]) -> Mapping[str, str]:
    return min(rows, key=lambda row: STATUS_PRIORITY.get(row.get("stage1_resolution_status", ""), 99))


def region_gap_class(rows: list[Mapping[str, str]]) -> tuple[str, str, str]:
    """Classify no-positive Stage1 regions into actionable development buckets."""

    statuses = {row.get("stage1_resolution_status", "") for row in rows}
    audit_buckets = {row.get("audit_primary_bucket", "") for row in rows if row.get("audit_primary_bucket", "")}
    qc_labels = {row.get("qc_gate_label", "") for row in rows}
    subtypes = {row.get("audit_subtype", "") for row in rows if row.get("audit_subtype", "")}

    if "region_boundary_issue" in audit_buckets:
        return (
            "region_boundary_issue",
            "reroute_to_split_region_fragment_graph_or_anchor_check",
            "at least one executed regression audit row indicates wrong local window, downstream split, or neighbor damage",
        )
    if "action_parameter_issue" in audit_buckets:
        return (
            "action_parameter_issue",
            "tune_backbone_only_rsr_or_skip_followup_for_subtype",
            "audit indicates the region may be repairable but follow-up parameters/backend behavior need tuning",
        )
    if statuses <= {"STAGE1_BACKEND_NOT_READY"} or "backend_or_action_not_ready" in qc_labels:
        return (
            "backend_not_ready",
            "implement_or_fix_candidate_generation_backend",
            "candidate backend did not produce evaluable coordinates",
        )
    if "STAGE1_DATA_LIMITED_DO_NOT_FORCE" in statuses or "attempted_on_data_limited_region" in qc_labels:
        return (
            "stage4_data_limited",
            "route_to_stage4_keep_uncertain_trim_or_manual_review",
            "full/half-map support or unique density path is insufficient for forced repair",
        )
    if "STAGE1_REFERENCE_GUIDED_BLOCKED_MAP_FIRST_REROUTE" in statuses:
        return (
            "reference_guided_blocked_map_first",
            "reroute_to_map_first_break_backbone_or_anchor_scan",
            "reference cannot guide this local repair; try map-first connectivity/backbone/anchor-scan route before calling the region non-actionable",
        )
    if "stage4_or_manual_review" in audit_buckets:
        return (
            "manual_or_stage4_review",
            "manual_review_or_stage4_uncertainty_management",
            "audit bucket routes this region away from automatic coordinate repair",
        )
    if subtypes:
        return (
            "subtype_specific_gap",
            "inspect_subtype_and_add_targeted_action_or_gate",
            "remaining subtype(s): " + ",".join(sorted(subtypes)),
        )
    return (
        "unclassified_no_positive",
        "manual_audit_before_training",
        "no positive action and no specific audit bucket was available",
    )


def region_stage2_release_policy(region_row: Mapping[str, object]) -> tuple[str, str, str, str]:
    """Return relaxed Stage2 release fields for a region.

    Region-level release remains conservative: only fully ready regions are
    unmasked. Partial Stage1 improvements can advance with a mask. Regions with
    no remaining automatic Stage1 action are not called solved, but they also do
    not necessarily block the whole sample-mode from Stage2 work elsewhere.
    """

    if str(region_row.get("region_ready_for_stage2_flag", "")) == "1":
        return (
            "STRICT_REGION_READY_FOR_STAGE2",
            "1",
            "unmasked",
            "Stage1 blocker cleared enough for Stage2/3 on this region",
        )

    status = str(region_row.get("region_stage1_best_status", ""))
    if status == "STAGE1_PARTIAL_RESOLVED_MASK_REMAINDER":
        return (
            "PARTIAL_REGION_RELEASE_WITH_STAGE1_MASK",
            "1",
            "mask_remainder",
            "Stage1 produced a useful partial edit; unresolved span remains masked",
        )

    next_action = str(region_row.get("region_no_positive_recommended_next_action", ""))
    if next_action in NO_MORE_STAGE1_SPACE_NEXT_ACTIONS:
        return (
            "REGION_NO_MORE_STAGE1_SPACE_RELEASE_WITH_CAUTION",
            "1",
            "cautious_or_independent_stage2_only",
            "No concrete automatic Stage1 reroute remains; Stage2 may probe its own error classes without treating Stage1 as solved",
        )

    if next_action in STAGE1_REROUTE_NEXT_ACTIONS:
        return (
            "HOLD_FOR_STAGE1_REROUTE",
            "0",
            "blocked",
            "Concrete Stage1 reroute or backend fix remains before lower-stage repair",
        )

    if status == "STAGE1_REFERENCE_GUIDED_BLOCKED_MAP_FIRST_REROUTE":
        return (
            "HOLD_FOR_STAGE1_MAP_FIRST_REROUTE",
            "0",
            "blocked",
            "Reference-guided action is blocked, but the region should be rerouted to map-first Stage1 repairability checks",
        )

    if status in {"STAGE1_DATA_LIMITED_DO_NOT_FORCE", "STAGE1_REVIEW_REQUIRED"}:
        return (
            "REGION_EXIT_STAGE1_TO_STAGE4_OR_REVIEW",
            "0",
            "stage4_or_review",
            "Region should not be forced through Stage1; handle as Stage4/review while allowing independent regions to proceed",
        )

    return (
        "HOLD_FOR_STAGE1_MASK_OR_REVIEW",
        "0",
        "blocked_or_masked",
        "Stage1 unresolved and no relaxed release rule applies",
    )


def sample_stage2_release_policy(region_rows: list[Mapping[str, object]]) -> tuple[str, str, str]:
    """Return relaxed Stage2 release fields for a sample-mode."""

    denom = [row for row in region_rows if int(row["effectiveness_denominator_rows"]) > 0]
    if not denom:
        return ("NO_STAGE1_ACTIONABLE_REGION", "0", "No Stage1-actionable region in this sample-mode")
    strict = [row for row in denom if row.get("region_stage2_release_policy") == "STRICT_REGION_READY_FOR_STAGE2"]
    if strict:
        return ("STRICT_READY_RELEASE", "1", "At least one Stage1 region is ready for Stage2")
    partial = [row for row in denom if row.get("region_stage2_release_policy") == "PARTIAL_REGION_RELEASE_WITH_STAGE1_MASK"]
    if partial:
        return (
            "RELAXED_RELEASE_WITH_STAGE1_MASK",
            "1",
            "Accepted Stage1 partial improvement exists; release sample with unresolved masks",
        )
    hold = [
        row
        for row in denom
        if row.get("region_stage2_release_policy")
        in {"HOLD_FOR_STAGE1_REROUTE", "HOLD_FOR_STAGE1_MAP_FIRST_REROUTE", "HOLD_FOR_STAGE1_MASK_OR_REVIEW"}
    ]
    no_more = [
        row
        for row in denom
        if row.get("region_stage2_release_policy")
        in {"REGION_NO_MORE_STAGE1_SPACE_RELEASE_WITH_CAUTION", "REGION_EXIT_STAGE1_TO_STAGE4_OR_REVIEW"}
    ]
    if no_more and not hold:
        return (
            "RELAXED_RELEASE_NO_MORE_STAGE1_SPACE",
            "1",
            "No concrete automatic Stage1 reroute remains; release sample with caution",
        )
    return (
        "HOLD_FOR_STAGE1_REROUTE_OR_REVIEW",
        "0",
        "At least one actionable Stage1 region still has a concrete reroute/review blocker",
    )


def aggregate_rows(rows: list[dict[str, str]]) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    by_region: dict[tuple[str, str, str], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        by_region[key_region(row)].append(row)

    region_rows: list[dict[str, object]] = []
    for (sample_id, init_mode, region_id), group in sorted(by_region.items()):
        denom_group = [row for row in group if is_effectiveness_denominator(row)]
        raw_positive_group = [row for row in denom_group if is_raw_deployable_positive(row)]
        positive_group = [row for row in denom_group if row.get("stage1_resolution_status", "") in POSITIVE_STATUSES]
        ready_group = [row for row in denom_group if row.get("stage1_resolution_status", "") in READY_STATUSES]
        best = best_row(denom_group or group)
        gap_class = gap_next = gap_reason = ""
        if denom_group and not raw_positive_group:
            gap_class, gap_next, gap_reason = region_gap_class(denom_group)
        region_row = {
                "sample_id": sample_id,
                "init_mode": init_mode,
                "region_id": region_id,
                "action_rows": len(group),
                "effectiveness_denominator_rows": len(denom_group),
                "raw_deployable_positive_action_rows": len(raw_positive_group),
                "positive_action_rows": len(positive_group),
                "ready_action_rows": len(ready_group),
                "region_has_raw_deployable_positive": "1" if raw_positive_group else "0",
                "region_has_positive_stage1_signal": "1" if positive_group else "0",
                "region_ready_for_stage2_flag": "1" if ready_group else "0",
                "region_requires_stage1_mask_flag": "1"
                if any(row.get("stage1_mask_unresolved_region_flag", "") == "1" for row in denom_group)
                else "0",
                "region_stage1_best_status": best.get("stage1_resolution_status", ""),
                "region_stage1_best_decision": best.get("stage1_resolution_decision", ""),
                "region_stage1_best_action": best.get("action_name", ""),
                "region_no_positive_gap_class": gap_class,
                "region_no_positive_recommended_next_action": gap_next,
                "region_no_positive_gap_reason": gap_reason,
            }
        release_policy, release_flag, release_scope, release_reason = region_stage2_release_policy(region_row)
        region_row.update(
            {
                "region_stage2_release_policy": release_policy,
                "region_stage2_release_flag": release_flag,
                "region_stage2_release_scope": release_scope,
                "region_stage2_release_reason": release_reason,
            }
        )
        region_rows.append(region_row)

    by_sample: dict[tuple[str, str], list[dict[str, object]]] = defaultdict(list)
    for row in region_rows:
        by_sample[(str(row["sample_id"]), str(row["init_mode"]))].append(row)
    sample_rows: list[dict[str, object]] = []
    for (sample_id, init_mode), group in sorted(by_sample.items()):
        denom = [row for row in group if int(row["effectiveness_denominator_rows"]) > 0]
        raw_positive = [row for row in denom if row["region_has_raw_deployable_positive"] == "1"]
        positive = [row for row in denom if row["region_has_positive_stage1_signal"] == "1"]
        ready = [row for row in denom if row["region_ready_for_stage2_flag"] == "1"]
        no_positive = [row for row in denom if row["region_has_raw_deployable_positive"] != "1"]
        sample_release_policy, sample_release_flag, sample_release_reason = sample_stage2_release_policy(group)
        sample_rows.append(
            {
                "sample_id": sample_id,
                "init_mode": init_mode,
                "regions": len(group),
                "effectiveness_regions": len(denom),
                "raw_deployable_positive_regions": len(raw_positive),
                "positive_regions": len(positive),
                "ready_regions": len(ready),
                "no_positive_regions": len(no_positive),
                "sample_has_raw_deployable_positive_flag": "1" if raw_positive else "0",
                "sample_has_stage1_positive_flag": "1" if positive else "0",
                "sample_has_stage1_ready_region_flag": "1" if ready else "0",
                "sample_all_effectiveness_regions_raw_positive_flag": "1" if denom and len(raw_positive) == len(denom) else "0",
                "sample_all_effectiveness_regions_positive_flag": "1" if denom and len(positive) == len(denom) else "0",
                "sample_all_effectiveness_regions_ready_flag": "1" if denom and len(ready) == len(denom) else "0",
                "sample_stage2_release_policy": sample_release_policy,
                "sample_stage2_release_flag": sample_release_flag,
                "sample_stage2_release_reason": sample_release_reason,
            }
        )
    return region_rows, sample_rows


def make_summary(rows: list[dict[str, str]], region_rows: list[dict[str, object]], sample_rows: list[dict[str, object]], input_path: str) -> dict[str, object]:
    denom_rows = [row for row in rows if is_effectiveness_denominator(row)]
    raw_positive_rows = [row for row in denom_rows if is_raw_deployable_positive(row)]
    positive_rows = [row for row in denom_rows if row.get("stage1_resolution_status", "") in POSITIVE_STATUSES]
    ready_rows = [row for row in denom_rows if row.get("stage1_resolution_status", "") in READY_STATUSES]
    denom_regions = [row for row in region_rows if int(row["effectiveness_denominator_rows"]) > 0]
    raw_positive_regions = [row for row in denom_regions if row["region_has_raw_deployable_positive"] == "1"]
    positive_regions = [row for row in denom_regions if row["region_has_positive_stage1_signal"] == "1"]
    ready_regions = [row for row in denom_regions if row["region_ready_for_stage2_flag"] == "1"]
    raw_no_positive_regions = [row for row in denom_regions if row["region_has_raw_deployable_positive"] != "1"]
    not_ready_regions = [row for row in denom_regions if row["region_ready_for_stage2_flag"] != "1"]
    denom_samples = [row for row in sample_rows if int(row["effectiveness_regions"]) > 0]
    raw_positive_samples = [row for row in denom_samples if row["sample_has_raw_deployable_positive_flag"] == "1"]
    positive_samples = [row for row in denom_samples if row["sample_has_stage1_positive_flag"] == "1"]
    ready_samples = [row for row in denom_samples if row["sample_has_stage1_ready_region_flag"] == "1"]
    relaxed_release_regions = [row for row in denom_regions if row.get("region_stage2_release_flag") == "1"]
    relaxed_release_samples = [row for row in denom_samples if row.get("sample_stage2_release_flag") == "1"]
    high_confidence_regions = [
        row for row in denom_regions if row.get("region_stage1_best_status") == "STAGE1_RESOLVED_READY_FOR_STAGE2"
    ]
    low_confidence_regions = [
        row for row in denom_regions if row.get("region_stage1_best_status") == "STAGE1_LOW_CONFIDENCE_RESOLVED_READY_FOR_STAGE2"
    ]
    partial_regions = [
        row for row in denom_regions if row.get("region_stage1_best_status") == "STAGE1_PARTIAL_RESOLVED_MASK_REMAINDER"
    ]
    non_action_ready_regions = [row for row in region_rows if int(row["effectiveness_denominator_rows"]) == 0]

    return {
        "input": input_path,
        "rows": {
            "total": len(rows),
            "effectiveness_denominator": len(denom_rows),
            "raw_deployable_positive": len(raw_positive_rows),
            "positive_signal": len(positive_rows),
            "ready_for_stage2": len(ready_rows),
            "raw_deployable_positive_rate": rate(len(raw_positive_rows), len(denom_rows)),
            "positive_signal_rate": rate(len(positive_rows), len(denom_rows)),
            "ready_for_stage2_rate": rate(len(ready_rows), len(denom_rows)),
        },
        "regions": {
            "total": len(region_rows),
            "effectiveness_denominator": len(denom_regions),
            "raw_deployable_positive": len(raw_positive_regions),
            "positive_signal": len(positive_regions),
            "ready_for_stage2": len(ready_regions),
            "relaxed_release_to_stage2": len(relaxed_release_regions),
            "high_confidence_improve": len(high_confidence_regions),
            "low_confidence_improve": len(low_confidence_regions),
            "partial_or_masked_improve": len(partial_regions),
            "non_action_ready": len(non_action_ready_regions),
            "raw_no_positive": len(raw_no_positive_regions),
            "not_ready_for_stage2": len(not_ready_regions),
            "raw_deployable_positive_rate": rate(len(raw_positive_regions), len(denom_regions)),
            "positive_signal_rate": rate(len(positive_regions), len(denom_regions)),
            "ready_for_stage2_rate": rate(len(ready_regions), len(denom_regions)),
            "relaxed_release_to_stage2_rate": rate(len(relaxed_release_regions), len(denom_regions)),
            "raw_no_positive_rate": rate(len(raw_no_positive_regions), len(denom_regions)),
            "not_ready_for_stage2_rate": rate(len(not_ready_regions), len(denom_regions)),
        },
        "sample_modes": {
            "total": len(sample_rows),
            "effectiveness_denominator": len(denom_samples),
            "raw_deployable_positive": len(raw_positive_samples),
            "positive_signal": len(positive_samples),
            "ready_for_stage2": len(ready_samples),
            "relaxed_release_to_stage2": len(relaxed_release_samples),
            "raw_deployable_positive_rate": rate(len(raw_positive_samples), len(denom_samples)),
            "positive_signal_rate": rate(len(positive_samples), len(denom_samples)),
            "ready_for_stage2_rate": rate(len(ready_samples), len(denom_samples)),
            "relaxed_release_to_stage2_rate": rate(len(relaxed_release_samples), len(denom_samples)),
        },
        "stage1_resolution_status_counts": dict(Counter(row.get("stage1_resolution_status", "") for row in rows)),
        "region_best_status_counts": dict(Counter(str(row.get("region_stage1_best_status", "")) for row in region_rows)),
        "region_non_action_ready_reason_counts": dict(
            Counter(str(row.get("region_stage1_best_status", "")) for row in non_action_ready_regions)
        ),
        "region_stage2_release_policy_counts": dict(Counter(str(row.get("region_stage2_release_policy", "")) for row in denom_regions)),
        "sample_stage2_release_policy_counts": dict(Counter(str(row.get("sample_stage2_release_policy", "")) for row in denom_samples)),
        "raw_no_positive_gap_class_counts": dict(Counter(str(row.get("region_no_positive_gap_class", "")) for row in raw_no_positive_regions)),
        "no_positive_recommended_next_action_counts": dict(
            Counter(str(row.get("region_no_positive_recommended_next_action", "")) for row in raw_no_positive_regions)
        ),
        "action_status_counts": {
            f"{action}|{status}": count
            for (action, status), count in Counter((row.get("action_name", ""), row.get("stage1_resolution_status", "")) for row in rows).items()
        },
    }


def pct(value: float) -> str:
    return f"{value * 100:.2f}%"


def make_markdown(summary: Mapping[str, object]) -> str:
    rows = summary["rows"]
    regions = summary["regions"]
    samples = summary["sample_modes"]
    lines = [
        "# Stage1 Resolution Summary",
        "",
        "## Fixed Denominator",
        "",
        "Rows with `training_label == exclude_not_executed` are excluded from the effectiveness denominator.",
        "This keeps the Stage1 fused-exhaustive denominator identical to the prior report while adding resolved/ready labels.",
        "",
        "## Row Level",
        "",
        f"- raw deployable positive: `{rows['raw_deployable_positive']} / {rows['effectiveness_denominator']} = {pct(rows['raw_deployable_positive_rate'])}`",
        f"- QC-Gate accepted Stage1 positive signal: `{rows['positive_signal']} / {rows['effectiveness_denominator']} = {pct(rows['positive_signal_rate'])}`",
        f"- ready for Stage2/3: `{rows['ready_for_stage2']} / {rows['effectiveness_denominator']} = {pct(rows['ready_for_stage2_rate'])}`",
        "",
        "## Region Level",
        "",
        f"- raw deployable positive: `{regions['raw_deployable_positive']} / {regions['effectiveness_denominator']} = {pct(regions['raw_deployable_positive_rate'])}`",
        f"- QC-Gate accepted Stage1 positive signal: `{regions['positive_signal']} / {regions['effectiveness_denominator']} = {pct(regions['positive_signal_rate'])}`",
        f"- ready for Stage2/3: `{regions['ready_for_stage2']} / {regions['effectiveness_denominator']} = {pct(regions['ready_for_stage2_rate'])}`",
        f"- relaxed release to Stage2/3: `{regions['relaxed_release_to_stage2']} / {regions['effectiveness_denominator']} = {pct(regions['relaxed_release_to_stage2_rate'])}`",
        f"- high-confidence improves: `{regions['high_confidence_improve']}`",
        f"- low-confidence improves: `{regions['low_confidence_improve']}`",
        f"- partial/masked improves: `{regions['partial_or_masked_improve']}`",
        f"- non-action-ready regions: `{regions['non_action_ready']}`",
        f"- actionable but no raw positive action: `{regions['raw_no_positive']} / {regions['effectiveness_denominator']} = {pct(regions['raw_no_positive_rate'])}`",
        f"- not ready for Stage2/3 yet: `{regions['not_ready_for_stage2']} / {regions['effectiveness_denominator']} = {pct(regions['not_ready_for_stage2_rate'])}`",
        "",
        "## Sample-Mode Level",
        "",
        f"- at least one raw deployable positive: `{samples['raw_deployable_positive']} / {samples['effectiveness_denominator']} = {pct(samples['raw_deployable_positive_rate'])}`",
        f"- at least one QC-Gate accepted Stage1 positive: `{samples['positive_signal']} / {samples['effectiveness_denominator']} = {pct(samples['positive_signal_rate'])}`",
        f"- at least one ready-for-Stage2/3 region: `{samples['ready_for_stage2']} / {samples['effectiveness_denominator']} = {pct(samples['ready_for_stage2_rate'])}`",
        f"- relaxed release to Stage2/3: `{samples['relaxed_release_to_stage2']} / {samples['effectiveness_denominator']} = {pct(samples['relaxed_release_to_stage2_rate'])}`",
        "",
        "## No-Positive Region Gap Classes",
        "",
        "| gap class | regions |",
        "|---|---:|",
    ]
    for key, value in summary["raw_no_positive_gap_class_counts"].items():
        lines.append(f"| {key or 'none'} | {value} |")
    lines.extend(["", "## Non-Action-Ready Region Reasons", "", "| reason | regions |", "|---|---:|"])
    for key, value in summary["region_non_action_ready_reason_counts"].items():
        lines.append(f"| {key or 'none'} | {value} |")
    lines.extend(["", "## Region Stage2 Release Policies", "", "| policy | regions |", "|---|---:|"])
    for key, value in summary["region_stage2_release_policy_counts"].items():
        lines.append(f"| {key or 'none'} | {value} |")
    lines.extend(["", "## Sample Stage2 Release Policies", "", "| policy | sample-modes |", "|---|---:|"])
    for key, value in summary["sample_stage2_release_policy_counts"].items():
        lines.append(f"| {key or 'none'} | {value} |")
    lines.extend(["", "## Status Counts", "", "| status | rows |", "|---|---:|"])
    for key, value in summary["stage1_resolution_status_counts"].items():
        lines.append(f"| {key} | {value} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    args = parse_args()
    input_path = Path(args.input)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    rows = read_tsv(input_path)
    labeled: list[dict[str, str]] = []
    for row in rows:
        out = dict(row)
        out.update(classify_stage1_resolution_dict(row))
        labeled.append(out)

    region_rows, sample_rows = aggregate_rows(labeled)
    summary = make_summary(labeled, region_rows, sample_rows, str(input_path))

    labeled_tsv = output_dir / f"{args.prefix}.action_qc.tsv"
    region_tsv = output_dir / f"{args.prefix}.region_summary.tsv"
    sample_tsv = output_dir / f"{args.prefix}.sample_mode_summary.tsv"
    no_positive_tsv = output_dir / f"{args.prefix}.no_positive_regions.tsv"
    summary_json = output_dir / f"{args.prefix}.summary.json"
    report_md = output_dir / f"{args.prefix}.md"

    write_tsv(labeled_tsv, labeled)
    write_tsv(region_tsv, region_rows)
    write_tsv(sample_tsv, sample_rows)
    write_tsv(no_positive_tsv, [row for row in region_rows if row.get("region_no_positive_gap_class", "")])
    summary_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    report_md.write_text(make_markdown(summary), encoding="utf-8")

    print(
        json.dumps(
            {
                "labeled_tsv": str(labeled_tsv),
                "region_tsv": str(region_tsv),
                "sample_tsv": str(sample_tsv),
                "no_positive_tsv": str(no_positive_tsv),
                "summary_json": str(summary_json),
                "report_md": str(report_md),
                **summary,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


