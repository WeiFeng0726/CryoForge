from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple


DEFAULT_GRAPH_INDEX = Path(
    "data/graph_cache/graph_index.tsv"
)
DEFAULT_REGION_VIEW = Path(
    "data/stage_gnn_rl_manifest/train_view_stage1_repairable_regions.tsv"
)
DEFAULT_POSITIVE_VIEW = Path(
    "data/stage_gnn_rl_manifest/train_view_stage1_regions_with_positive_action.tsv"
)
DEFAULT_STRICT_ACTION_QC = Path(
    "data/action_qc/stage1_resolution.action_qc.tsv"
)
DEFAULT_FORMAL300_ACTION_QC = Path(
    "data/action_qc/formal_benchmark_action_qc.tsv"
)
DEFAULT_COMBO_PATCH = Path(
    "data/action_qc/stage1_patch_actions.tsv"
)
DEFAULT_OUTPUT_ROOT = Path(
    "outputs/staged_gnn_rl_trainsets/stage1"
)


STAGE1_ACTIONS = [
    "FALSE_LINK_SPLIT_ONLY",
    "SPLIT_THEN_LOCAL_STITCH",
    "DELETE_WRONG_TRACE_AND_REBUILD_FROM_ANCHORS",
    "BREAK_BAD_LINK",
    "BACKBONE_ONLY_RSR",
    "GAPFILL_V2B_CONNECTIVITY_REPAIR",
    "LOCAL_BACKBONE_STITCH",
    "SHORT_GAP_POLYALA_BUILD",
    "MISSING_FRAGMENT_BUILD",
    "ANCHOR_TO_ANCHOR_BACKBONE_REBUILD",
    "DELETE_BAD_FRAGMENT",
    "AF_RESTRAINTED_LOCAL_RSR",
    "FRAGMENT_GRAPH_BUILD",
    "GAP_BOUNDARY_ANCHOR_SCAN",
    "FRAGMENT_STITCH_PREFLIGHT",
    "REGISTER_SHIFT_REALIGN",
    "PRIOR_PREFLIGHT",
]

POSITIVE_TRAINING_LABELS = {"positive_for_training"}
NEGATIVE_TRAINING_LABELS = {"negative_for_training", "negative_hard_safety_fail"}
MANUAL_TRAINING_LABELS = {"conflict_manual_review"}
EXCLUDED_TRAINING_LABELS = {"exclude_not_executed"}
POSITIVE_OUTCOMES = {"improved", "partial_improved", "map_only_improved"}
NEUTRAL_OUTCOMES = {"unchanged", "inconclusive"}


