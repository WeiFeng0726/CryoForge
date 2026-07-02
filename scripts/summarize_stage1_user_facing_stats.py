#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable, Mapping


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

POSITIVE_STATUSES = {
    "STAGE1_RESOLVED_READY_FOR_STAGE2",
    "STAGE1_LOW_CONFIDENCE_RESOLVED_READY_FOR_STAGE2",
    "STAGE1_PARTIAL_RESOLVED_MASK_REMAINDER",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a user-facing repairability/improvement/release summary from Stage1 resolution outputs."
    )
    parser.add_argument("--input-dir", required=True, help="Directory from apply_stage1_resolution_status.py.")
    parser.add_argument("--prefix", default="stage1_resolution_v2_relaxed_release")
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


def write_json(path: Path, data: Mapping[str, object]) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def pct(num: int, den: int) -> float:
    return 0.0 if den == 0 else num / den


def fmt_pct(value: float) -> str:
    return f"{value * 100:.2f}%"


def region_key(row: Mapping[str, str]) -> tuple[str, str, str]:
    return row.get("sample_id", ""), row.get("init_mode", ""), row.get("region_id", "")


def is_effectiveness_row(row: Mapping[str, str]) -> bool:
    return row.get("training_label", "") != "exclude_not_executed"


def mode_value(values: Iterable[str]) -> str:
    counts = Counter(value or "unknown" for value in values)
    return counts.most_common(1)[0][0] if counts else "unknown"


def best_row(rows: Iterable[Mapping[str, str]]) -> Mapping[str, str]:
    rows = list(rows)
    if not rows:
        return {}
    return min(rows, key=lambda row: STATUS_PRIORITY.get(row.get("stage1_resolution_status", ""), 99))


