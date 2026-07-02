#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cryoforge_agent.stage0_router import (
    REPAIR_ROUTES,
    canonical_route,
    finalize_with_model_routes,
    lookup_by_sample_mode,
    rule_stage0_decision,
    summarize_regions,
)


FORMAL_PASS_ROUTES = set(REPAIR_ROUTES)


def read_tsv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [
            {str(k).strip(): "" if v is None else str(v).strip() for k, v in row.items() if k is not None}
            for row in csv.DictReader(handle, delimiter="\t")
        ]


def write_tsv(path: Path, rows: Iterable[Mapping[str, object]], columns: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(columns), delimiter="\t", extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in columns})


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def key(row: Mapping[str, str]) -> Tuple[str, str]:
    return row.get("sample_id", ""), row.get("init_mode", "")


def first_available(row: Mapping[str, str], names: Sequence[str]) -> str:
    for name in names:
        value = str(row.get(name, "") or "").strip()
        if value:
            return value
    return ""


def normalize_prediction_row(row: Mapping[str, str]) -> Dict[str, str]:
    """Normalize known Stage0 prediction table variants to sample_id/init_mode keys."""

    sample_id = first_available(row, ["sample_id", "sample", "sample_key"])
    init_mode = first_available(row, ["init_mode", "mode"])
    sample_mode_key = first_available(row, ["sample_mode_key", "sample_mode"])
    if (not sample_id or not init_mode) and sample_mode_key:
        for suffix in ["__with_sequence", "__without_sequence", "|with_sequence", "|without_sequence"]:
            if sample_mode_key.endswith(suffix):
                init_mode = "with_sequence" if "with_sequence" in suffix else "without_sequence"
                sample_id = sample_mode_key[: -len(suffix)]
                break
    out = dict(row)
    out["sample_id"] = sample_id
    out["init_mode"] = init_mode
    return out


def route_priority(route: str) -> int:
    route = canonical_route(route)
    priority = {
        "STAGE0_INPUT_OR_QC_INCOMPLETE": 100,
        "STAGE0_GLOBAL_RECOVERY_OR_REBUILD_REQUIRED": 90,
        "STAGE0_PASS_TO_STAGE1_CONNECTIVITY_OR_GAP": 80,
        "STAGE0_PASS_TO_STAGE2_BACKBONE_FRAGMENT_REPAIR": 70,
        "STAGE0_PASS_TO_STAGE3_LOCAL_DETAIL_REPAIR": 60,
        "STAGE0_DATA_LIMITED_NOT_ACTIONABLE": 50,
        "STAGE0_SELECTOR_AUDIT_NEEDED": 40,
        "STAGE0_NO_ACTION_NEEDED_LIKELY_GOOD": 20,
    }
    return priority.get(route, 0)


def load_optional_lookup(path_text: str, key_names: Sequence[str] = ("sample_id", "init_mode")) -> Dict[Tuple[str, str], Dict[str, str]]:
    if not path_text:
        return {}
    path = Path(path_text)
    if not path.exists():
        raise FileNotFoundError(path)
    return {key(row): row for row in read_tsv(path)}


