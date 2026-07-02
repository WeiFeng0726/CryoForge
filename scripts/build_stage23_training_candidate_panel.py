#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Iterable, Mapping


ACTION_POLICY = {
    "gap_insert_backbone_pose_cleanup": [
        ("BACKBONE_GEOMETRY_CLEANUP", "geometry_first_rescue", "submit_ready"),
        ("COOT_LOCAL_RSR", "primary", "submit_ready"),
        ("LOCAL_RIGID_BODY_FIT", "light_pose_alternative", "submit_ready"),
        ("TORSION_WINDOW_RSR", "torsion_alternative", "submit_ready"),
        ("BACKBONE_ONLY_RSR", "restricted_geometry_rescue", "restricted_rescue"),
    ],
    "short_torsion_window_like": [
        ("TORSION_WINDOW_RSR", "primary", "submit_ready"),
        ("BACKBONE_CRANKSHAFT_WINDOW", "crankshaft_alternative", "submit_ready"),
        ("COOT_LOCAL_RSR", "rsr_alternative", "submit_ready"),
        ("PEPTIDE_FLIP", "peptide_flip_probe", "submit_ready"),
    ],
    "local_pose_rsr_like": [
        ("COOT_LOCAL_RSR", "primary", "submit_ready"),
        ("LOCAL_RIGID_BODY_FIT", "light_pose_alternative", "submit_ready"),
        ("TORSION_WINDOW_RSR", "torsion_rescue", "submit_ready"),
    ],
    "gap_insert_sidechain_rotamer_cleanup": [
        ("SIDECHAIN_COMPLETE_FROM_SEQUENCE", "completion_primary", "submit_ready"),
        ("REFERENCE_GUIDED_SIDECHAIN_COMPLETE_LOWCONF", "reference_guided_lowconf", "submit_ready"),
        ("CLASH_AWARE_ROTAMER_REPACK", "clash_aware_repack_probe", "restricted_rescue"),
        ("SIDECHAIN_GEOMETRY_REGULARIZE", "geometry_only_regularizer_probe", "restricted_rescue"),
    ],
    "sidechain_rotamer_like": [
        ("SIDECHAIN_ROTAMER_FIX", "map_supported_primary", "submit_ready"),
        ("SIDECHAIN_COMPLETE_FROM_SEQUENCE", "sequence_completion_probe", "submit_ready"),
        ("CLASH_AWARE_ROTAMER_REPACK", "clash_aware_repack_probe", "restricted_rescue"),
        ("SIDECHAIN_GEOMETRY_REGULARIZE", "geometry_only_regularizer_probe", "restricted_rescue"),
    ],
    "sidechain_clash_pose_like": [
        ("SIDECHAIN_ROTAMER_FIX", "map_supported_rotamer_probe", "submit_ready"),
        ("CLASH_AWARE_ROTAMER_REPACK", "primary_clash_cleanup_probe", "restricted_rescue"),
        ("SIDECHAIN_GEOMETRY_REGULARIZE", "geometry_only_regularizer_probe", "restricted_rescue"),
    ],
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a bounded top-k Stage2/3 candidate action panel for GNN/RL training."
    )
    parser.add_argument("--combined-panel", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--prefix", default="stage23_training_candidates")
    parser.add_argument("--max-actions-per-region", type=int, default=4)
    parser.add_argument(
        "--include-restricted-rescue",
        action="store_true",
        help="Include restricted rescue actions such as BACKBONE_ONLY_RSR after accepted gap insertions.",
    )
    return parser.parse_args()


def read_tsv(path: Path) -> list[dict[str, str]]:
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
        for column in row:
            if column not in seen:
                columns.append(column)
                seen.add(column)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, delimiter="\t", extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in columns})