def summarize(input_dir: Path, prefix: str) -> dict[str, object]:
    summary_path = input_dir / f"{prefix}.summary.json"
    action_path = input_dir / f"{prefix}.action_qc.tsv"
    region_path = input_dir / f"{prefix}.region_summary.tsv"
    sample_path = input_dir / f"{prefix}.sample_mode_summary.tsv"

    source_summary = json.loads(summary_path.read_text(encoding="utf-8"))
    actions = read_tsv(action_path)
    regions = read_tsv(region_path)
    samples = read_tsv(sample_path)

    actions_by_region: dict[tuple[str, str, str], list[dict[str, str]]] = defaultdict(list)
    for row in actions:
        actions_by_region[region_key(row)].append(row)

    repairable_regions = [row for row in regions if int(row.get("effectiveness_denominator_rows") or 0) > 0]
    non_action_ready_regions = [row for row in regions if int(row.get("effectiveness_denominator_rows") or 0) == 0]
    positive_regions = [row for row in repairable_regions if row.get("region_has_positive_stage1_signal") == "1"]
    high_regions = [
        row for row in repairable_regions if row.get("region_stage1_best_status") == "STAGE1_RESOLVED_READY_FOR_STAGE2"
    ]
    low_regions = [
        row
        for row in repairable_regions
        if row.get("region_stage1_best_status") == "STAGE1_LOW_CONFIDENCE_RESOLVED_READY_FOR_STAGE2"
    ]
    partial_regions = [
        row
        for row in repairable_regions
        if row.get("region_stage1_best_status") == "STAGE1_PARTIAL_RESOLVED_MASK_REMAINDER"
    ]
    no_positive_regions = [
        row for row in repairable_regions if row.get("region_has_raw_deployable_positive", "") != "1"
    ]
    map_first_reroute_regions = [
        row
        for row in regions
        if row.get("region_stage1_best_status") == "STAGE1_REFERENCE_GUIDED_BLOCKED_MAP_FIRST_REROUTE"
    ]
    map_first_reroute_non_action_ready_regions = [
        row for row in map_first_reroute_regions if int(row.get("effectiveness_denominator_rows") or 0) == 0
    ]
    data_limited_non_action_ready_regions = [
        row
        for row in non_action_ready_regions
        if row.get("region_stage1_best_status") == "STAGE1_DATA_LIMITED_DO_NOT_FORCE"
    ]
    forced_repair_blocked_regions = [
        row
        for row in regions
        if row.get("region_stage1_best_status")
        in {
            "STAGE1_DATA_LIMITED_DO_NOT_FORCE",
            "STAGE1_REVIEW_REQUIRED",
        }
    ]
    stage1_repair_or_reroute_regions = {
        (row.get("sample_id", ""), row.get("init_mode", ""), row.get("region_id", ""))
        for row in repairable_regions + map_first_reroute_non_action_ready_regions
    }
    strict_release_regions = [row for row in repairable_regions if row.get("region_ready_for_stage2_flag") == "1"]
    relaxed_release_regions = [row for row in repairable_regions if row.get("region_stage2_release_flag") == "1"]

    actionable_samples = [row for row in samples if int(row.get("effectiveness_regions") or 0) > 0]
    positive_samples = [row for row in actionable_samples if row.get("sample_has_stage1_positive_flag") == "1"]
    strict_release_samples = [
        row for row in actionable_samples if row.get("sample_has_stage1_ready_region_flag") == "1"
    ]
    relaxed_release_samples = [row for row in actionable_samples if row.get("sample_stage2_release_flag") == "1"]

    repairable_error_types: Counter[str] = Counter()
    repairable_best_actions: Counter[str] = Counter()
    repairable_matrix: Counter[tuple[str, str]] = Counter()
    positive_error_types: Counter[str] = Counter()
    positive_best_actions: Counter[str] = Counter()
    positive_matrix: Counter[tuple[str, str]] = Counter()
    reason_by_positive_status: dict[str, Counter[str]] = defaultdict(Counter)
    qc_label_by_positive_status: dict[str, Counter[str]] = defaultdict(Counter)

    for region in repairable_regions:
        group = actions_by_region[region_key(region)]
        denom_group = [row for row in group if is_effectiveness_row(row)]
        dominant_error = mode_value(row.get("dominant_error_type", "") for row in (denom_group or group))
        best_action = region.get("region_stage1_best_action", "") or "unknown"
        best = best_row(denom_group or group)
        status = region.get("region_stage1_best_status", "") or "unknown"

        repairable_error_types[dominant_error] += 1
        repairable_best_actions[best_action] += 1
        repairable_matrix[(dominant_error, best_action)] += 1

        if status in POSITIVE_STATUSES:
            positive_error_types[dominant_error] += 1
            positive_best_actions[best_action] += 1
            positive_matrix[(dominant_error, best_action)] += 1
            reason_by_positive_status[status][
                best.get("stage1_resolution_reason") or best.get("qc_gate_reason") or "unknown"
            ] += 1
            qc_label_by_positive_status[status][best.get("qc_gate_label") or "unknown"] += 1

    denominator_action_rows = [row for row in actions if is_effectiveness_row(row)]
    positive_action_rows = [
        row
        for row in denominator_action_rows
        if row.get("stage1_positive_signal_flag") == "1"
        or row.get("stage1_resolution_status", "") in POSITIVE_STATUSES
    ]
    ready_action_rows = [row for row in denominator_action_rows if row.get("stage1_ready_for_stage2_flag") == "1"]

    output = {
        "input_dir": str(input_dir),
        "definitions": {
            "repairable_action_ready_region": (
                "effectiveness_denominator_rows > 0; the region had at least one evaluable Stage1 "
                "coordinate action under the current QC-Gate/action panel"
            ),
            "non_action_ready_region": (
                "effectiveness_denominator_rows == 0; the region was detected but current policy "
                "filtered it away from automatic Stage1 coordinate repair"
            ),
            "positive_signal_region": "QC-Gate accepted high-confidence, low-confidence, or partial Stage1 improvement",
            "strict_stage2_release": "fully/low-confidence resolved Stage1 region is available",
            "relaxed_stage2_release": (
                "strict release plus partial-with-mask or no-more-Stage1-space release with caution"
            ),
        },
        "regions": {
            "detected_stage1_candidate_regions": len(regions),
            "repairable_action_ready_regions": len(repairable_regions),
            "map_first_reroute_regions": len(map_first_reroute_regions),
            "map_first_reroute_non_action_ready_regions": len(map_first_reroute_non_action_ready_regions),
            "stage1_repair_or_map_first_reroute_regions": len(stage1_repair_or_reroute_regions),
            "non_action_ready_regions": len(non_action_ready_regions),
            "data_limited_non_action_ready_regions": len(data_limited_non_action_ready_regions),
            "forced_repair_blocked_regions": len(forced_repair_blocked_regions),
            "positive_signal_regions": len(positive_regions),
            "high_confidence_improve_regions": len(high_regions),
            "low_confidence_improve_regions": len(low_regions),
            "partial_or_masked_improve_regions": len(partial_regions),
            "action_ready_but_no_raw_positive_regions": len(no_positive_regions),
            "strict_stage2_release_regions": len(strict_release_regions),
            "relaxed_stage2_release_regions": len(relaxed_release_regions),
        },
        "region_rates": {
            "repairable_fraction_of_detected": pct(len(repairable_regions), len(regions)),
            "stage1_repair_or_map_first_reroute_fraction_of_detected": pct(
                len(stage1_repair_or_reroute_regions), len(regions)
            ),
            "map_first_reroute_fraction_of_detected": pct(len(map_first_reroute_regions), len(regions)),
            "non_action_ready_fraction_of_detected": pct(len(non_action_ready_regions), len(regions)),
            "data_limited_non_action_ready_fraction_of_detected": pct(
                len(data_limited_non_action_ready_regions), len(regions)
            ),
            "forced_repair_blocked_fraction_of_detected": pct(len(forced_repair_blocked_regions), len(regions)),
            "positive_signal_rate_among_repairable": pct(len(positive_regions), len(repairable_regions)),
            "high_confidence_rate_among_repairable": pct(len(high_regions), len(repairable_regions)),
            "low_confidence_rate_among_repairable": pct(len(low_regions), len(repairable_regions)),
            "partial_rate_among_repairable": pct(len(partial_regions), len(repairable_regions)),
            "strict_release_rate_among_repairable": pct(len(strict_release_regions), len(repairable_regions)),
            "relaxed_release_rate_among_repairable": pct(len(relaxed_release_regions), len(repairable_regions)),
        },
        "sample_modes": {
            "total_with_stage1_regions": len(samples),
            "stage1_actionable_sample_modes": len(actionable_samples),
            "positive_signal_sample_modes": len(positive_samples),
            "strict_stage2_release_sample_modes": len(strict_release_samples),
            "relaxed_stage2_release_sample_modes": len(relaxed_release_samples),
        },
        "sample_mode_rates": {
            "positive_signal_rate_among_actionable": pct(len(positive_samples), len(actionable_samples)),
            "strict_release_rate_among_actionable": pct(len(strict_release_samples), len(actionable_samples)),
            "relaxed_release_rate_among_actionable": pct(len(relaxed_release_samples), len(actionable_samples)),
        },
        "non_action_ready_reason_counts": dict(
            Counter(row.get("region_stage1_best_status", "") or "unknown" for row in non_action_ready_regions)
        ),
        "forced_repair_blocked_reason_counts": dict(
            Counter(row.get("region_stage1_best_status", "") or "unknown" for row in forced_repair_blocked_regions)
        ),
        "repairable_error_type_counts": dict(repairable_error_types),
        "repairable_best_action_counts": dict(repairable_best_actions),
        "repairable_error_type_best_action_matrix_top": [
            {"error_type": error_type, "best_action": action, "regions": count}
            for (error_type, action), count in repairable_matrix.most_common(30)
        ],
        "positive_error_type_counts": dict(positive_error_types),
        "positive_best_action_counts": dict(positive_best_actions),
        "positive_error_type_best_action_matrix_top": [
            {"error_type": error_type, "best_action": action, "regions": count}
            for (error_type, action), count in positive_matrix.most_common(30)
        ],
        "action_row_denominator_counts": dict(Counter(row.get("action_name", "") for row in denominator_action_rows)),
        "action_row_positive_counts": dict(Counter(row.get("action_name", "") for row in positive_action_rows)),
        "action_row_ready_counts": dict(Counter(row.get("action_name", "") for row in ready_action_rows)),
        "no_positive_gap_class_counts": dict(
            Counter(row.get("region_no_positive_gap_class", "") or "unknown" for row in no_positive_regions)
        ),
        "no_positive_recommended_next_action_counts": dict(
            Counter(row.get("region_no_positive_recommended_next_action", "") or "unknown" for row in no_positive_regions)
        ),
        "region_stage2_release_policy_counts": source_summary.get("region_stage2_release_policy_counts", {}),
        "sample_stage2_release_policy_counts": source_summary.get("sample_stage2_release_policy_counts", {}),
        "best_reason_counts_by_positive_status": {
            status: dict(counter.most_common(10)) for status, counter in reason_by_positive_status.items()
        },
        "best_qc_label_counts_by_positive_status": {
            status: dict(counter.most_common(10)) for status, counter in qc_label_by_positive_status.items()
        },
        "source_summary": source_summary,
    }
    return output