def read_tsv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def iter_tsv(path: Path) -> Iterable[Dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        yield from csv.DictReader(handle, delimiter="\t")


def write_tsv(path: Path, rows: Sequence[Dict[str, object]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()
        for row in rows:
            writer.writerow({name: format_cell(row.get(name)) for name in fieldnames})


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(json_ready(payload), indent=2, ensure_ascii=False), encoding="utf-8")


def json_ready(value: object) -> object:
    if isinstance(value, Counter):
        return dict(value)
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
        return float(text)
    except ValueError:
        return default


def safe_bool(value: object) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "y"}


def clip01(value: float) -> float:
    return max(0.0, min(1.0, value))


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


def graph_key(row: Dict[str, str]) -> Tuple[str, str, str]:
    return (row.get("sample_id", ""), row.get("init_mode", ""), row.get("region_id", ""))


def load_graph_index(path: Path) -> Dict[Tuple[str, str, str], Dict[str, str]]:
    graph_rows: Dict[Tuple[str, str, str], Dict[str, str]] = {}
    for row in iter_tsv(path):
        key = graph_key(row)
        if all(key):
            graph_rows[key] = row
    return graph_rows


def region_actionability(row: Dict[str, str]) -> str:
    if safe_bool(row.get("consolidated_has_improved_or_partial")):
        return "high"
    status = row.get("qc_gate_repairability_status", "")
    if "map_supported" in status:
        return "high"
    if "low_confidence" in status or safe_bool(row.get("region_is_repairable_by_qc_gate")):
        return "medium"
    return "low"


def region_validity(row: Dict[str, str]) -> str:
    if row.get("qc_gate_actionability_class", "").startswith("stage4"):
        return "invalid"
    if safe_bool(row.get("region_is_repairable_by_qc_gate")):
        return "needs_refine"
    return "valid"


def normalized_error_type(row: Dict[str, str]) -> str:
    return row.get("dominant_error_type") or row.get("level1_error_type") or "backbone_tracing_like"


def build_region_rows(
    region_view: Path,
    positive_view: Path,
    graph_index: Dict[Tuple[str, str, str], Dict[str, str]],
) -> Tuple[List[Dict[str, object]], List[Dict[str, object]], Dict[str, object]]:
    positive_keys = {graph_key(row) for row in read_tsv(positive_view)} if positive_view.exists() else set()
    region_rows: List[Dict[str, object]] = []
    label_rows: List[Dict[str, object]] = []
    missing_graph = 0
    for row in read_tsv(region_view):
        key = graph_key(row)
        graph = graph_index.get(key)
        if graph is None:
            missing_graph += 1
            continue
        split = graph.get("split") or sample_split(row["sample_id"])
        severity = safe_float(row.get("region_severity_score"))
        confidence = safe_float(row.get("region_confidence_score"), 0.5)
        has_positive = key in positive_keys or safe_bool(row.get("consolidated_has_improved_or_partial"))
        ready = row.get("localpostqc_next_stage_permission", "") in {
            "advance_region_to_stage2",
            "partial_advance_with_mask",
        }
        actionability = region_actionability(row)
        validity = region_validity(row)
        priority = clip01((0.55 * severity) + (0.25 * {"low": 0.25, "medium": 0.6, "high": 0.9}[actionability]) + (0.2 * confidence))
        base = {
            "sample_id": row.get("sample_id", ""),
            "init_mode": row.get("init_mode", ""),
            "region_id": row.get("region_id", ""),
            "chain_id": row.get("chain_id", ""),
            "start_residue": row.get("start_residue", ""),
            "end_residue": row.get("end_residue", ""),
            "region_length": row.get("region_length", ""),
            "split": split,
            "graph_path": graph.get("graph_path", ""),
            "repair_stage_id": "1",
            "dominant_error_type": normalized_error_type(row),
            "level1_error_type": row.get("level1_error_type", normalized_error_type(row)),
            "level2_error_subtype": row.get("level2_error_subtype", "unknown_stage1_subtype"),
            "candidate_actionability": actionability,
            "region_validity_label": validity,
            "region_severity_score": severity,
            "region_confidence_score": confidence,
            "region_priority_score": priority,
            "mean_q_score": row.get("mean_q_score", ""),
            "min_q_score": row.get("min_q_score", ""),
            "mean_fsc_q": row.get("mean_fsc_q", ""),
            "min_fsc_q": row.get("min_fsc_q", ""),
            "map_support_class": row.get("map_support_class", ""),
            "pre_action_full_map_support_class": row.get("pre_action_full_map_support_class", ""),
            "pre_action_half_map_support_class": row.get("pre_action_half_map_support_class", ""),
            "pre_action_combined_map_support_class": row.get("pre_action_combined_map_support_class", ""),
            "af_map_compatibility_class": row.get("af_map_compatibility_class", ""),
            "af_use_policy": row.get("af_use_policy", ""),
            "reference_model_path": row.get("reference_model_path", ""),
            "qc_gate_label": row.get("qc_gate_label", ""),
            "qc_gate_repairability_status": row.get("qc_gate_repairability_status", ""),
            "qc_gate_actionability_class": row.get("qc_gate_actionability_class", ""),
            "has_positive_action": has_positive,
            "ready_for_stage2_flag": ready,
            "stage1_mask_unresolved_region_flag": row.get("localpostqc_next_stage_permission", "") in {
                "hold_stage1_or_expert_review",
                "rollback_and_manual_review",
                "partial_advance_with_mask",
            },
            "localpostqc_selected_action": row.get("localpostqc_selected_action", ""),
            "localpostqc_release_class": row.get("localpostqc_release_class", ""),
            "consolidated_region_outcome_label": row.get("consolidated_region_outcome_label", ""),
            "label_source": "frozen_stage1_region_view",
        }
        region_rows.append(base)
        label_rows.append(
            {
                "sample_id": base["sample_id"],
                "init_mode": base["init_mode"],
                "region_id": base["region_id"],
                "split": split,
                "dominant_error_type": base["dominant_error_type"],
                "candidate_actionability": actionability,
                "region_validity_label": validity,
                "refined_start_residue": base["start_residue"],
                "refined_end_residue": base["end_residue"],
                "boundary_start_shift": 0,
                "boundary_end_shift": 0,
                "region_severity_score": severity,
                "region_priority_score": priority,
            }
        )
    summary = {
        "region_rows": len(region_rows),
        "region_rows_missing_graph": missing_graph,
        "region_split_counts": Counter(str(row["split"]) for row in region_rows),
        "region_level2_counts": Counter(str(row["level2_error_subtype"]) for row in region_rows),
        "region_has_positive_counts": Counter(str(row["has_positive_action"]).lower() for row in region_rows),
        "region_ready_for_stage2_counts": Counter(str(row["ready_for_stage2_flag"]).lower() for row in region_rows),
    }
    return region_rows, label_rows, summary


def outcome_targets(row: Dict[str, str]) -> Tuple[float, float, float, str]:
    training = row.get("training_label", "")
    outcome = row.get("deployable_outcome", "")
    repair_status = row.get("qc_gate_repairability_status", "")
    map_support = row.get("pre_action_combined_map_support_class", "")
    if training in POSITIVE_TRAINING_LABELS or outcome in POSITIVE_OUTCOMES:
        if outcome == "partial_improved" or "low_confidence" in repair_status or "unsupported" in map_support:
            return 0.65, 0.35, 0.475, "positive_partial_or_low_confidence"
        return 0.9, 0.15, 0.825, "positive_high_confidence"
    if training == "negative_hard_safety_fail":
        return 0.02, 0.95, -0.455, "negative_hard_safety_fail"
    if training == "negative_for_training" or outcome == "worse":
        return 0.05, 0.8, -0.35, "negative_regression"
    if outcome in NEUTRAL_OUTCOMES:
        return 0.35, 0.35, 0.175, "neutral"
    return 0.25, 0.5, 0.0, "unknown_or_manual"


def action_row_trainable(row: Dict[str, str]) -> bool:
    label = row.get("training_label", "")
    if label in EXCLUDED_TRAINING_LABELS:
        return False
    if label in MANUAL_TRAINING_LABELS:
        return False
    if row.get("action_name", "") not in STAGE1_ACTIONS:
        return False
    return label in POSITIVE_TRAINING_LABELS | NEGATIVE_TRAINING_LABELS or row.get("deployable_outcome", "") in POSITIVE_OUTCOMES | NEUTRAL_OUTCOMES | {"worse"}


def build_action_rows(
    action_qc_paths: Sequence[Tuple[Path, str, float]],
    combo_patch_path: Path,
    graph_index: Dict[Tuple[str, str, str], Dict[str, str]],
) -> Tuple[List[Dict[str, object]], List[Dict[str, object]], Dict[str, object]]:
    raw_rows: List[Dict[str, object]] = []
    training_rows: List[Dict[str, object]] = []
    seen_raw = set()
    missing_graph = 0
    excluded = Counter()
    for path, source_name, source_weight in action_qc_paths:
        if not path.exists():
            excluded[f"missing_source:{source_name}"] += 1
            continue
        for row in iter_tsv(path):
            key = graph_key(row)
            graph = graph_index.get(key)
            action = row.get("action_name", "")
            uid = (
                source_name,
                row.get("sample_id", ""),
                row.get("init_mode", ""),
                row.get("region_id", ""),
                action,
                row.get("action_output_dir", ""),
            )
            if uid in seen_raw:
                continue
            seen_raw.add(uid)
            if graph is None:
                missing_graph += 1
                continue
            gain, risk, reward, reward_class = outcome_targets(row)
            split = graph.get("split") or sample_split(row["sample_id"])
            base = {
                "sample_id": row.get("sample_id", ""),
                "init_mode": row.get("init_mode", ""),
                "region_id": row.get("region_id", ""),
                "split": split,
                "graph_path": graph.get("graph_path", ""),
                "action_name": action,
                "action_legal_flag": "true",
                "expected_gain": gain,
                "expected_risk": risk,
                "action_score_target": reward * source_weight,
                "q_target": reward * source_weight,
                "reward": reward * source_weight,
                "best_action_flag": "false",
                "region_best_action_name": "",
                "dominant_error_type": row.get("dominant_error_type", "backbone_tracing_like") or "backbone_tracing_like",
                "level2_error_subtype": row.get("audit_subtype", "") or "unknown_stage1_subtype",
                "training_label": row.get("training_label", ""),
                "deployable_outcome": row.get("deployable_outcome", ""),
                "reward_class": reward_class,
                "map_support_class": row.get("pre_action_combined_map_support_class", ""),
                "repairability_status": row.get("qc_gate_repairability_status", ""),
                "action_output_dir": row.get("action_output_dir", ""),
                "label_source": source_name,
                "sample_weight": source_weight,
            }
            raw_rows.append(base)
            if action_row_trainable(row):
                training_rows.append(dict(base))
            else:
                excluded[row.get("training_label", "") or "untrainable_or_manual"] += 1

    if combo_patch_path.exists():
        for row in iter_tsv(combo_patch_path):
            key = (row.get("sample_id", ""), row.get("init_mode", ""), row.get("region_id", ""))
            graph = graph_index.get(key)
            if graph is None:
                continue
            action = row.get("selected_action_name", "")
            if not action:
                action = row.get("region_localpostqc_selected_action", "")
            if action not in STAGE1_ACTIONS:
                continue
            split = graph.get("split") or sample_split(row.get("sample_id", ""))
            base = {
                "sample_id": row.get("sample_id", ""),
                "init_mode": row.get("init_mode", ""),
                "region_id": row.get("region_id", ""),
                "split": split,
                "graph_path": graph.get("graph_path", ""),
                "action_name": action,
                "action_legal_flag": "true",
                "expected_gain": 0.8,
                "expected_risk": 0.25 if row.get("region_map_support_class") == "map_supported" else 0.4,
                "action_score_target": 0.65,
                "q_target": 0.65,
                "reward": 0.65,
                "best_action_flag": "false",
                "region_best_action_name": "",
                "dominant_error_type": row.get("region_dominant_error_type", "backbone_tracing_like"),
                "level2_error_subtype": row.get("region_level2_error_subtype", ""),
                "training_label": row.get("region_localpostqc_release_class", ""),
                "deployable_outcome": row.get("region_consolidated_region_outcome_label", ""),
                "reward_class": "positive_best_combo_patch",
                "map_support_class": row.get("region_map_support_class", ""),
                "repairability_status": row.get("region_qc_gate_repairability_status", ""),
                "action_output_dir": row.get("selected_action_output_dir", ""),
                "label_source": "stage1_best_combo_patch",
                "sample_weight": 1.0,
            }
            raw_rows.append(dict(base))
            training_rows.append(base)

    grouped: Dict[Tuple[str, str, str], List[Dict[str, object]]] = defaultdict(list)
    for row in training_rows:
        grouped[(str(row["sample_id"]), str(row["init_mode"]), str(row["region_id"]))].append(row)
    for group_rows in grouped.values():
        best = max(group_rows, key=lambda item: safe_float(item.get("action_score_target")))
        best_name = str(best["action_name"])
        for item in group_rows:
            item["region_best_action_name"] = best_name
            item["best_action_flag"] = str(item["action_name"] == best_name).lower()

    summary = {
        "raw_action_rows": len(raw_rows),
        "training_action_rows": len(training_rows),
        "action_rows_missing_graph": missing_graph,
        "excluded_counts": excluded,
        "training_action_counts": Counter(str(row["action_name"]) for row in training_rows),
        "training_label_counts": Counter(str(row["training_label"]) for row in training_rows),
        "reward_class_counts": Counter(str(row["reward_class"]) for row in training_rows),
        "split_counts": Counter(str(row["split"]) for row in training_rows),
    }
    return raw_rows, training_rows, summary


def build_transition_rows(action_rows: Sequence[Dict[str, object]]) -> List[Dict[str, object]]:
    grouped_actions: Dict[Tuple[str, str, str], List[str]] = defaultdict(list)
    for row in action_rows:
        key = (str(row["sample_id"]), str(row["init_mode"]), str(row["region_id"]))
        action = str(row["action_name"])
        if action not in grouped_actions[key]:
            grouped_actions[key].append(action)
    rows: List[Dict[str, object]] = []
    for row in action_rows:
        key = (str(row["sample_id"]), str(row["init_mode"]), str(row["region_id"]))
        reward = safe_float(row.get("reward"))
        risk = safe_float(row.get("expected_risk"))
        if reward >= 0.45:
            decision = "accept"
            done = 1
        elif risk >= 0.8:
            decision = "rollback"
            done = 1
        else:
            decision = "continue"
            done = 0
        rows.append(
            {
                "sample_id": row["sample_id"],
                "init_mode": row["init_mode"],
                "region_id": row["region_id"],
                "split": row["split"],
                "graph_path_before": row["graph_path"],
                "graph_path_after": "",
                "action_name": row["action_name"],
                "action_legal_flag": row["action_legal_flag"],
                "reward": reward,
                "done": done,
                "target_decision": decision,
                "realized_gain": row["expected_gain"],
                "realized_risk": row["expected_risk"],
                "expected_gain": row["expected_gain"],
                "expected_risk": row["expected_risk"],
                "next_legal_actions": ";".join(grouped_actions[key]),
                "state_error_type_before": row.get("dominant_error_type", ""),
                "state_error_type_confidence_before": 1.0,
                "state_error_type_after": row.get("dominant_error_type", ""),
                "state_error_type_confidence_after": 1.0,
                "label_source": row.get("label_source", ""),
            }
        )
    return rows


def custom_action_registry_rows() -> List[Dict[str, object]]:
    rows = []
    for action in STAGE1_ACTIONS:
        route_only = action in {
            "FRAGMENT_GRAPH_BUILD",
            "GAP_BOUNDARY_ANCHOR_SCAN",
            "FRAGMENT_STITCH_PREFLIGHT",
            "REGISTER_SHIFT_REALIGN",
            "PRIOR_PREFLIGHT",
        }
        rows.append(
            {
                "action_name": action,
                "action_family": "stage1_route_preflight" if route_only else "stage1_coordinate_repair",
                "action_layer": "STAGE1",
                "action_scale": "route" if route_only else "local_backbone",
                "action_structural_scope": "diagnostic_only" if route_only else "local_coordinates",
                "action_primary_target": "stage1_connectivity_or_fragment",
                "touches_backbone": not route_only,
                "touches_sidechain": False,
                "touches_whole_model": False,
                "touches_region_boundary": route_only,
                "requires_sequence": action in {"MISSING_FRAGMENT_BUILD", "ANCHOR_TO_ANCHOR_BACKBONE_REBUILD"},
                "requires_prior": action == "AF_RESTRAINTED_LOCAL_RSR",
                "execution_ready": True,
                "planner_enabled": True,
                "default_formal_enabled": False,
                "backend_status": "stage1_training_registry",
                "empirical_status": "training_only",
                "recommended_operational_status": "training_shadow_only",
                "executor_backend": "cryoem_staged_repair_agent",
                "executor_kind": "external_python",
                "custom_executor_script": "",
                "extension_owner": "stage1_gnn_rl_trainset",
                "summary_short": f"Stage1 training action {action}.",
                "use_case_tags": ["stage1", "connectivity", "fragment"],
                "avoid_tags": ["stage_mismatch"],
                "success_metrics": ["connectivity_gain", "map_stable", "stage_progress"],
                "risk_flags": ["local_regression"],
            }
        )
    return rows


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build staged GNN/RL trainset workspace.")
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--graph-index", type=Path, default=DEFAULT_GRAPH_INDEX)
    parser.add_argument("--region-view", type=Path, default=DEFAULT_REGION_VIEW)
    parser.add_argument("--positive-view", type=Path, default=DEFAULT_POSITIVE_VIEW)
    parser.add_argument("--strict-action-qc", type=Path, default=DEFAULT_STRICT_ACTION_QC)
    parser.add_argument("--formal300-action-qc", type=Path, default=DEFAULT_FORMAL300_ACTION_QC)
    parser.add_argument("--combo-patch", type=Path, default=DEFAULT_COMBO_PATCH)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    out = args.output_root.resolve()
    labels_dir = out / "labels"
    graph_cache_dir = out / "graph_cache"
    config_dir = out / "config"
    graph_index = load_graph_index(args.graph_index)
    region_rows, region_label_rows, region_summary = build_region_rows(args.region_view, args.positive_view, graph_index)
    raw_action_rows, action_rows, action_summary = build_action_rows(
        [
            (args.strict_action_qc, "strict210_stage1_resolution_v3", 1.0),
            (args.formal300_action_qc, "formal300_legacy_low_weight", 0.35),
        ],
        args.combo_patch,
        graph_index,
    )
    transition_rows = build_transition_rows(action_rows)

    used_graph_keys = {
        (str(row["sample_id"]), str(row["init_mode"]), str(row["region_id"])) for row in region_rows
    }
    used_graph_keys.update(
        (str(row["sample_id"]), str(row["init_mode"]), str(row["region_id"])) for row in action_rows
    )
    graph_rows = [graph_index[key] for key in sorted(used_graph_keys) if key in graph_index]

    write_tsv(graph_cache_dir / "graph_index.tsv", graph_rows, list(graph_rows[0].keys()) if graph_rows else [])
    write_tsv(out / "stage1_region_train.tsv", region_rows, list(region_rows[0].keys()) if region_rows else [])
    write_tsv(labels_dir / "region_gold_labels.tsv", region_label_rows, list(region_label_rows[0].keys()) if region_label_rows else [])
    write_tsv(out / "stage1_action_all_rows.tsv", raw_action_rows, list(raw_action_rows[0].keys()) if raw_action_rows else [])
    write_tsv(out / "stage1_action_train.tsv", action_rows, list(action_rows[0].keys()) if action_rows else [])
    write_tsv(labels_dir / "action_training_pairs.tsv", action_rows, list(action_rows[0].keys()) if action_rows else [])
    write_tsv(out / "stage1_transition_train.tsv", transition_rows, list(transition_rows[0].keys()) if transition_rows else [])
    write_tsv(labels_dir / "transition_training_pairs.tsv", transition_rows, list(transition_rows[0].keys()) if transition_rows else [])
    write_json(config_dir / "stage1_custom_actions.json", custom_action_registry_rows())
    write_json(
        config_dir / "reward_policy.json",
        {
            "positive_high_confidence": {"gain": 0.9, "risk": 0.15, "reward": 0.825},
            "positive_partial_or_low_confidence": {"gain": 0.65, "risk": 0.35, "reward": 0.475},
            "negative_regression": {"gain": 0.05, "risk": 0.8, "reward": -0.35},
            "negative_hard_safety_fail": {"gain": 0.02, "risk": 0.95, "reward": -0.455},
            "neutral": {"gain": 0.35, "risk": 0.35, "reward": 0.175},
        },
    )
    summary = {
        "output_root": str(out),
        "graph_index_source": str(args.graph_index),
        "graph_rows": len(graph_rows),
        "region_summary": region_summary,
        "action_summary": action_summary,
        "transition_rows": len(transition_rows),
        "action_names": sorted(Counter(str(row["action_name"]) for row in action_rows)),
        "notes": [
            "Gold-derived audit labels are retained only as offline training/benchmark labels.",
            "exclude_not_executed and manual-review conflicts are not used as action-outcome negatives.",
            "Formal300 legacy rows are down-weighted for pretraining signal only.",
        ],
    }
    write_json(out / "stage1_trainset_summary.json", summary)
    print(json.dumps(json_ready(summary), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()


