#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Iterable, Mapping


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Build a tight CryoAtom residual sidechain/local-detail panel. "
            "This intentionally avoids broad Stage1/2 repair and only tests "
            "sequence-aware local sidechain completion on already-good CryoAtom models."
        )
    )
    parser.add_argument("--results-root", required=True, help="standardized_quality_results directory")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--prefix", default="cryoatom_tight_residual_sidechain")
    parser.add_argument("--max-region-length", type=int, default=3)
    parser.add_argument("--max-backbone-dev", type=float, default=2.5)
    parser.add_argument("--min-sidechain-dev", type=float, default=1.25)
    parser.add_argument("--max-regions-per-sample-mode", type=int, default=8)
    return parser.parse_args()


def read_tsv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [
            {str(k).strip(): "" if v is None else str(v).strip() for k, v in row.items() if k is not None}
            for row in csv.DictReader(handle, delimiter="\t")
        ]


def write_tsv(path: Path, rows: Iterable[Mapping[str, object]]) -> None:
    rows = list(rows)
    columns: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                columns.append(key)
                seen.add(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in columns})


def dump_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def fnum(value: str, default: float | None = None) -> float | None:
    try:
        if value is None or str(value).strip() == "":
            return default
        return float(str(value).strip())
    except ValueError:
        return default


def inum(value: str, default: int = 0) -> int:
    try:
        if value is None or str(value).strip() == "":
            return default
        return int(float(str(value).strip()))
    except ValueError:
        return default


def candidate_reason(row: Mapping[str, str], args: argparse.Namespace) -> tuple[bool, str]:
    length = inum(row.get("region_length", ""), 0)
    if length <= 0 or length > args.max_region_length:
        return False, f"region_length_not_tight:{length}"

    dominant = row.get("dominant_error_type", "")
    metrics = row.get("primary_supporting_metrics", "")
    if dominant not in {"sidechain_packing_like", "mixed"} and "clash" not in metrics:
        return False, f"not_sidechain_local_detail:{dominant or metrics}"

    backbone_dev = fnum(row.get("mean_backbone_dev", ""), None)
    if backbone_dev is not None and backbone_dev > args.max_backbone_dev:
        return False, f"backbone_not_stable:{backbone_dev:.3f}"

    sidechain_dev = fnum(row.get("mean_sidechain_dev", ""), None)
    geom_density = fnum(row.get("geometry_outlier_density", ""), 0.0) or 0.0
    has_sidechain_signal = (
        (sidechain_dev is not None and sidechain_dev >= args.min_sidechain_dev)
        or geom_density > 0.0
        or "clash" in metrics
        or dominant == "sidechain_packing_like"
    )
    if not has_sidechain_signal:
        return False, "no_residual_sidechain_signal"

    return True, "tight_residual_sidechain_or_local_clash"