def make_markdown(stats: Mapping[str, object]) -> str:
    regions = stats["regions"]
    region_rates = stats["region_rates"]
    samples = stats["sample_modes"]
    sample_rates = stats["sample_mode_rates"]

    lines = [
        "# Stage1 User-Facing Statistics",
        "",
        f"Input dir: `{stats['input_dir']}`",
        "",
        "## Repairability Funnel",
        "",
        f"- detected Stage1 candidate regions: `{regions['detected_stage1_candidate_regions']}`",
        (
            f"- repairable/action-ready regions: `{regions['repairable_action_ready_regions']} / "
            f"{regions['detected_stage1_candidate_regions']} = "
            f"{fmt_pct(region_rates['repairable_fraction_of_detected'])}`"
        ),
        (
            f"- map-first reroute regions: `{regions['map_first_reroute_regions']} / "
            f"{regions['detected_stage1_candidate_regions']} = "
            f"{fmt_pct(region_rates['map_first_reroute_fraction_of_detected'])}`"
        ),
        (
            f"- repairable or map-first reroute regions: `{regions['stage1_repair_or_map_first_reroute_regions']} / "
            f"{regions['detected_stage1_candidate_regions']} = "
            f"{fmt_pct(region_rates['stage1_repair_or_map_first_reroute_fraction_of_detected'])}`"
        ),
        (
            f"- non-action-ready regions: `{regions['non_action_ready_regions']} / "
            f"{regions['detected_stage1_candidate_regions']} = "
            f"{fmt_pct(region_rates['non_action_ready_fraction_of_detected'])}`"
        ),
        (
            f"- true data-limited non-action-ready regions: `{regions['data_limited_non_action_ready_regions']} / "
            f"{regions['detected_stage1_candidate_regions']} = "
            f"{fmt_pct(region_rates['data_limited_non_action_ready_fraction_of_detected'])}`"
        ),
        (
            f"- forced-repair blocked regions: `{regions['forced_repair_blocked_regions']} / "
            f"{regions['detected_stage1_candidate_regions']} = "
            f"{fmt_pct(region_rates['forced_repair_blocked_fraction_of_detected'])}`"
        ),
        f"- actionable sample-modes: `{samples['stage1_actionable_sample_modes']} / {samples['total_with_stage1_regions']}`",
        "",
        "## Improve",
        "",
        (
            f"- positive Stage1 regions: `{regions['positive_signal_regions']} / "
            f"{regions['repairable_action_ready_regions']} = "
            f"{fmt_pct(region_rates['positive_signal_rate_among_repairable'])}`"
        ),
        f"- high-confidence improve regions: `{regions['high_confidence_improve_regions']}`",
        f"- low-confidence improve regions: `{regions['low_confidence_improve_regions']}`",
        f"- partial/masked improve regions: `{regions['partial_or_masked_improve_regions']}`",
        (
            f"- positive sample-modes: `{samples['positive_signal_sample_modes']} / "
            f"{samples['stage1_actionable_sample_modes']} = "
            f"{fmt_pct(sample_rates['positive_signal_rate_among_actionable'])}`"
        ),
        "",
        "## Stage2 Release",
        "",
        (
            f"- strict released regions: `{regions['strict_stage2_release_regions']} / "
            f"{regions['repairable_action_ready_regions']} = "
            f"{fmt_pct(region_rates['strict_release_rate_among_repairable'])}`"
        ),
        (
            f"- relaxed released regions: `{regions['relaxed_stage2_release_regions']} / "
            f"{regions['repairable_action_ready_regions']} = "
            f"{fmt_pct(region_rates['relaxed_release_rate_among_repairable'])}`"
        ),
        (
            f"- strict released sample-modes: `{samples['strict_stage2_release_sample_modes']} / "
            f"{samples['stage1_actionable_sample_modes']} = "
            f"{fmt_pct(sample_rates['strict_release_rate_among_actionable'])}`"
        ),
        (
            f"- relaxed released sample-modes: `{samples['relaxed_stage2_release_sample_modes']} / "
            f"{samples['stage1_actionable_sample_modes']} = "
            f"{fmt_pct(sample_rates['relaxed_release_rate_among_actionable'])}`"
        ),
        "",
        "## Non-Action-Ready Reasons",
        "",
    ]
    for key, value in stats["non_action_ready_reason_counts"].items():
        lines.append(f"- `{key}`: `{value}`")

    lines.extend(["", "## Repairable Error Types", ""])
    for key, value in stats["repairable_error_type_counts"].items():
        lines.append(f"- `{key}`: `{value}`")

    lines.extend(["", "## Repairable Best Actions", ""])
    for key, value in stats["repairable_best_action_counts"].items():
        lines.append(f"- `{key}`: `{value}`")

    lines.extend(["", "## No-Positive Repairable Gap Classes", ""])
    for key, value in stats["no_positive_gap_class_counts"].items():
        lines.append(f"- `{key}`: `{value}`")

    return "\n".join(lines) + "\n"


