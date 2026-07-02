#!/usr/bin/env python3
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median
import sys
from typing import Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cryoforge_agent.qc_gate import classify_qc_gate_dict, QC_GATE_POLICY
from cryoforge_agent.reporting import read_tsv, write_json, write_tsv
from cryoforge_agent.stage_policy import REPAIR_ACTIONS, ROUTE_PREFLIGHT_ACTIONS


QC_GATE_COLUMNS = [
    "qc_gate_label",
    "qc_gate_decision",
    "qc_gate_training_label",
    "qc_gate_repairability_status",
    "qc_gate_reason",
    "qc_gate_map_support_class",
    "qc_gate_af_use_policy",
    "qc_gate_effectiveness_denominator_flag",
    "qc_gate_low_confidence_effectiveness_flag",
    "qc_gate_formal_positive_flag",
    "qc_gate_positive_signal_flag",
    "qc_gate_true_regression_flag",
    "qc_gate_actionability_class",
    "qc_gate_policy_version",
]


def sample_mode_key(row: Mapping[str, object]) -> tuple[str, str]:
    return str(row.get("sample_id", "") or ""), str(row.get("init_mode", "") or row.get("mode", "") or "")


def region_key(row: Mapping[str, object]) -> tuple[str, str, str]:
    sample_id, init_mode = sample_mode_key(row)
    return sample_id, init_mode, str(row.get("region_id", "") or row.get("region_key", "") or "")


def safe_rate(num: int, den: int) -> float:
    return 0.0 if den == 0 else num / den


def pct(values: list[int], q: float) -> int | None:
    if not values:
        return None
    xs = sorted(values)
    idx = int(round((len(xs) - 1) * q))
    return xs[idx]


def dist(values: list[int]) -> dict[str, object]:
    return {
        "n": len(values),
        "mean": mean(values) if values else 0,
        "median": median(values) if values else 0,
        "min": min(values) if values else 0,
        "p25": pct(values, 0.25),
        "p75": pct(values, 0.75),
        "p90": pct(values, 0.90),
        "max": max(values) if values else 0,
    }


def bool_flag(row: Mapping[str, object], key: str) -> bool:
    return str(row.get(key, "") or "").strip() in {"1", "true", "True", "yes"}