def main() -> int:
    args = parse_args()
    results_root = Path(args.results_root)
    output_dir = Path(args.output_dir)
    manifest_rows = read_tsv(results_root / "sample_mode_manifest.tsv")
    region_rows = read_tsv(results_root / "region_candidates.tsv")

    manifest = {(row.get("sample_id", ""), row.get("init_mode", "")): row for row in manifest_rows}
    selected: list[dict[str, object]] = []
    rejected = Counter()
    per_sample_mode = Counter()

    for region in region_rows:
        sample_id = region.get("sample_id", "")
        init_mode = region.get("init_mode", "")
        manifest_row = manifest.get((sample_id, init_mode), {})

        if init_mode != "cryoatom_with_sequence":
            rejected["not_cryoatom_with_sequence"] += 1
            continue
        if not manifest_row.get("fasta_path"):
            rejected["missing_fasta"] += 1
            continue
        if not manifest_row.get("init_model_path"):
            rejected["missing_current_model"] += 1
            continue
        key = (sample_id, init_mode)
        if per_sample_mode[key] >= args.max_regions_per_sample_mode:
            rejected["sample_mode_region_cap"] += 1
            continue

        ok, reason = candidate_reason(region, args)
        if not ok:
            rejected[reason] += 1
            continue

        per_sample_mode[key] += 1
        candidate_rank = per_sample_mode[key]
        row = {
            "sample_id": sample_id,
            "init_mode": init_mode,
            "bucket": manifest_row.get("resolution_bucket", ""),
            "current_model_path": manifest_row.get("init_model_path", ""),
            "source_kind": "cryoatom_tight_residual_sidechain",
            "region_id": region.get("region_id", ""),
            "chain_id": region.get("chain_id", ""),
            "start_residue": region.get("start_residue", ""),
            "end_residue": region.get("end_residue", ""),
            "region_length": region.get("region_length", ""),
            "stage_id": "3",
            "stage_route": "STAGE3_CRYOATOM_TIGHT_RESIDUAL_SIDECHAIN",
            "level1_error_type": "SIDECHAIN_OR_LOCAL_CLASH",
            "level2_error_subtype": "cryoatom_residual_sidechain_incompleteness_or_pose",
            "release_confidence": "tight_residual_candidate",
            "release_reason": reason,
            "selection": f"chain {region.get('chain_id','')} and resseq {region.get('start_residue','')}:{region.get('end_residue','')}",
            "post_qc_contract": (
                "paired CryoAtom baseline vs candidate; accept local sidechain completeness "
                "or geometry improvement only when backbone/map proxy is non-regressive"
            ),
            "candidate_row_source": "standardized_quality_region_candidates",
            "candidate_policy_version": "cryoatom_tight_residual_sidechain_v1_20260621",
            "candidate_policy_reason": "CryoAtom model is treated as strong baseline; only residual local-detail repair is allowed",
            "gnn_rl_training_candidate_flag": "1",
            "mean_q_score": region.get("mean_q_score", ""),
            "mean_fsc_q": region.get("mean_fsc_q", ""),
            "mean_backbone_dev": region.get("mean_backbone_dev", ""),
            "mean_sidechain_dev": region.get("mean_sidechain_dev", ""),
            "geometry_outlier_density": region.get("geometry_outlier_density", ""),
            "primary_supporting_metrics": region.get("primary_supporting_metrics", ""),
            "dominant_error_type": region.get("dominant_error_type", ""),
            "candidate_actionability": region.get("candidate_actionability", ""),
            "full_map_path": manifest_row.get("full_map_path", ""),
            "half_map1_path": manifest_row.get("half_map1_path", ""),
            "half_map2_path": manifest_row.get("half_map2_path", ""),
            "gold_model_path": manifest_row.get("gold_model_path", ""),
            "gold_model_path_offline_benchmark_only": manifest_row.get("gold_model_path", ""),
            "AF_model_path": manifest_row.get("AF_model_path", ""),
            "fasta_path": manifest_row.get("fasta_path", ""),
            "action_name": "SIDECHAIN_COMPLETE_FROM_SEQUENCE",
            "action_rank": "1",
            "candidate_rank": str(candidate_rank),
            "candidate_role": "sequence_completion_primary",
            "candidate_eligibility": "submit_ready",
            "candidate_set_id": f"{sample_id}|{init_mode}|{region.get('region_id','')}|3|tight_residual_sidechain",
        }
        selected.append(row)

    panel_path = output_dir / f"{args.prefix}.panel.tsv"
    write_tsv(panel_path, selected)
    summary = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "results_root": str(results_root),
        "panel_path": str(panel_path),
        "selected_rows": len(selected),
        "selected_sample_modes": len({(r["sample_id"], r["init_mode"]) for r in selected}),
        "rejected_counts": dict(rejected),
        "settings": {
            "max_region_length": args.max_region_length,
            "max_backbone_dev": args.max_backbone_dev,
            "min_sidechain_dev": args.min_sidechain_dev,
            "max_regions_per_sample_mode": args.max_regions_per_sample_mode,
        },
    }
    dump_json(output_dir / f"{args.prefix}.summary.json", summary)
    print(json.dumps(summary, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


