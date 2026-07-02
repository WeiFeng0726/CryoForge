from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Sequence

import torch


DEFAULT_STAGE2_ROOT = Path(
    "data/stage2_compact_from_stage1v2/stage2_mature_after_stage1_retry_localqc"
)
DEFAULT_OUTPUT_ROOT = Path("outputs/stage2_skipaware_gnn_rl_trainset")

SKIP_ACTION = "SKIP_STAGE2_STABLE_ACCEPT"


def read_json(path: Path) -> Dict[str, object]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(json_ready(payload), indent=2, ensure_ascii=False), encoding="utf-8")


def write_tsv(path: Path, rows: Sequence[Dict[str, object]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()
        for row in rows:
            writer.writerow({name: format_cell(row.get(name)) for name in fieldnames})


def json_ready(value: object) -> object:
    if isinstance(value, Counter):
        return dict(value)
    if isinstance(value, defaultdict):
        return {str(key): json_ready(item) for key, item in value.items()}
    if isinstance(value, dict):
        return {str(key): json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(item) for item in value]
    if isinstance(value, Path):
        return str(value)
    return value


def format_cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return f"{value:.6f}".rstrip("0").rstrip(".")
    return str(value)


def safe_float(value: object, default: float = 0.0) -> float:
    text = str(value or "").strip()
    if not text:
        return default
    try:
        value_float = float(text)
    except ValueError:
        return default
    if math.isnan(value_float) or math.isinf(value_float):
        return default
    return value_float


def safe_int(value: object, default: int = 0) -> int:
    text = str(value or "").strip()
    if not text:
        return default
    try:
        return int(float(text))
    except ValueError:
        return default


def safe_bool(value: object) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "y"}


def stable_hash(text: str) -> int:
    digest = hashlib.md5(text.encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


def sample_split(sample_id: str) -> str:
    bucket = stable_hash(sample_id) % 10
    if bucket < 7:
        return "train"
    if bucket < 8:
        return "val"
    return "test"


def last_processed_row(stage2_root: Path) -> int:
    logs = sorted((stage2_root / "logs_packed").glob("packed_*.out"))
    last = 0
    for log in logs:
        try:
            lines = log.read_text(encoding="utf-8", errors="ignore").splitlines()[-5000:]
        except OSError:
            continue
        for line in lines:
            match = re.search(r"row=(\d+)/(\d+)", line)
            if match:
                last = max(last, int(match.group(1)))
    return last


def task_result_paths(stage2_root: Path, limit_rows: int = 0) -> Iterable[Path]:
    task_dir = stage2_root / "workspace" / "repair_loop" / "rounds" / "round_260612" / "task_results"
    if limit_rows <= 0:
        limit_rows = last_processed_row(stage2_root)
    for row_index in range(1, limit_rows + 1):
        for name in (
            f"task_{row_index:03d}.json",
            f"task_{row_index}.json",
            f"task_{row_index:05d}.json",
            f"task_{row_index:06d}.json",
        ):
            path = task_dir / name
            if path.exists():
                yield path
                break


def scalar_flatten(task: Dict[str, object]) -> Dict[str, object]:
    flat: Dict[str, object] = {}
    for obj in (task.get("outcome"), task.get("selected_row"), task):
        if isinstance(obj, dict):
            flat.update({key: value for key, value in obj.items() if not isinstance(value, (dict, list))})
    return flat


def classify_stage2(task: Dict[str, object]) -> Dict[str, object]:
    outcome = task.get("outcome") if isinstance(task.get("outcome"), dict) else {}
    selected = task.get("selected_row") if isinstance(task.get("selected_row"), dict) else {}
    region_effect = task.get("region_effect") if isinstance(task.get("region_effect"), dict) else {}
    local_postqc = task.get("local_postqc") if isinstance(task.get("local_postqc"), dict) else {}
    target = region_effect.get("target_stats") if isinstance(region_effect.get("target_stats"), dict) else {}
    backbone = local_postqc.get("backbone_geometry") if isinstance(local_postqc.get("backbone_geometry"), dict) else {}

    original = str(outcome.get("outcome_label") or "")
    failure = str(outcome.get("failure_stage") or "")
    subtype = str(selected.get("level2_error_subtype") or "stage2_unknown_subtype")
    route = str(selected.get("stage_route") or "")

    moved_frac = max(
        safe_float(target.get("moved_gt_0p1_frac")),
        safe_float(outcome.get("region_effect_target_moved_gt_0p1_frac")),
    )
    mean_disp = max(
        safe_float(target.get("mean_disp")),
        safe_float(outcome.get("region_effect_target_mean_disp")),
    )
    max_disp = max(
        safe_float(target.get("max_disp")),
        safe_float(outcome.get("region_effect_target_max_disp")),
    )
    added_atoms = max(
        safe_int(target.get("added_atoms")),
        safe_int(outcome.get("region_effect_target_added_atoms")),
    )
    deleted_atoms = max(
        safe_int(target.get("deleted_atoms")),
        safe_int(outcome.get("region_effect_target_deleted_atoms")),
    )
    target_touched = (
        added_atoms > 0
        or deleted_atoms > 0
        or moved_frac >= 0.05
        or mean_disp >= 0.03
        or max_disp >= 0.15
    )
    if added_atoms > 0 or deleted_atoms > 0:
        touch_class = "edited_atoms"
    elif moved_frac >= 0.20 or mean_disp >= 0.10 or max_disp >= 0.50:
        touch_class = "substantial_move"
    elif target_touched:
        touch_class = "small_move"
    else:
        touch_class = "no_effect_on_target"

    before_bad = safe_int(backbone.get("before_bad_count"))
    after_bad = safe_int(backbone.get("after_bad_count"), safe_int(local_postqc.get("local_backbone_geometry_after_bad_count")))
    before_missing = safe_int(backbone.get("before_missing_backbone_atom_count"))
    after_missing = safe_int(
        backbone.get("after_missing_backbone_atom_count"),
        safe_int(local_postqc.get("local_backbone_geometry_after_missing_backbone_atom_count")),
    )
    geometry_safe = safe_bool(backbone.get("geometry_safe_flag")) or safe_bool(local_postqc.get("local_backbone_geometry_safe_flag"))
    geometry_improved = safe_bool(backbone.get("geometry_improved_flag")) or safe_bool(local_postqc.get("local_backbone_geometry_improved_flag"))
    geometry_worsened = safe_bool(backbone.get("geometry_worsened_flag")) or safe_bool(local_postqc.get("local_backbone_geometry_worsened_flag"))
    map_improved = safe_bool(local_postqc.get("local_map_improved_flag"))
    map_regressed = safe_bool(local_postqc.get("local_map_regressed_flag"))

    before_clean = before_bad == 0 and before_missing == 0
    after_clean = after_bad == 0 and after_missing == 0 and geometry_safe and not map_regressed

    if failure:
        need_level = "not_applicable_preflight_blocked"
    elif "gap_insert" in subtype or "GAP_INSERT" in route:
        need_level = "optional_polish" if before_clean else "required_cleanup"
    elif before_bad > 0 or before_missing > 0 or "torsion" in subtype or "peptide" in subtype:
        need_level = "required_cleanup"
    else:
        need_level = "optional_polish"

    if original in {"improved", "partial_improved", "map_only_improved"}:
        acceptance = "improved_accept"
    elif original == "worse":
        acceptance = "rollback_worse"
    elif original == "not_executed" or failure:
        acceptance = "not_executed_preflight_blocked"
    elif original == "unchanged":
        if after_clean and (need_level == "optional_polish" or before_clean):
            acceptance = "stable_acceptable"
        elif after_clean and target_touched:
            acceptance = "touched_stable_acceptable"
        elif not target_touched and after_clean:
            acceptance = "no_op_but_acceptable"
        elif not target_touched:
            acceptance = "no_op_still_problematic"
        elif geometry_worsened or map_regressed:
            acceptance = "touched_regressed_recheck"
        else:
            acceptance = "touched_but_no_gain"
    else:
        acceptance = "unknown"

    return {
        "original_outcome_label": original,
        "failure_stage": failure,
        "target_touched": target_touched,
        "touch_class": touch_class,
        "stage2_need_level": need_level,
        "stage2_acceptance_status": acceptance,
        "before_bad_count": before_bad,
        "after_bad_count": after_bad,
        "before_missing_backbone_atom_count": before_missing,
        "after_missing_backbone_atom_count": after_missing,
        "geometry_safe": geometry_safe,
        "geometry_improved": geometry_improved,
        "geometry_worsened": geometry_worsened,
        "local_map_improved": map_improved,
        "local_map_regressed": map_regressed,
        "target_moved_gt_0p1_frac": moved_frac,
        "target_mean_disp": mean_disp,
        "target_max_disp": max_disp,
        "target_added_atoms": added_atoms,
        "target_deleted_atoms": deleted_atoms,
    }


def reward_targets(acceptance: str) -> Dict[str, object]:
    if acceptance == "improved_accept":
        return {"expected_gain": 0.75, "expected_risk": 0.15, "reward": 0.70, "reward_class": "positive_stage2_improved"}
    if acceptance in {"stable_acceptable", "touched_stable_acceptable", "no_op_but_acceptable"}:
        return {"expected_gain": 0.15, "expected_risk": 0.05, "reward": 0.55, "reward_class": "positive_skip_or_stable_accept"}
    if acceptance == "touched_but_no_gain":
        return {"expected_gain": 0.08, "expected_risk": 0.25, "reward": 0.02, "reward_class": "weak_negative_no_gain"}
    if acceptance == "no_op_still_problematic":
        return {"expected_gain": 0.02, "expected_risk": 0.35, "reward": -0.10, "reward_class": "negative_no_op_still_problematic"}
    if acceptance == "touched_regressed_recheck":
        return {"expected_gain": 0.02, "expected_risk": 0.65, "reward": -0.30, "reward_class": "negative_regression_recheck"}
    if acceptance == "rollback_worse":
        return {"expected_gain": 0.02, "expected_risk": 0.85, "reward": -0.45, "reward_class": "negative_rollback_worse"}
    if acceptance == "not_executed_preflight_blocked":
        return {"expected_gain": 0.0, "expected_risk": 0.55, "reward": -0.20, "reward_class": "negative_preflight_blocked"}
    return {"expected_gain": 0.05, "expected_risk": 0.50, "reward": -0.05, "reward_class": "unknown_manual"}


def region_features(row: Dict[str, object]) -> List[float]:
    subtype = str(row.get("level2_error_subtype") or "")
    need_level = str(row.get("qc_gate_repairability_status") or "")
    release = str(row.get("map_support_class") or "")
    length = max(1.0, safe_float(row.get("region_length"), 1.0))
    return [
        min(length, 30.0) / 30.0,
        safe_float(row.get("region_severity_score")),
        safe_float(row.get("region_confidence_score"), 0.5),
        1.0 if "gap_insert" in subtype else 0.0,
        1.0 if "torsion" in subtype else 0.0,
        1.0 if "peptide" in subtype else 0.0,
        1.0 if need_level == "required_cleanup" else 0.0,
        1.0 if need_level == "optional_polish" else 0.0,
        1.0 if "high_confidence" in release else 0.0,
        1.0 if "low_confidence" in release else 0.0,
        safe_float(row.get("before_bad_count")),
        safe_float(row.get("before_missing_backbone_atom_count")),
        safe_float(row.get("target_moved_gt_0p1_frac")),
        safe_float(row.get("target_mean_disp")),
        safe_float(row.get("target_max_disp")),
    ]


def make_graph(row: Dict[str, object], path: Path) -> None:
    base = torch.tensor(region_features(row), dtype=torch.float32)
    node_roles = torch.eye(3, dtype=torch.float32)
    x = torch.cat([base.repeat(3, 1), node_roles], dim=1)
    edge_index = torch.tensor(
        [[0, 1, 1, 2, 0, 2, 1, 0, 2, 1], [1, 0, 2, 1, 2, 0, 0, 1, 1, 2]],
        dtype=torch.long,
    )
    edge_attr = torch.tensor(
        [
            [1.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [2.0, 1.0, 0.0],
            [2.0, 1.0, 0.0],
            [0.0, 0.0, 1.0],
            [0.0, 0.0, 1.0],
            [0.0, 0.0, 1.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=torch.float32,
    )
    graph_attr = torch.tensor(
        [
            safe_float(row.get("region_severity_score")),
            safe_float(row.get("region_confidence_score"), 0.5),
            safe_float(row.get("before_bad_count")),
            safe_float(row.get("after_bad_count")),
            safe_float(row.get("before_missing_backbone_atom_count")),
            safe_float(row.get("after_missing_backbone_atom_count")),
            safe_float(row.get("target_moved_gt_0p1_frac")),
            safe_float(row.get("target_mean_disp")),
            1.0 if str(row.get("stage2_need_level")) == "required_cleanup" else 0.0,
            1.0 if str(row.get("stage2_acceptance_status")) in {"stable_acceptable", "touched_stable_acceptable", "no_op_but_acceptable"} else 0.0,
        ],
        dtype=torch.float32,
    )
    data = {
        "x": x,
        "edge_index": edge_index,
        "edge_attr": edge_attr,
        "graph_attr": graph_attr,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(data, path)


def build_rows(stage2_root: Path, output_root: Path, limit_rows: int) -> Dict[str, object]:
    graph_dir = output_root / "graph_cache" / "graphs"
    graph_index_rows: List[Dict[str, object]] = []
    region_rows_by_key: Dict[tuple, Dict[str, object]] = {}
    action_rows: List[Dict[str, object]] = []
    relabel_rows: List[Dict[str, object]] = []
    skipped = Counter()

    for task_path in task_result_paths(stage2_root, limit_rows=limit_rows):
        try:
            task = read_json(task_path)
        except Exception:
            skipped["bad_json"] += 1
            continue
        if task.get("status") not in {None, "completed"}:
            skipped["not_completed_status"] += 1
            continue
        flat = scalar_flatten(task)
        selected = task.get("selected_row") if isinstance(task.get("selected_row"), dict) else {}
        sample_id = str(selected.get("sample_id") or flat.get("sample_id") or "")
        init_mode = str(selected.get("init_mode") or flat.get("init_mode") or "")
        region_id = str(selected.get("region_id") or flat.get("region_id") or "")
        action_name = str(selected.get("action_name") or flat.get("action_name") or "")
        if not sample_id or not init_mode or not region_id or not action_name:
            skipped["missing_identity"] += 1
            continue
        cls = classify_stage2(task)
        region_key = (sample_id, init_mode, region_id)
        split = sample_split(sample_id)
        start = str(selected.get("start_residue") or "")
        end = str(selected.get("end_residue") or "")
        region_length = max(1, safe_int(end) - safe_int(start) + 1) if start and end else 1
        base_region = {
            "sample_id": sample_id,
            "init_mode": init_mode,
            "region_id": region_id,
            "chain_id": selected.get("chain_id", ""),
            "start_residue": start,
            "end_residue": end,
            "region_length": region_length,
            "split": split,
            "repair_stage_id": "2",
            "dominant_error_type": selected.get("level1_error_type", "BACKBONE_LOCAL_MISFIT"),
            "level1_error_type": selected.get("level1_error_type", "BACKBONE_LOCAL_MISFIT"),
            "level2_error_subtype": selected.get("level2_error_subtype", "stage2_unknown_subtype"),
            "candidate_actionability": "high" if cls["stage2_need_level"] == "required_cleanup" else "medium",
            "region_validity_label": "needs_refine" if cls["stage2_need_level"] == "required_cleanup" else "valid",
            "region_severity_score": 0.75 if cls["stage2_need_level"] == "required_cleanup" else 0.35,
            "region_confidence_score": 0.75 if "high_confidence" in str(selected.get("release_confidence", "")) else 0.55,
            "region_priority_score": 0.70 if cls["stage2_need_level"] == "required_cleanup" else 0.30,
            "map_support_class": selected.get("release_confidence", ""),
            "qc_gate_repairability_status": cls["stage2_need_level"],
            "qc_gate_actionability_class": cls["stage2_acceptance_status"],
            "has_positive_action": False,
            "ready_for_stage2_flag": cls["stage2_need_level"] == "required_cleanup",
            "stage1_mask_unresolved_region_flag": False,
            "localpostqc_selected_action": "",
            "localpostqc_release_class": cls["stage2_acceptance_status"],
            "consolidated_region_outcome_label": cls["original_outcome_label"],
            "before_bad_count": cls["before_bad_count"],
            "after_bad_count": cls["after_bad_count"],
            "before_missing_backbone_atom_count": cls["before_missing_backbone_atom_count"],
            "after_missing_backbone_atom_count": cls["after_missing_backbone_atom_count"],
            "target_moved_gt_0p1_frac": cls["target_moved_gt_0p1_frac"],
            "target_mean_disp": cls["target_mean_disp"],
            "target_max_disp": cls["target_max_disp"],
            "stage2_need_level": cls["stage2_need_level"],
            "stage2_acceptance_status": cls["stage2_acceptance_status"],
            "label_source": "stage2_skipaware_localqc_relabel",
        }
        previous = region_rows_by_key.get(region_key)
        if previous is None:
            region_rows_by_key[region_key] = dict(base_region)
        else:
            if cls["stage2_need_level"] == "required_cleanup":
                previous["qc_gate_repairability_status"] = "required_cleanup"
                previous["ready_for_stage2_flag"] = True
            if cls["stage2_acceptance_status"] == "improved_accept":
                previous["has_positive_action"] = True
        targets = reward_targets(str(cls["stage2_acceptance_status"]))
        action_row = {
            **{key: base_region[key] for key in (
                "sample_id",
                "init_mode",
                "region_id",
                "split",
                "dominant_error_type",
                "level2_error_subtype",
                "map_support_class",
            )},
            "graph_path": "",
            "action_name": action_name,
            "action_legal_flag": str(cls["failure_stage"] == "").lower(),
            "expected_gain": targets["expected_gain"],
            "expected_risk": targets["expected_risk"],
            "action_score_target": targets["reward"],
            "q_target": targets["reward"],
            "reward": targets["reward"],
            "best_action_flag": "false",
            "region_best_action_name": "",
            "training_label": str(cls["stage2_acceptance_status"]),
            "deployable_outcome": str(cls["original_outcome_label"]),
            "reward_class": targets["reward_class"],
            "repairability_status": str(cls["stage2_need_level"]),
            "action_output_dir": flat.get("action_output_dir", ""),
            "target_touched": cls["target_touched"],
            "touch_class": cls["touch_class"],
            "label_source": "stage2_skipaware_localqc_relabel",
            "sample_weight": 1.0,
        }
        action_rows.append(action_row)
        relabel_rows.append({**base_region, **action_row, **cls, "task_result_path": str(task_path)})

    # Add one explicit skip action per stable/optional region so Q-policy can learn to choose no repair.
    for key, row in region_rows_by_key.items():
        if str(row.get("qc_gate_actionability_class")) in {"stable_acceptable", "touched_stable_acceptable", "no_op_but_acceptable"}:
            targets = reward_targets("stable_acceptable")
            action_rows.append(
                {
                    "sample_id": row["sample_id"],
                    "init_mode": row["init_mode"],
                    "region_id": row["region_id"],
                    "split": row["split"],
                    "graph_path": "",
                    "action_name": SKIP_ACTION,
                    "action_legal_flag": "true",
                    "expected_gain": targets["expected_gain"],
                    "expected_risk": targets["expected_risk"],
                    "action_score_target": targets["reward"],
                    "q_target": targets["reward"],
                    "reward": targets["reward"],
                    "best_action_flag": "true",
                    "region_best_action_name": SKIP_ACTION,
                    "dominant_error_type": row["dominant_error_type"],
                    "level2_error_subtype": row["level2_error_subtype"],
                    "training_label": "stable_acceptable_skip",
                    "deployable_outcome": "stable_acceptable",
                    "reward_class": "positive_skip_or_stable_accept",
                    "map_support_class": row["map_support_class"],
                    "repairability_status": row["qc_gate_repairability_status"],
                    "action_output_dir": "",
                    "target_touched": "false",
                    "touch_class": "skip_action",
                    "label_source": "stage2_skipaware_synthetic_skip",
                    "sample_weight": 1.0,
                }
            )

    region_rows = list(region_rows_by_key.values())
    for row in region_rows:
        graph_name = f"{stable_hash(row['sample_id'] + row['init_mode'] + row['region_id']):08x}.pt"
        graph_path = graph_dir / graph_name
        row["graph_path"] = str(graph_path)
        make_graph(row, graph_path)
        graph_index_rows.append(
            {
                "sample_id": row["sample_id"],
                "init_mode": row["init_mode"],
                "region_id": row["region_id"],
                "chain_id": row["chain_id"],
                "split": row["split"],
                "graph_path": graph_path,
                "node_count": 3,
                "edge_count": 10,
                "dominant_error_type": row["dominant_error_type"],
                "candidate_actionability": row["candidate_actionability"],
                "region_severity_score": row["region_severity_score"],
                "region_priority_score": row["region_priority_score"],
                "region_validity_label": row["region_validity_label"],
                "notes": "stage2_skipaware_synthetic_graph",
            }
        )
    graph_by_key = {(row["sample_id"], row["init_mode"], row["region_id"]): row["graph_path"] for row in region_rows}
    for row in action_rows:
        row["graph_path"] = graph_by_key.get((row["sample_id"], row["init_mode"], row["region_id"]), "")

    write_tsv(output_root / "stage1_region_train.tsv", region_rows, list(region_rows[0].keys()) if region_rows else [])
    write_tsv(output_root / "stage1_action_train.tsv", action_rows, list(action_rows[0].keys()) if action_rows else [])
    write_tsv(output_root / "labels" / "region_training_labels.tsv", region_rows, list(region_rows[0].keys()) if region_rows else [])
    write_tsv(output_root / "labels" / "action_training_pairs.tsv", action_rows, list(action_rows[0].keys()) if action_rows else [])
    write_tsv(output_root / "labels" / "stage2_relabel_all_rows.tsv", relabel_rows, list(relabel_rows[0].keys()) if relabel_rows else [])
    write_tsv(output_root / "graph_cache" / "graph_index.tsv", graph_index_rows, list(graph_index_rows[0].keys()) if graph_index_rows else [])
    summary = {
        "stage2_root": stage2_root,
        "output_root": output_root,
        "limit_rows": limit_rows,
        "region_rows": len(region_rows),
        "action_rows": len(action_rows),
        "relabel_rows": len(relabel_rows),
        "skipped": skipped,
        "region_split_counts": Counter(str(row.get("split")) for row in region_rows),
        "action_split_counts": Counter(str(row.get("split")) for row in action_rows),
        "need_level_counts": Counter(str(row.get("qc_gate_repairability_status")) for row in region_rows),
        "region_acceptance_counts": Counter(str(row.get("qc_gate_actionability_class")) for row in region_rows),
        "action_name_counts": Counter(str(row.get("action_name")) for row in action_rows),
        "action_reward_class_counts": Counter(str(row.get("reward_class")) for row in action_rows),
    }
    write_json(output_root / "trainset_summary.json", summary)
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build Stage2 skip-aware GNN/RL trainset from local-QC task results.")
    parser.add_argument("--stage2-root", type=Path, default=DEFAULT_STAGE2_ROOT)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--limit-rows", type=int, default=0, help="Highest Stage2 row index to inspect; default uses latest packed log.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = build_rows(args.stage2_root, args.output_root, args.limit_rows)
    print(json.dumps(json_ready(summary), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()


