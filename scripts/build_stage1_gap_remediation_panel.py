#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys
from typing import Mapping, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cryoforge_agent.stage1_resolution import READY_STATUSES  # noqa: E402


RAW_DEPLOYABLE_POSITIVE_OUTCOMES = {"improved", "partial_improved", "map_only_improved"}
REPAIR_ACTIONS = {
    "FALSE_LINK_SPLIT_ONLY",
    "SPLIT_THEN_LOCAL_STITCH",
    "DELETE_WRONG_TRACE_AND_REBUILD_FROM_ANCHORS",
    "REF_GUIDED_GAP_BRIDGE_LOWCONF",
    "MISSING_FRAGMENT_BUILD",
    "ANCHOR_TO_ANCHOR_BACKBONE_REBUILD",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Build targeted remediation panels for Stage1 raw no-positive regions, "
            "especially region-boundary and unclassified no-positive gaps."
        )
    )
    parser.add_argument("--action-qc", required=True, help="Stage1 resolution-labeled action-QC TSV.")
    parser.add_argument("--region-summary", required=True, help="Stage1 region summary TSV.")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--prefix", default="stage1_gap_remediation")
    parser.add_argument("--source-label", default="stage1_gap_remediation_v1")
    return parser.parse_args()


def read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [
            {str(k).strip(): "" if v is None else str(v).strip() for k, v in row.items() if k is not None}
            for row in csv.DictReader(handle, delimiter="\t")
        ]


def write_tsv(path: Path, rows: Sequence[Mapping[str, object]]) -> None:
    columns: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for column in row:
            if column not in seen:
                seen.add(column)
                columns.append(column)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, delimiter="\t", extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in columns})


def key_region(row: Mapping[str, str]) -> tuple[str, str, str]:
    return row.get("sample_id", ""), row.get("init_mode", ""), row.get("region_id", "") or row.get("region_key", "")


def raw_positive(row: Mapping[str, str]) -> bool:
    return row.get("deployable_outcome", "") in RAW_DEPLOYABLE_POSITIVE_OUTCOMES


def effectiveness_row(row: Mapping[str, str]) -> bool:
    return row.get("training_label", "") != "exclude_not_executed"


def first_nonempty(rows: Sequence[Mapping[str, str]], keys: Sequence[str]) -> str:
    for key in keys:
        for row in rows:
            value = str(row.get(key, "") or "").strip()
            if value:
                return value
    return ""