def write_json(path: Path, payload: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def region_key(row: Mapping[str, object]) -> tuple[str, str, str, str, str]:
    return (
        str(row.get("sample_id", "")),
        str(row.get("init_mode", "")),
        str(row.get("region_id", "")),
        str(row.get("stage_id", "")),
        str(row.get("level2_error_subtype", "")),
    )


def has_sequence_mode(init_mode: object) -> bool:
    text = str(init_mode or "").strip().lower()
    return "with_sequence" in text and "without_sequence" not in text


def synthesize_row(template: Mapping[str, str], action_name: str) -> dict[str, object]:
    row: dict[str, object] = dict(template)
    row["action_name"] = action_name
    row["candidate_row_source"] = "synthetic_reasonable_candidate"
    return row


def build_panel(
    rows: list[dict[str, str]],
    *,
    max_actions_per_region: int,
    include_restricted_rescue: bool,
) -> list[dict[str, object]]:
    grouped: dict[tuple[str, str, str, str, str], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        grouped[region_key(row)].append(row)

    output: list[dict[str, object]] = []
    for key, group in sorted(grouped.items()):
        subtype = key[4]
        policy = ACTION_POLICY.get(subtype)
        if not policy:
            continue
        by_action = {row.get("action_name", ""): row for row in group}
        template = group[0]
        candidate_set_id = "|".join(key)
        rank = 0
        for action_name, role, eligibility in policy:
            if eligibility == "restricted_rescue" and not include_restricted_rescue:
                continue
            if action_name == "SIDECHAIN_COMPLETE_FROM_SEQUENCE" and not has_sequence_mode(template.get("init_mode", "")):
                continue
            if rank >= max_actions_per_region:
                break
            row = dict(by_action[action_name]) if action_name in by_action else synthesize_row(template, action_name)
            if "candidate_row_source" not in row:
                row["candidate_row_source"] = "existing_combined_panel"
            rank += 1
            row["candidate_set_id"] = candidate_set_id
            row["candidate_rank"] = rank
            row["candidate_role"] = role
            row["candidate_eligibility"] = eligibility
            row["gnn_rl_training_candidate_flag"] = "1"
            row["candidate_policy_version"] = "stage23_topk_v2_stage3_sidechain_completion"
            row["candidate_policy_reason"] = (
                "bounded top-k plausible actions for GNN/RL training; route/preflight/mask already applied upstream"
            )
            output.append(row)
    return output


def main() -> int:
    args = parse_args()
    combined_panel = Path(args.combined_panel)
    output_dir = Path(args.output_dir)
    rows = read_tsv(combined_panel)
    candidates = build_panel(
        rows,
        max_actions_per_region=args.max_actions_per_region,
        include_restricted_rescue=args.include_restricted_rescue,
    )

    all_path = output_dir / f"{args.prefix}.topk_candidate_panel.tsv"
    stage2_path = output_dir / f"{args.prefix}.stage2_topk_candidate_panel.tsv"
    gap_path = output_dir / f"{args.prefix}.stage2_gap_insert_cleanup_topk_candidate_panel.tsv"
    stage3_path = output_dir / f"{args.prefix}.stage3_topk_candidate_panel.tsv"
    summary_path = output_dir / f"{args.prefix}.summary.json"

    stage2 = [row for row in candidates if str(row.get("stage_id", "")) == "2"]
    stage3 = [row for row in candidates if str(row.get("stage_id", "")) == "3"]
    gap_stage2 = [row for row in stage2 if row.get("level2_error_subtype") == "gap_insert_backbone_pose_cleanup"]

    write_tsv(all_path, candidates)
    write_tsv(stage2_path, stage2)
    write_tsv(gap_path, gap_stage2)
    write_tsv(stage3_path, stage3)

    unique_regions = {
        (row.get("sample_id", ""), row.get("init_mode", ""), row.get("region_id", ""), row.get("stage_id", ""), row.get("level2_error_subtype", ""))
        for row in candidates
    }
    stage2_regions = {
        (row.get("sample_id", ""), row.get("init_mode", ""), row.get("region_id", ""), row.get("level2_error_subtype", ""))
        for row in stage2
    }
    stage3_regions = {
        (row.get("sample_id", ""), row.get("init_mode", ""), row.get("region_id", ""), row.get("level2_error_subtype", ""))
        for row in stage3
    }
    summary = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "combined_panel": str(combined_panel),
        "max_actions_per_region": args.max_actions_per_region,
        "include_restricted_rescue": args.include_restricted_rescue,
        "candidate_action_rows": len(candidates),
        "candidate_unique_region_stage_subtypes": len(unique_regions),
        "mean_actions_per_region_stage_subtype": 0.0 if not unique_regions else len(candidates) / len(unique_regions),
        "stage2_candidate_action_rows": len(stage2),
        "stage2_unique_region_subtypes": len(stage2_regions),
        "stage3_candidate_action_rows": len(stage3),
        "stage3_unique_region_subtypes": len(stage3_regions),
        "gap_insert_stage2_candidate_action_rows": len(gap_stage2),
        "gap_insert_stage2_unique_regions": len(
            {
                (row.get("sample_id", ""), row.get("init_mode", ""), row.get("region_id", ""))
                for row in gap_stage2
            }
        ),
        "action_counts": dict(Counter(str(row.get("action_name", "")) for row in candidates)),
        "subtype_action_rows": dict(Counter(str(row.get("level2_error_subtype", "")) for row in candidates)),
        "eligibility_counts": dict(Counter(str(row.get("candidate_eligibility", "")) for row in candidates)),
        "candidate_row_source_counts": dict(Counter(str(row.get("candidate_row_source", "")) for row in candidates)),
        "outputs": {
            "topk_candidate_panel": str(all_path),
            "stage2_topk_candidate_panel": str(stage2_path),
            "stage2_gap_insert_cleanup_topk_candidate_panel": str(gap_path),
            "stage3_topk_candidate_panel": str(stage3_path),
            "summary": str(summary_path),
        },
    }
    write_json(summary_path, summary)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