def build_stage0_rows(
    frozen_rows: Sequence[Mapping[str, str]],
    metrics: Mapping[Tuple[str, str], Mapping[str, str]],
    regions_by_key: Mapping[Tuple[str, str], Sequence[Mapping[str, str]]],
    predictions: Mapping[Tuple[str, str], Mapping[str, str]],
    references: Mapping[Tuple[str, str], Mapping[str, str]],
) -> List[Dict[str, object]]:
    out_rows: List[Dict[str, object]] = []
    for row in frozen_rows:
        row_key = key(row)
        metric_row = metrics.get(row_key, {})
        region_summary = summarize_regions(regions_by_key.get(row_key, []))
        rule_decision = rule_stage0_decision(row, metric_row, region_summary, references.get(row_key, {}))
        final_decision = finalize_with_model_routes(rule_decision, region_summary, predictions.get(row_key, {}))
        summary_fields = region_summary.asdict()
        decision_fields = final_decision.asdict()
        out = {
            "freeze_id": row.get("freeze_id", ""),
            "sample_id": row.get("sample_id", ""),
            "init_mode": row.get("init_mode", ""),
            "resolution": row.get("resolution", ""),
            "resolution_bucket": row.get("resolution_bucket", ""),
            "selection_rank_in_bucket": row.get("selection_rank_in_bucket", ""),
            "mean_q_score": metric_row.get("mean_q_score", ""),
            "mean_fsc_q": metric_row.get("mean_fsc_q", ""),
            "qscore_reliability_flag": metric_row.get("qscore_reliability_flag", ""),
            "fscq_reliability_flag": metric_row.get("fscq_reliability_flag", ""),
            "fscq_usable_flag": metric_row.get("fscq_usable_flag", ""),
            "pred_residue_count": metric_row.get("pred_residue_count", ""),
            "pred_chain_count": metric_row.get("pred_chain_count", ""),
            "geometry_outlier_count": metric_row.get("geometry_outlier_count", ""),
            "clash_count": metric_row.get("clash_count", ""),
            "chain_break_count": metric_row.get("chain_break_count", ""),
            "severe_error_residue_count": metric_row.get("severe_error_residue_count", ""),
            "init_model_path": row.get("init_model_path", ""),
            "full_map_path": row.get("full_map_path", ""),
            "half_map1_path": row.get("half_map1_path", ""),
            "half_map2_path": row.get("half_map2_path", ""),
            "AF_model_path": row.get("AF_model_path", ""),
            "fasta_path": row.get("fasta_path", ""),
            "gold_model_path_offline_benchmark_only": row.get("gold_model_path", ""),
            **summary_fields,
            **decision_fields,
        }
        out_rows.append(out)
    return out_rows