def parse_float(value: str, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def add_panel_row(
    out: list[dict[str, object]],
    region: Mapping[str, str],
    rows: Sequence[Mapping[str, str]],
    *,
    action_name: str,
    remediation_class: str,
    rationale: str,
    priority: int,
    submit_group: str,
    expected_output: str,
    source_label: str,
) -> None:
    out.append(
        {
            "source_label": source_label,
            "sample_id": region.get("sample_id", ""),
            "init_mode": region.get("init_mode", ""),
            "region_id": region.get("region_id", ""),
            "action_name": action_name,
            "remediation_class": remediation_class,
            "remediation_priority": priority,
            "submit_group": submit_group,
            "expected_output": expected_output,
            "rationale": rationale,
            "source_best_action": region.get("region_stage1_best_action", ""),
            "source_best_status": region.get("region_stage1_best_status", ""),
            "source_gap_class": region.get("region_no_positive_gap_class", ""),
            "source_recommended_next_action": region.get("region_no_positive_recommended_next_action", ""),
            "dominant_error_type": first_nonempty(rows, ["dominant_error_type"]),
            "region_length": first_nonempty(rows, ["region_length"]),
            "region_severity_score": first_nonempty(rows, ["region_severity_score"]),
            "pre_action_combined_map_support_class": first_nonempty(rows, ["pre_action_combined_map_support_class"]),
            "pre_action_map_signal_status": first_nonempty(rows, ["pre_action_map_signal_status"]),
            "coordinate_repair_modelable_flag": first_nonempty(rows, ["coordinate_repair_modelable_flag"]),
            "af_map_compatibility_class": first_nonempty(rows, ["af_map_compatibility_class"]),
            "reference_adaptation_status": first_nonempty(rows, ["reference_adaptation_status"]),
            "reference_target_coverage": first_nonempty(rows, ["reference_target_coverage"]),
            "reference_target_ca_pairs": first_nonempty(rows, ["reference_target_ca_pairs"]),
        }
    )


def classify_unclassified(region: Mapping[str, str], rows: Sequence[Mapping[str, str]]) -> tuple[str, list[tuple[str, str, int, str, str]]]:
    actions = {row.get("action_name", "") for row in rows}
    statuses = {row.get("stage1_resolution_status", "") for row in rows}
    labels = {row.get("qc_gate_label", "") for row in rows}
    support = first_nonempty(rows, ["pre_action_combined_map_support_class"])
    modelable = first_nonempty(rows, ["coordinate_repair_modelable_flag"]).lower() in {"1", "true", "yes"}
    ref_class = first_nonempty(rows, ["af_map_compatibility_class"])
    reference_status = first_nonempty(rows, ["reference_adaptation_status"])
    reference_coverage = parse_float(first_nonempty(rows, ["reference_target_coverage"]))
    reference_pairs = parse_float(first_nonempty(rows, ["reference_target_ca_pairs"]))
    region_length = parse_float(region.get("region_length", "") or first_nonempty(rows, ["region_length"]), default=999.0)
    reference_trend_ok = reference_status == "ok" and reference_coverage >= 0.3 and reference_pairs >= 3 and region_length <= 12
    map_limited_support = support in {
        "map_support_partial",
        "map_support_unknown",
        "low_half_map_support",
        "half_map_unsupported",
        "full_map_unsupported",
        "full_and_half_map_unsupported",
    }
    reference_hard_blocked = "reference_unusable_or_map_conflict_non_actionable" in labels or (
        ref_class in {"low", "missing", "not_evaluable"} and reference_status != "ok"
    )

    if actions & {"FALSE_LINK_SPLIT_ONLY", "SPLIT_THEN_LOCAL_STITCH", "BREAK_BAD_LINK"} and "STAGE1_REVIEW_REQUIRED" in statuses:
        return (
            "ambiguous_connectivity_window",
            [
                ("SPLIT_REGION", "route_preflight", 1, "split coarse/ambiguous false-link window before another coordinate edit", "child_regions"),
                ("FRAGMENT_GRAPH_BUILD", "route_preflight", 2, "inspect fragment islands and endpoint graph around the unresolved break", "fragment_graph"),
                ("GAP_BOUNDARY_ANCHOR_SCAN", "route_preflight", 3, "rescore anchors and gap boundaries before bridge/rebuild", "gap_anchor_report"),
                ("FALSE_LINK_SPLIT_ONLY", "coordinate_probe", 4, "commit only the split when the existing connection is physically impossible", "split_only_candidate"),
                ("SPLIT_THEN_LOCAL_STITCH", "coordinate_probe", 5, "attempt stitch only after split and anchor/map checks pass", "split_then_stitch_candidate"),
            ],
        )
    if actions & {"MISSING_FRAGMENT_BUILD", "ANCHOR_TO_ANCHOR_BACKBONE_REBUILD"}:
        if reference_trend_ok and map_limited_support and not reference_hard_blocked:
            return (
                "low_density_reference_guided_gap",
                [
                    ("GAP_BOUNDARY_ANCHOR_SCAN", "route_preflight", 1, "verify local anchors and map non-conflict before low-confidence reference-guided bridge", "gap_anchor_report"),
                    ("FRAGMENT_GRAPH_BUILD", "route_preflight", 2, "confirm this is a real local gap/fragment edge before coordinate insertion", "fragment_graph"),
                    ("REF_GUIDED_GAP_BRIDGE_LOWCONF", "coordinate_probe", 3, "AF/reference follows the local init gap trend; insert a low-confidence backbone bridge if post-QC does not worsen map/connectivity", "lowconfidence_reference_bridge_candidate"),
                ],
            )
        if reference_hard_blocked:
            return (
                "reference_blocked_missing_fragment",
                [
                    ("GAP_BOUNDARY_ANCHOR_SCAN", "route_preflight", 1, "map-first anchor scan because reference is unavailable or unsafe", "gap_anchor_report"),
                    ("FRAGMENT_GRAPH_BUILD", "route_preflight", 2, "build fragment graph without trusting reference coordinates", "fragment_graph"),
                    ("SHORT_GAP_POLYALA_BUILD", "coordinate_probe", 3, "only if anchor scan finds a short map-supported gap", "polyala_backbone_candidate"),
                ],
            )
        if support in {"map_supported", "half_map_unsupported", "full_map_unsupported", "full_and_half_map_unsupported"} and modelable:
            return (
                "modelable_missing_fragment_backend_gap",
                [
                    ("GAP_BOUNDARY_ANCHOR_SCAN", "route_preflight", 1, "confirm modelable anchors and local map support before candidate generation", "gap_anchor_report"),
                    ("LOCAL_BACKBONE_STITCH", "coordinate_probe", 2, "try conservative local stitch before heavier missing-fragment insertion", "stitched_backbone_candidate"),
                    ("SHORT_GAP_POLYALA_BUILD", "coordinate_probe", 3, "build short poly-Ala bridge only after anchor/map preflight", "polyala_backbone_candidate"),
                ],
            )
        if reference_status == "ok" and ref_class == "high":
            return (
                "reference_supported_missing_fragment",
                [
                    ("GAP_BOUNDARY_ANCHOR_SCAN", "route_preflight", 1, "verify local anchors and map support before reference-guided bridge", "gap_anchor_report"),
                    ("REF_GUIDED_GAP_BRIDGE_LOWCONF", "coordinate_probe", 2, "conservative low-confidence reference bridge before heavier missing-fragment rebuild", "lowconfidence_reference_bridge_candidate"),
                    ("MISSING_FRAGMENT_BUILD", "coordinate_probe", 3, "rerun with verified local reference/map preflight", "reference_or_backbone_candidate"),
                    ("ANCHOR_TO_ANCHOR_BACKBONE_REBUILD", "coordinate_probe", 4, "alternative bridge if missing-fragment candidate fails", "anchor_bridge_candidate"),
                ],
            )
    return (
        "manual_audit_unclassified",
        [
            ("GAP_BOUNDARY_ANCHOR_SCAN", "route_preflight", 1, "produce concrete gap/anchor evidence before assigning a repair action", "gap_anchor_report"),
            ("SPLIT_REGION", "route_preflight", 2, "split if mixed/coarse region hides multiple smaller defects", "child_regions"),
        ],
    )


def build_panel(
    action_rows: list[dict[str, str]],
    region_rows: list[dict[str, str]],
    *,
    source_label: str,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    by_region: dict[tuple[str, str, str], list[dict[str, str]]] = defaultdict(list)
    for row in action_rows:
        if effectiveness_row(row):
            by_region[key_region(row)].append(row)

    panel: list[dict[str, object]] = []
    no_positive_regions = [
        row
        for row in region_rows
        if row.get("region_has_raw_deployable_positive", "") != "1" and int(row.get("effectiveness_denominator_rows", "0") or 0) > 0
    ]

    for region in no_positive_regions:
        rows = by_region.get(key_region(region), [])
        gap_class = region.get("region_no_positive_gap_class", "")
        if gap_class == "region_boundary_issue":
            for action, group, priority, rationale, expected in [
                ("SPLIT_REGION", "route_preflight", 1, "boundary audit says the current region/window likely damages neighbors or splits the wrong unit", "child_regions"),
                ("FRAGMENT_GRAPH_BUILD", "route_preflight", 2, "build endpoint graph before another coordinate edit", "fragment_graph"),
                ("GAP_BOUNDARY_ANCHOR_SCAN", "route_preflight", 3, "identify safe anchors and bridge length before stitch/rebuild", "gap_anchor_report"),
                ("FALSE_LINK_SPLIT_ONLY", "coordinate_probe", 4, "split-first candidate for impossible connectivity before any RSR/refine", "split_only_candidate"),
                ("SPLIT_THEN_LOCAL_STITCH", "coordinate_probe", 5, "split plus conservative stitch only if anchors and density path support it", "split_then_stitch_candidate"),
            ]:
                add_panel_row(
                    panel,
                    region,
                    rows,
                    action_name=action,
                    remediation_class="region_boundary_issue",
                    rationale=rationale,
                    priority=priority,
                    submit_group=group,
                    expected_output=expected,
                    source_label=source_label,
                )
        elif gap_class == "unclassified_no_positive":
            subtype, recommendations = classify_unclassified(region, rows)
            for action, group, priority, rationale, expected in recommendations:
                add_panel_row(
                    panel,
                    region,
                    rows,
                    action_name=action,
                    remediation_class=subtype,
                    rationale=rationale,
                    priority=priority,
                    submit_group=group,
                    expected_output=expected,
                    source_label=source_label,
                )

    panel.sort(
        key=lambda row: (
            str(row.get("remediation_class", "")),
            int(row.get("remediation_priority", 99)),
            str(row.get("sample_id", "")),
            str(row.get("region_id", "")),
            str(row.get("action_name", "")),
        )
    )
    return no_positive_regions, panel


def make_markdown(summary: Mapping[str, object]) -> str:
    lines = [
        "# Stage1 Gap Remediation Panel",
        "",
        "## Scope",
        "",
        f"- raw no-positive regions: `{summary['raw_no_positive_region_count']}`",
        f"- generated panel rows: `{summary['panel_rows']}`",
        "",
        "## Target Gap Classes",
        "",
        "| gap class | regions |",
        "|---|---:|",
    ]
    for key, value in summary["target_gap_class_counts"].items():
        lines.append(f"| {key} | {value} |")
    lines.extend(["", "## Remediation Classes", "", "| remediation class | panel rows |", "|---|---:|"])
    for key, value in summary["remediation_class_counts"].items():
        lines.append(f"| {key} | {value} |")
    lines.extend(["", "## Actions", "", "| action | rows |", "|---|---:|"])
    for key, value in summary["action_counts"].items():
        lines.append(f"| {key} | {value} |")
    lines.extend(
        [
            "",
            "## Policy",
            "",
            "- Region-boundary issues are rerouted to split/fragment graph/anchor scan before another coordinate edit.",
            "- Unclassified no-positive regions are converted into explicit route probes or conservative coordinate probes.",
            "- Coordinate probes remain gated by map/half-map support and should not be counted as repair success until post-action QC accepts them.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    args = parse_args()
    action_rows = read_tsv(Path(args.action_qc))
    region_rows = read_tsv(Path(args.region_summary))
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    no_positive_regions, panel = build_panel(action_rows, region_rows, source_label=args.source_label)
    target_gap_counts = Counter(row.get("region_no_positive_gap_class", "") for row in no_positive_regions)
    summary = {
        "action_qc": str(Path(args.action_qc)),
        "region_summary": str(Path(args.region_summary)),
        "raw_no_positive_region_count": len(no_positive_regions),
        "target_gap_class_counts": dict(target_gap_counts),
        "panel_rows": len(panel),
        "remediation_class_counts": dict(Counter(str(row.get("remediation_class", "")) for row in panel)),
        "submit_group_counts": dict(Counter(str(row.get("submit_group", "")) for row in panel)),
        "action_counts": dict(Counter(str(row.get("action_name", "")) for row in panel)),
        "ready_statuses": sorted(READY_STATUSES),
    }

    no_positive_tsv = output_dir / f"{args.prefix}.raw_no_positive_regions.tsv"
    panel_tsv = output_dir / f"{args.prefix}.panel.tsv"
    route_panel_tsv = output_dir / f"{args.prefix}.route_preflight_panel.tsv"
    coordinate_panel_tsv = output_dir / f"{args.prefix}.coordinate_probe_panel.tsv"
    summary_json = output_dir / f"{args.prefix}.summary.json"
    report_md = output_dir / f"{args.prefix}.md"

    write_tsv(no_positive_tsv, no_positive_regions)
    write_tsv(panel_tsv, panel)
    write_tsv(route_panel_tsv, [row for row in panel if row.get("submit_group") == "route_preflight"])
    write_tsv(coordinate_panel_tsv, [row for row in panel if row.get("submit_group") == "coordinate_probe"])
    summary_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    report_md.write_text(make_markdown(summary), encoding="utf-8")

    print(
        json.dumps(
            {
                "no_positive_tsv": str(no_positive_tsv),
                "panel_tsv": str(panel_tsv),
                "route_panel_tsv": str(route_panel_tsv),
                "coordinate_panel_tsv": str(coordinate_panel_tsv),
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