def summarize(rows: list[dict[str, str]], input_paths: list[str], outcome_column: str) -> tuple[dict[str, object], list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    repair_rows = [r for r in rows if r.get("action_name", "") in REPAIR_ACTIONS]
    route_rows = [r for r in rows if r.get("action_name", "") in ROUTE_PREFLIGHT_ACTIONS]
    formal_rows = [r for r in repair_rows if bool_flag(r, "qc_gate_effectiveness_denominator_flag")]
    low_confidence_rows = [r for r in repair_rows if bool_flag(r, "qc_gate_low_confidence_effectiveness_flag")]
    formal_positive_rows = [r for r in formal_rows if bool_flag(r, "qc_gate_formal_positive_flag")]
    low_confidence_positive_rows = [
        r for r in low_confidence_rows
        if r.get("qc_gate_label", "") in {"low_density_reference_guided_positive", "low_density_backbone_only_positive"}
    ]
    positive_signal_rows = [r for r in repair_rows if bool_flag(r, "qc_gate_positive_signal_flag")]
    true_regression_rows = [r for r in repair_rows if bool_flag(r, "qc_gate_true_regression_flag")]

    by_action: dict[str, Counter] = defaultdict(Counter)
    for row in repair_rows:
        by_action[row.get("action_name", "")][row.get("qc_gate_label", "")] += 1

    sample_rows_map: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    region_rows_map: dict[tuple[str, str, str], list[dict[str, str]]] = defaultdict(list)
    for row in repair_rows:
        sample_rows_map[sample_mode_key(row)].append(row)
        region_rows_map[region_key(row)].append(row)

    def has(rows_: list[dict[str, str]], key: str) -> bool:
        return any(bool_flag(row, key) for row in rows_)

    sample_summary_rows: list[dict[str, object]] = []
    for (sample_id, init_mode), group in sorted(sample_rows_map.items()):
        labels = Counter(r.get("qc_gate_label", "") for r in group)
        regions = {region_key(r) for r in group}
        formal_group = [r for r in group if bool_flag(r, "qc_gate_effectiveness_denominator_flag")]
        low_conf_group = [r for r in group if bool_flag(r, "qc_gate_low_confidence_effectiveness_flag")]
        sample_summary_rows.append(
            {
                "sample_id": sample_id,
                "init_mode": init_mode,
                "repair_action_rows": len(group),
                "stage_region_count": len(regions),
                "formal_effectiveness_rows": len(formal_group),
                "low_confidence_effectiveness_rows": len(low_conf_group),
                "has_formal_positive": "1" if has(group, "qc_gate_formal_positive_flag") else "0",
                "has_positive_signal": "1" if has(group, "qc_gate_positive_signal_flag") else "0",
                "has_true_regression": "1" if has(group, "qc_gate_true_regression_flag") else "0",
                "data_limited_not_actionable_rows": labels.get("data_limited_not_actionable", 0),
                "attempted_on_data_limited_rows": labels.get("attempted_on_data_limited_region", 0),
                "backend_or_action_not_ready_rows": labels.get("backend_or_action_not_ready", 0),
                "map_supported_positive_rows": labels.get("map_supported_positive", 0),
                "low_density_reference_guided_positive_rows": labels.get("low_density_reference_guided_positive", 0),
                "low_density_backbone_only_positive_rows": labels.get("low_density_backbone_only_positive", 0),
                "connectivity_or_candidate_improved_but_map_limited_rows": labels.get("connectivity_or_candidate_improved_but_map_limited", 0),
                "true_action_regression_rows": labels.get("true_action_regression_on_map_supported_region", 0),
            }
        )

    region_summary_rows: list[dict[str, object]] = []
    for (sample_id, init_mode, region_id), group in sorted(region_rows_map.items()):
        labels = Counter(r.get("qc_gate_label", "") for r in group)
        actions = sorted({r.get("action_name", "") for r in group})
        formal_group = [r for r in group if bool_flag(r, "qc_gate_effectiveness_denominator_flag")]
        low_conf_group = [r for r in group if bool_flag(r, "qc_gate_low_confidence_effectiveness_flag")]
        region_summary_rows.append(
            {
                "sample_id": sample_id,
                "init_mode": init_mode,
                "region_id": region_id,
                "repair_action_rows": len(group),
                "action_count": len(actions),
                "actions": ",".join(actions),
                "formal_effectiveness_rows": len(formal_group),
                "low_confidence_effectiveness_rows": len(low_conf_group),
                "has_formal_positive": "1" if has(group, "qc_gate_formal_positive_flag") else "0",
                "has_positive_signal": "1" if has(group, "qc_gate_positive_signal_flag") else "0",
                "has_true_regression": "1" if has(group, "qc_gate_true_regression_flag") else "0",
                "dominant_qc_gate_label": labels.most_common(1)[0][0] if labels else "",
                "data_limited_not_actionable_rows": labels.get("data_limited_not_actionable", 0),
                "attempted_on_data_limited_rows": labels.get("attempted_on_data_limited_region", 0),
                "backend_or_action_not_ready_rows": labels.get("backend_or_action_not_ready", 0),
                "map_supported_positive_rows": labels.get("map_supported_positive", 0),
                "low_density_reference_guided_positive_rows": labels.get("low_density_reference_guided_positive", 0),
                "low_density_backbone_only_positive_rows": labels.get("low_density_backbone_only_positive", 0),
                "connectivity_or_candidate_improved_but_map_limited_rows": labels.get("connectivity_or_candidate_improved_but_map_limited", 0),
                "true_action_regression_rows": labels.get("true_action_regression_on_map_supported_region", 0),
            }
        )

    action_summary_rows: list[dict[str, object]] = []
    for action, labels in sorted(by_action.items()):
        total = sum(labels.values())
        formal_n = sum(
            count for label, count in labels.items()
            if label in QC_GATE_POLICY["formal_effectiveness_labels"]
        )
        positive_n = labels.get("map_supported_positive", 0)
        positive_signal_n = sum(
            count for label, count in labels.items()
            if label in QC_GATE_POLICY["positive_signal_labels"]
        )
        low_confidence_n = sum(
            count for label, count in labels.items()
            if label in QC_GATE_POLICY["low_confidence_effectiveness_labels"]
        )
        low_confidence_positive_n = labels.get("low_density_reference_guided_positive", 0) + labels.get("low_density_backbone_only_positive", 0)
        regression_n = labels.get("true_action_regression_on_map_supported_region", 0)
        action_summary_rows.append(
            {
                "action_name": action,
                "repair_action_rows": total,
                "formal_effectiveness_rows": formal_n,
                "low_confidence_effectiveness_rows": low_confidence_n,
                "map_supported_positive_rows": positive_n,
                "low_confidence_positive_rows": low_confidence_positive_n,
                "positive_signal_rows": positive_signal_n,
                "true_action_regression_rows": regression_n,
                "formal_positive_rate": f"{safe_rate(positive_n, formal_n):.6f}",
                "low_confidence_positive_rate": f"{safe_rate(low_confidence_positive_n, low_confidence_n):.6f}",
                "positive_signal_rate_all_rows": f"{safe_rate(positive_signal_n, total):.6f}",
                "data_limited_not_actionable_rows": labels.get("data_limited_not_actionable", 0),
                "attempted_on_data_limited_rows": labels.get("attempted_on_data_limited_region", 0),
                "backend_or_action_not_ready_rows": labels.get("backend_or_action_not_ready", 0),
            }
        )

    sample_stage_region_counts = [int(r["stage_region_count"]) for r in sample_summary_rows]
    region_action_counts = [int(r["action_count"]) for r in region_summary_rows]

    formal_samples = {sample_mode_key(r) for r in formal_rows}
    formal_positive_samples = {sample_mode_key(r) for r in formal_positive_rows}
    low_confidence_samples = {sample_mode_key(r) for r in low_confidence_rows}
    low_confidence_positive_samples = {sample_mode_key(r) for r in low_confidence_positive_rows}
    positive_signal_samples = {sample_mode_key(r) for r in positive_signal_rows}
    formal_regions = {region_key(r) for r in formal_rows}
    formal_positive_regions = {region_key(r) for r in formal_positive_rows}
    low_confidence_regions = {region_key(r) for r in low_confidence_rows}
    low_confidence_positive_regions = {region_key(r) for r in low_confidence_positive_rows}
    positive_signal_regions = {region_key(r) for r in positive_signal_rows}

    summary = {
        "policy": {
            "qc_gate_policy_version": QC_GATE_POLICY["qc_gate_policy_version"],
            "source_outcome_column": outcome_column or "auto",
            "input_paths": input_paths,
            "denominator": "repair-action rows only; route/preflight reported separately; data-limited and backend-not-ready rows excluded from formal action-effectiveness rates",
            "runtime_principle": QC_GATE_POLICY["principle"],
        },
        "rows": {
            "raw_total": len(rows),
            "repair_action_rows": len(repair_rows),
            "route_preflight_rows": len(route_rows),
            "formal_effectiveness_rows": len(formal_rows),
            "low_confidence_effectiveness_rows": len(low_confidence_rows),
            "formal_positive_rows": len(formal_positive_rows),
            "low_confidence_positive_rows": len(low_confidence_positive_rows),
            "positive_signal_rows": len(positive_signal_rows),
            "true_regression_rows": len(true_regression_rows),
        },
        "rates": {
            "formal_positive_row_rate": safe_rate(len(formal_positive_rows), len(formal_rows)),
            "low_confidence_positive_row_rate": safe_rate(len(low_confidence_positive_rows), len(low_confidence_rows)),
            "positive_signal_row_rate_all_repair_rows": safe_rate(len(positive_signal_rows), len(repair_rows)),
            "true_regression_row_rate_formal": safe_rate(len(true_regression_rows), len(formal_rows)),
        },
        "counts": {
            "source_outcome_counts": dict(Counter(r.get("_qc_gate_source_outcome", "") for r in rows)),
            "qc_gate_label_counts": dict(Counter(r.get("qc_gate_label", "") for r in rows)),
            "qc_gate_decision_counts": dict(Counter(r.get("qc_gate_decision", "") for r in rows)),
            "qc_gate_training_label_counts": dict(Counter(r.get("qc_gate_training_label", "") for r in rows)),
            "pre_action_map_support_counts": dict(Counter(r.get("pre_action_combined_map_support_class", "") for r in rows)),
            "af_map_compatibility_counts": dict(Counter(r.get("af_map_compatibility_class", "") for r in rows)),
            "action_counts": dict(Counter(r.get("action_name", "") for r in rows)),
        },
        "sample_mode": {
            "repair_action_sample_modes": len(sample_rows_map),
            "formal_evaluable_sample_modes": len(formal_samples),
            "formal_positive_sample_modes": len(formal_positive_samples),
            "low_confidence_evaluable_sample_modes": len(low_confidence_samples),
            "low_confidence_positive_sample_modes": len(low_confidence_positive_samples),
            "positive_signal_sample_modes": len(positive_signal_samples),
            "formal_positive_sample_mode_rate": safe_rate(len(formal_positive_samples), len(formal_samples)),
            "low_confidence_positive_sample_mode_rate": safe_rate(len(low_confidence_positive_samples), len(low_confidence_samples)),
            "positive_signal_sample_mode_rate_all": safe_rate(len(positive_signal_samples), len(sample_rows_map)),
            "stage_region_count_distribution": dist(sample_stage_region_counts),
        },
        "region": {
            "repair_action_regions": len(region_rows_map),
            "formal_evaluable_regions": len(formal_regions),
            "formal_positive_regions": len(formal_positive_regions),
            "low_confidence_evaluable_regions": len(low_confidence_regions),
            "low_confidence_positive_regions": len(low_confidence_positive_regions),
            "positive_signal_regions": len(positive_signal_regions),
            "formal_positive_region_rate": safe_rate(len(formal_positive_regions), len(formal_regions)),
            "low_confidence_positive_region_rate": safe_rate(len(low_confidence_positive_regions), len(low_confidence_regions)),
            "positive_signal_region_rate_all": safe_rate(len(positive_signal_regions), len(region_rows_map)),
            "action_count_distribution": dist(region_action_counts),
        },
        "by_action_label_counts": {action: dict(labels) for action, labels in sorted(by_action.items())},
    }
    return summary, sample_summary_rows, region_summary_rows, action_summary_rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply the independent QC-Gate policy to action-QC TSVs.")
    parser.add_argument("--input", nargs="+", required=True, help="One or more action-QC TSV files.")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--outcome-column", default="", help="Force a source outcome column, e.g. oracle_outcome.")
    parser.add_argument("--output-prefix", default="qc_gate")
    args = parser.parse_args()

    rows: list[dict[str, str]] = []
    input_paths = [str(Path(path)) for path in args.input]
    for path in args.input:
        for row in read_tsv(Path(path)):
            if args.outcome_column:
                source = row.get(args.outcome_column, "")
            else:
                source = next((row.get(str(c), "") for c in QC_GATE_POLICY["source_outcome_columns"] if row.get(str(c), "")), "")
            enriched = dict(row)
            enriched["_qc_gate_source_outcome"] = str(source or "")
            enriched.update(classify_qc_gate_dict(row, outcome_column=args.outcome_column))
            rows.append(enriched)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    original_columns = list(rows[0].keys()) if rows else []
    # Keep original field order, then append QC-Gate columns and private source marker once.
    columns = []
    for column in original_columns:
        if column not in columns and column not in QC_GATE_COLUMNS:
            columns.append(column)
    for column in QC_GATE_COLUMNS:
        if column not in columns:
            columns.append(column)

    relabeled_tsv = out_dir / f"{args.output_prefix}.action_qc.tsv"
    write_tsv(relabeled_tsv, rows, columns)

    summary, sample_rows, region_rows, action_rows = summarize(rows, input_paths=input_paths, outcome_column=args.outcome_column)
    summary["outputs"] = {
        "relabeled_tsv": str(relabeled_tsv),
        "sample_mode_summary_tsv": str(out_dir / f"{args.output_prefix}.sample_mode_summary.tsv"),
        "region_summary_tsv": str(out_dir / f"{args.output_prefix}.region_summary.tsv"),
        "action_summary_tsv": str(out_dir / f"{args.output_prefix}.action_summary.tsv"),
        "summary_json": str(out_dir / f"{args.output_prefix}.summary.json"),
    }

    write_json(out_dir / f"{args.output_prefix}.summary.json", summary)
    write_tsv(
        out_dir / f"{args.output_prefix}.sample_mode_summary.tsv",
        sample_rows,
        [
            "sample_id",
            "init_mode",
            "repair_action_rows",
            "stage_region_count",
            "formal_effectiveness_rows",
            "low_confidence_effectiveness_rows",
            "has_formal_positive",
            "has_positive_signal",
            "has_true_regression",
            "data_limited_not_actionable_rows",
            "attempted_on_data_limited_rows",
            "backend_or_action_not_ready_rows",
            "map_supported_positive_rows",
            "low_density_reference_guided_positive_rows",
            "low_density_backbone_only_positive_rows",
            "connectivity_or_candidate_improved_but_map_limited_rows",
            "true_action_regression_rows",
        ],
    )
    write_tsv(
        out_dir / f"{args.output_prefix}.region_summary.tsv",
        region_rows,
        [
            "sample_id",
            "init_mode",
            "region_id",
            "repair_action_rows",
            "action_count",
            "actions",
            "formal_effectiveness_rows",
            "low_confidence_effectiveness_rows",
            "has_formal_positive",
            "has_positive_signal",
            "has_true_regression",
            "dominant_qc_gate_label",
            "data_limited_not_actionable_rows",
            "attempted_on_data_limited_rows",
            "backend_or_action_not_ready_rows",
            "map_supported_positive_rows",
            "low_density_reference_guided_positive_rows",
            "low_density_backbone_only_positive_rows",
            "connectivity_or_candidate_improved_but_map_limited_rows",
            "true_action_regression_rows",
        ],
    )
    write_tsv(
        out_dir / f"{args.output_prefix}.action_summary.tsv",
        action_rows,
        [
            "action_name",
            "repair_action_rows",
            "formal_effectiveness_rows",
            "low_confidence_effectiveness_rows",
            "map_supported_positive_rows",
            "low_confidence_positive_rows",
            "positive_signal_rows",
            "true_action_regression_rows",
            "formal_positive_rate",
            "low_confidence_positive_rate",
            "positive_signal_rate_all_rows",
            "data_limited_not_actionable_rows",
            "attempted_on_data_limited_rows",
            "backend_or_action_not_ready_rows",
        ],
    )

    print(f"rows.raw_total={summary['rows']['raw_total']}")
    print(f"rows.repair_action_rows={summary['rows']['repair_action_rows']}")
    print(f"rows.formal_effectiveness_rows={summary['rows']['formal_effectiveness_rows']}")
    print(f"rows.formal_positive_rows={summary['rows']['formal_positive_rows']}")
    print(f"sample_mode.positive_signal={summary['sample_mode']['positive_signal_sample_modes']}/{summary['sample_mode']['repair_action_sample_modes']}")
    print(summary["outputs"]["summary_json"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