def main() -> int:
    args = parse_args()
    input_dir = Path(args.input_dir)
    stats = summarize(input_dir, args.prefix)

    json_path = input_dir / f"{args.prefix}.user_facing_stats.json"
    md_path = input_dir / f"{args.prefix}.user_facing_stats.md"
    write_json(json_path, stats)
    md_path.write_text(make_markdown(stats), encoding="utf-8")

    region_rows = read_tsv(input_dir / f"{args.prefix}.region_summary.tsv")
    sample_rows = read_tsv(input_dir / f"{args.prefix}.sample_mode_summary.tsv")

    detail_paths = {
        "repairable_regions": input_dir / f"{args.prefix}.repairable_regions.tsv",
        "map_first_reroute_regions": input_dir / f"{args.prefix}.map_first_reroute_regions.tsv",
        "forced_repair_blocked_regions": input_dir / f"{args.prefix}.forced_repair_blocked_regions.tsv",
        "non_action_ready_regions": input_dir / f"{args.prefix}.non_action_ready_regions.tsv",
        "strict_stage2_released_regions": input_dir / f"{args.prefix}.strict_stage2_released_regions.tsv",
        "relaxed_stage2_released_regions": input_dir / f"{args.prefix}.relaxed_stage2_released_regions.tsv",
        "strict_stage2_released_sample_modes": input_dir / f"{args.prefix}.strict_stage2_released_sample_modes.tsv",
        "relaxed_stage2_released_sample_modes": input_dir / f"{args.prefix}.relaxed_stage2_released_sample_modes.tsv",
    }
    write_tsv(
        detail_paths["repairable_regions"],
        [row for row in region_rows if int(row.get("effectiveness_denominator_rows") or 0) > 0],
    )
    write_tsv(
        detail_paths["map_first_reroute_regions"],
        [
            row
            for row in region_rows
            if row.get("region_stage1_best_status") == "STAGE1_REFERENCE_GUIDED_BLOCKED_MAP_FIRST_REROUTE"
        ],
    )
    write_tsv(
        detail_paths["forced_repair_blocked_regions"],
        [
            row
            for row in region_rows
            if row.get("region_stage1_best_status") in {"STAGE1_DATA_LIMITED_DO_NOT_FORCE", "STAGE1_REVIEW_REQUIRED"}
        ],
    )
    write_tsv(
        detail_paths["non_action_ready_regions"],
        [row for row in region_rows if int(row.get("effectiveness_denominator_rows") or 0) == 0],
    )
    write_tsv(
        detail_paths["strict_stage2_released_regions"],
        [row for row in region_rows if int(row.get("effectiveness_denominator_rows") or 0) > 0 and row.get("region_ready_for_stage2_flag") == "1"],
    )
    write_tsv(
        detail_paths["relaxed_stage2_released_regions"],
        [row for row in region_rows if int(row.get("effectiveness_denominator_rows") or 0) > 0 and row.get("region_stage2_release_flag") == "1"],
    )
    write_tsv(
        detail_paths["strict_stage2_released_sample_modes"],
        [
            row
            for row in sample_rows
            if int(row.get("effectiveness_regions") or 0) > 0
            and row.get("sample_has_stage1_ready_region_flag") == "1"
        ],
    )
    write_tsv(
        detail_paths["relaxed_stage2_released_sample_modes"],
        [
            row
            for row in sample_rows
            if int(row.get("effectiveness_regions") or 0) > 0 and row.get("sample_stage2_release_flag") == "1"
        ],
    )

    print(
        json.dumps(
            {
                "json": str(json_path),
                "markdown": str(md_path),
                "detail_tables": {key: str(value) for key, value in detail_paths.items()},
                **stats,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