def build_sample_rows(out_rows: Sequence[Mapping[str, object]]) -> List[Dict[str, object]]:
    by_sample: Dict[str, List[Mapping[str, object]]] = defaultdict(list)
    for row in out_rows:
        by_sample[str(row["sample_id"])].append(row)

    sample_rows: List[Dict[str, object]] = []
    for sample_id, rows in sorted(by_sample.items()):
        primary = max(rows, key=lambda r: route_priority(str(r.get("stage0_route_class", ""))))
        sample_rows.append(
            {
                "freeze_id": primary.get("freeze_id", ""),
                "sample_id": sample_id,
                "resolution": primary.get("resolution", ""),
                "resolution_bucket": primary.get("resolution_bucket", ""),
                "sample_stage0_route_class": primary.get("stage0_route_class", ""),
                "sample_rule_route_class": primary.get("stage0_rule_route_class", ""),
                "sample_pass_to_repair": str(any(str(r.get("pass_to_repair", "")) == "true" for r in rows)).lower(),
                "with_sequence_route": next((r.get("stage0_route_class", "") for r in rows if r.get("init_mode") == "with_sequence"), ""),
                "without_sequence_route": next((r.get("stage0_route_class", "") for r in rows if r.get("init_mode") == "without_sequence"), ""),
                "with_sequence_rule_route": next((r.get("stage0_rule_route_class", "") for r in rows if r.get("init_mode") == "with_sequence"), ""),
                "without_sequence_rule_route": next((r.get("stage0_rule_route_class", "") for r in rows if r.get("init_mode") == "without_sequence"), ""),
                "with_sequence_stage": next((r.get("current_stage", "") for r in rows if r.get("init_mode") == "with_sequence"), ""),
                "without_sequence_stage": next((r.get("current_stage", "") for r in rows if r.get("init_mode") == "without_sequence"), ""),
                "sample_major_reasons": " | ".join(str(r.get("major_reasons", "")) for r in rows),
            }
        )
    return sample_rows


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Run canonical Stage0 triage: input/global sanity, reference policy, "
            "region detection summary, repairability gate, and optional GNN/RL route finalization."
        )
    )
    parser.add_argument("--frozen-sample-modes", required=True)
    parser.add_argument("--sample-metrics", required=True)
    parser.add_argument("--region-candidates", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--stage0-predictions", default="", help="Optional stage0_route_predictions.tsv with GNN/RL route columns.")
    parser.add_argument("--reference-map-sanity-tsv", default="", help="Optional AF/reference-map compatibility table.")
    args = parser.parse_args()

    frozen_rows = read_tsv(Path(args.frozen_sample_modes))
    frozen_keys = {key(row) for row in frozen_rows}
    metrics = {key(row): row for row in read_tsv(Path(args.sample_metrics))}

    predictions: Dict[Tuple[str, str], Mapping[str, str]] = {}
    if args.stage0_predictions:
        normalized = [normalize_prediction_row(row) for row in read_tsv(Path(args.stage0_predictions))]
        predictions = lookup_by_sample_mode(normalized)

    references = load_optional_lookup(args.reference_map_sanity_tsv)

    regions_by_key: Dict[Tuple[str, str], List[Dict[str, str]]] = defaultdict(list)
    with Path(args.region_candidates).open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        for row in reader:
            normalized = {str(k): "" if v is None else str(v).strip() for k, v in row.items() if k is not None}
            row_key = key(normalized)
            if row_key in frozen_keys:
                regions_by_key[row_key].append(normalized)

    out_rows = build_stage0_rows(frozen_rows, metrics, regions_by_key, predictions, references)
    sample_rows = build_sample_rows(out_rows)

    out_dir = Path(args.output_dir)
    mode_columns = list(out_rows[0].keys()) if out_rows else []
    sample_columns = list(sample_rows[0].keys()) if sample_rows else []
    write_tsv(out_dir / "stage0_sample_modes.tsv", out_rows, mode_columns)
    write_tsv(out_dir / "stage0_samples.tsv", sample_rows, sample_columns)

    route_counts = Counter(str(row["stage0_route_class"]) for row in out_rows)
    rule_route_counts = Counter(str(row["stage0_rule_route_class"]) for row in out_rows)
    source_counts = Counter(str(row["stage0_decision_source"]) for row in out_rows)
    safety_counts = Counter(str(row["stage0_safety_gate_status"]) for row in out_rows)
    route_by_bucket: Dict[str, Counter] = defaultdict(Counter)
    for row in out_rows:
        route_by_bucket[str(row["resolution_bucket"])][str(row["stage0_route_class"])] += 1
    sample_route_counts = Counter(str(row["sample_stage0_route_class"]) for row in sample_rows)
    summary = {
        "policy_version": "stage0_canonical_router_v1_20260607",
        "frozen_sample_modes": len(out_rows),
        "frozen_samples": len(sample_rows),
        "stage0_pass_sample_modes": sum(1 for row in out_rows if row["stage0_route_class"] in FORMAL_PASS_ROUTES),
        "stage0_pass_samples": sum(1 for row in sample_rows if row["sample_stage0_route_class"] in FORMAL_PASS_ROUTES),
        "route_counts_sample_modes": dict(route_counts),
        "rule_route_counts_sample_modes": dict(rule_route_counts),
        "route_counts_samples": dict(sample_route_counts),
        "decision_source_counts": dict(source_counts),
        "safety_gate_counts": dict(safety_counts),
        "route_counts_by_bucket_sample_modes": {bucket: dict(counter) for bucket, counter in sorted(route_by_bucket.items())},
        "outputs": {
            "stage0_sample_modes": str(out_dir / "stage0_sample_modes.tsv"),
            "stage0_samples": str(out_dir / "stage0_samples.tsv"),
            "summary": str(out_dir / "stage0_summary.json"),
        },
        "runtime_note": (
            "Stage0 runtime routing uses init/map/half-map/Q-score/FSC-Q/geometry/connectivity, "
            "region repairability, and AF/reference only under map-compatible policy. "
            "Gold paths are benchmark-only fields and are not used for deployable routing."
        ),
    }
    write_json(out_dir / "stage0_summary.json", summary)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


