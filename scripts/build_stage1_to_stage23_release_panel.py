#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Iterable, Mapping


STAGE2_ACTIONS_BY_SUBTYPE = {
    "gap_insert_backbone_pose_cleanup": ["BACKBONE_GEOMETRY_CLEANUP", "COOT_LOCAL_RSR", "LOCAL_RIGID_BODY_FIT", "TORSION_WINDOW_RSR"],
    "peptide_flip_like": ["PEPTIDE_FLIP", "COOT_LOCAL_RSR"],
    "short_torsion_window_like": ["TORSION_WINDOW_RSR", "BACKBONE_CRANKSHAFT_WINDOW", "COOT_LOCAL_RSR"],
    "local_pose_rsr_like": ["COOT_LOCAL_RSR", "LOCAL_RIGID_BODY_FIT"],
    "backbone_trace_local_cleanup": ["COOT_LOCAL_RSR", "LOCAL_RIGID_BODY_FIT"],
}
STAGE2_DEFAULT_ACTIONS = ["COOT_LOCAL_RSR", "LOCAL_RIGID_BODY_FIT"]
STAGE3_ACTIONS_BY_SUBTYPE = {
    "gap_insert_sidechain_rotamer_cleanup": [
        "SIDECHAIN_COMPLETE_FROM_SEQUENCE",
        "REFERENCE_GUIDED_SIDECHAIN_COMPLETE_LOWCONF",
    ],
    "sidechain_rotamer_like": ["SIDECHAIN_ROTAMER_FIX", "SIDECHAIN_COMPLETE_FROM_SEQUENCE"],
    "sidechain_clash_pose_like": ["SIDECHAIN_ROTAMER_FIX"],
}
STAGE3_DEFAULT_ACTIONS = ["SIDECHAIN_ROTAMER_FIX"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Build Stage2/3 release and targeted cleanup panels from Stage1 all-gap "
            "merged outputs. This script does not execute repairs."
        )
    )
    parser.add_argument("--sample-summary", required=True)
    parser.add_argument("--events", required=True)
    parser.add_argument("--unresolved-masks", required=True)
    parser.add_argument("--region-candidates", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--prefix", default="stage1_to_stage23")
    parser.add_argument("--mask-buffer", type=int, default=2)
    parser.add_argument("--accepted-event-buffer", type=int, default=1)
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


def safe_int(value: object, default: int = 0) -> int:
    try:
        text = str(value or "").strip()
        return int(float(text)) if text else default
    except Exception:
        return default


def safe_float(value: object, default: float = math.nan) -> float:
    try:
        text = str(value or "").strip()
        return float(text) if text else default
    except Exception:
        return default


def pct(num: int, den: int) -> float:
    return 0.0 if den == 0 else num / den


def truthy(value: object) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "y"}


def has_sequence_mode(init_mode: object) -> bool:
    text = str(init_mode or "").strip().lower()
    return "with_sequence" in text and "without_sequence" not in text


def key2(row: Mapping[str, object]) -> tuple[str, str]:
    return str(row.get("sample_id", "")), str(row.get("init_mode", ""))


def span(row: Mapping[str, object]) -> tuple[str, int, int]:
    return str(row.get("chain_id", "")).strip(), safe_int(row.get("start_residue")), safe_int(row.get("end_residue"))


def valid_span(row: Mapping[str, object]) -> bool:
    chain, start, end = span(row)
    return bool(chain and start > 0 and end >= start)


def overlap(a_start: int, a_end: int, b_start: int, b_end: int, buffer: int = 0) -> bool:
    return not ((a_end + buffer) < b_start or (b_end + buffer) < a_start)


def mode_rows_by_key(rows: Iterable[dict[str, str]]) -> dict[tuple[str, str], list[dict[str, str]]]:
    out: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        out[key2(row)].append(row)
    return out


def map_support_class(row: Mapping[str, object]) -> str:
    q = safe_float(row.get("mean_q_score"))
    f = safe_float(row.get("mean_fsc_q"))
    q_missing = math.isnan(q)
    f_missing = math.isnan(f)
    if q_missing and f_missing:
        return "map_support_unknown"
    if not q_missing and q < 0.20 and not f_missing and f < 0.25:
        return "very_low_full_and_half_support"
    if not q_missing and q < 0.25:
        return "low_full_map_support"
    if not f_missing and f < 0.25:
        return "low_half_map_support"
    if not q_missing and q >= 0.35 and not f_missing and f >= 0.30:
        return "map_support_usable"
    return "map_support_partial"


def classify_raw_region(row: Mapping[str, object]) -> tuple[str, str, str, int, str]:
    """Return route, level1, subtype, stage, reason for a residual raw QC region."""
    if not valid_span(row):
        return "STAGE_AUDIT_INVALID_REGION", "INVALID", "invalid_region_span", 0, "invalid span"

    error = str(row.get("dominant_error_type", "") or "")
    length = safe_int(row.get("region_length") or row.get("residue_count"))
    gaps = safe_int(row.get("gap_count"))
    backbone = safe_float(row.get("mean_backbone_dev"), default=0.0)
    sidechain = safe_float(row.get("mean_sidechain_dev"), default=0.0)
    geom = safe_float(row.get("geometry_outlier_density"), default=0.0)
    support = map_support_class(row)

    if support == "very_low_full_and_half_support":
        return (
            "STAGE4_DATA_LIMITED_NOT_ACTIONABLE",
            "UNSUPPORTED_OR_DATA_LIMITED_REGION",
            "weak_density_non_actionable",
            4,
            "very low full/half-map support",
        )
    if error == "weak_density_loop_like":
        return (
            "STAGE4_DATA_LIMITED_NOT_ACTIONABLE",
            "UNSUPPORTED_OR_DATA_LIMITED_REGION",
            "weak_density_non_actionable",
            4,
            "weak-density loop-like region",
        )
    if gaps > 0:
        return (
            "STAGE1_REMAINING_CONNECTIVITY_OR_GAP_MASK",
            "BROKEN_BACKBONE_CONNECTIVITY",
            "residual_gap_like",
            1,
            "raw QC still sees gap/connectivity signal; handled by Stage1 mask or retry, not Stage2/3",
        )
    if error in {"register_assignment_like", "chain_correspondence_like"}:
        return (
            "STAGE1_REGISTER_OR_CORRESPONDENCE_REVIEW",
            "REGISTER_OR_CHAIN_CORRESPONDENCE",
            error,
            1,
            "register/correspondence belongs to Stage1/global interpretation",
        )
    if length > 40 and error == "backbone_tracing_like":
        return (
            "STAGE1_OR_GLOBAL_REVIEW_LARGE_BACKBONE_REGION",
            "BACKBONE_OR_GLOBAL_INTERPRETATION",
            "large_backbone_tracing_like",
            1,
            "large backbone-tracing region is not a local Stage2 cleanup target",
        )
    if error in {"sidechain_packing_like", "sidechain_rotamer_like"} or sidechain > backbone + 0.10:
        return (
            "STAGE3_SIDECHAIN_OR_LOCAL_CLASH_CANDIDATE",
            "SIDECHAIN_OR_LOCAL_CLASH",
            "sidechain_rotamer_like" if error != "sidechain_packing_like" else "sidechain_clash_pose_like",
            3,
            "sidechain/detail signal after Stage1 release",
        )
    if error in {"peptide_flip_like"}:
        return (
            "STAGE2_BACKBONE_FRAGMENT_CANDIDATE",
            "BACKBONE_LOCAL_MISFIT",
            "peptide_flip_like",
            2,
            "peptide/local torsion signal",
        )
    if error in {"backbone_tracing_like", "local_pose_like", "local_refine_like"} or backbone > 0.25 or geom > 0.05:
        subtype = "short_torsion_window_like" if length <= 12 else "local_pose_rsr_like"
        return (
            "STAGE2_BACKBONE_FRAGMENT_CANDIDATE",
            "BACKBONE_LOCAL_MISFIT",
            subtype,
            2,
            "local backbone/pose signal after Stage1 release",
        )
    return (
        "STAGE_AUDIT_NO_STAGE23_ACTION",
        "GOOD_OR_NO_ACTIONABLE_REGION",
        "no_stage23_actionable_signal",
        0,
        "no clear residual Stage2/3 signal",
    )


def inside_any_mask(
    row: Mapping[str, object],
    masks_by_mode: Mapping[tuple[str, str], list[dict[str, str]]],
    *,
    buffer: int,
) -> tuple[bool, str]:
    if not valid_span(row):
        return True, "invalid span"
    chain, start, end = span(row)
    for mask in masks_by_mode.get(key2(row), []):
        m_chain, m_start, m_end = span(
            {
                "chain_id": mask.get("chain_id", ""),
                "start_residue": mask.get("mask_start_residue", mask.get("start_residue", "")),
                "end_residue": mask.get("mask_end_residue", mask.get("end_residue", "")),
            }
        )
        if chain == m_chain and overlap(start, end, m_start, m_end, buffer=buffer):
            return True, str(mask.get("mask_reason", "unresolved_stage1_mask"))
    return False, ""


def accepted_event_spans(events: Iterable[dict[str, str]]) -> dict[tuple[str, str], list[dict[str, str]]]:
    out: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for event in events:
        if truthy(event.get("accepted", "")) and safe_int(event.get("inserted_residue_count")) > 0 and valid_span(event):
            out[key2(event)].append(event)
    return out


def inside_accepted_gap_event(
    row: Mapping[str, object],
    accepted_by_mode: Mapping[tuple[str, str], list[dict[str, str]]],
    *,
    buffer: int,
) -> tuple[bool, str]:
    if not valid_span(row):
        return False, ""
    chain, start, end = span(row)
    for event in accepted_by_mode.get(key2(row), []):
        e_chain, e_start, e_end = span(event)
        if chain == e_chain and overlap(start, end, e_start, e_end, buffer=buffer):
            return True, f"accepted_gap_event:{event.get('event_row_index', '')}:{e_start}-{e_end}"
    return False, ""


def actions_for_subtype(stage: int, subtype: str) -> list[str]:
    if stage == 2:
        return STAGE2_ACTIONS_BY_SUBTYPE.get(subtype, STAGE2_DEFAULT_ACTIONS)
    if stage == 3:
        return STAGE3_ACTIONS_BY_SUBTYPE.get(subtype, STAGE3_DEFAULT_ACTIONS)
    return []


def post_qc_contract_for(stage: int, subtype: str) -> str:
    if stage == 3 and subtype == "gap_insert_sidechain_rotamer_cleanup":
        return (
            "Stage3-B local sidechain-completion QC only: sidechain completeness, rotamer/clash and local "
            "geometry must improve or remain safe; backbone and neighbors must stay stable; local map/FSC-Q "
            "must not regress; weak-density completions are low-confidence/reference-supported, not high-confidence map-resolved"
        )
    if stage == 3:
        return (
            "Stage3-A local sidechain-detail QC only: use map-supported density when present; otherwise require "
            "sidechain geometry/clash safety and no backbone/neighbor regression; gold offline only"
        )
    return (
        "local region QC only: connectivity/geometry/local map-neighbor stability; "
        "AF/reference only if locally map-compatible; gold offline only"
    )


def add_action_rows(
    *,
    panel: list[dict[str, object]],
    base: Mapping[str, object],
    stage: int,
    level1: str,
    subtype: str,
    route: str,
    reason: str,
    current_model: str,
    source_kind: str,
    region_id: str,
    confidence: str,
) -> None:
    for rank, action in enumerate(actions_for_subtype(stage, subtype), start=1):
        if action == "SIDECHAIN_COMPLETE_FROM_SEQUENCE" and not has_sequence_mode(base.get("init_mode", "")):
            continue
        panel.append(
            {
                "sample_id": base.get("sample_id", ""),
                "init_mode": base.get("init_mode", ""),
                "bucket": base.get("bucket", ""),
                "current_model_path": current_model,
                "source_kind": source_kind,
                "region_id": region_id,
                "chain_id": base.get("chain_id", ""),
                "start_residue": base.get("start_residue", ""),
                "end_residue": base.get("end_residue", ""),
                "stage_id": stage,
                "stage_route": route,
                "level1_error_type": level1,
                "level2_error_subtype": subtype,
                "action_name": action,
                "action_rank": rank,
                "release_confidence": confidence,
                "release_reason": reason,
                "selection": f"chain {base.get('chain_id', '')} and resseq {base.get('start_residue', '')}:{base.get('end_residue', '')}",
                "post_qc_contract": post_qc_contract_for(stage, subtype),
            }
        )


def build_gap_cleanup_panel(
    *,
    events: list[dict[str, str]],
    sample_by_key: Mapping[tuple[str, str], dict[str, str]],
) -> list[dict[str, object]]:
    panel: list[dict[str, object]] = []
    for event in events:
        if not truthy(event.get("accepted", "")):
            continue
        inserted = safe_int(event.get("inserted_residue_count"))
        if inserted <= 0:
            continue
        sample = sample_by_key.get(key2(event), {})
        current_model = sample.get("final_model") or event.get("final_model", "")
        confidence = event.get("confidence_label", "") or "stage1_gap_inserted"
        event_id = (
            f"{event.get('sample_id','')}__{event.get('init_mode','')}__"
            f"{event.get('chain_id','')}__GAPINSERT_{event.get('event_row_index','')}_"
            f"{event.get('start_residue','')}_{event.get('end_residue','')}"
        )

        add_action_rows(
            panel=panel,
            base={**event, "bucket": sample.get("bucket", event.get("bucket", ""))},
            stage=2,
            level1="BACKBONE_LOCAL_MISFIT",
            subtype="gap_insert_backbone_pose_cleanup",
            route="STAGE2_GAP_INSERT_BACKBONE_PLACEMENT_CLEANUP",
            reason=(
                "Stage1 inserted/bridged missing residues; Stage2 should improve backbone placement, "
                "torsion, and local map/geometry without forcing unresolved masks"
            ),
            current_model=current_model,
            source_kind="accepted_stage1_gap_insert_event",
            region_id=event_id,
            confidence=confidence,
        )
        sidechain_status = event.get("sequence_guided_sidechain_statuses", "")
        init_mode = event.get("init_mode", "")
        if has_sequence_mode(init_mode) and (
            "rotamer_deferred" in sidechain_status or "backbone_cb_only" in sidechain_status
        ):
            add_action_rows(
                panel=panel,
                base={**event, "bucket": sample.get("bucket", event.get("bucket", ""))},
                stage=3,
                level1="SIDECHAIN_OR_LOCAL_CLASH",
                subtype="gap_insert_sidechain_rotamer_cleanup",
                route="STAGE3B_GAP_INSERT_SIDECHAIN_COMPLETION_GEOMETRY_CLEANUP",
                reason=(
                    "Stage1 placed sequence-aware residues but left full rotamer/sidechain fitting deferred; "
                    "Stage3 should complete or regularize sidechains for chemical completeness and geometry; "
                    "weak-density cases remain explicitly low-confidence"
                ),
                current_model=current_model,
                source_kind="accepted_stage1_gap_insert_event",
                region_id=event_id,
                confidence=confidence,
            )
    return panel


def build_raw_residual_panel(
    *,
    regions: list[dict[str, str]],
    sample_by_key: Mapping[tuple[str, str], dict[str, str]],
    masks_by_mode: Mapping[tuple[str, str], list[dict[str, str]]],
    accepted_by_mode: Mapping[tuple[str, str], list[dict[str, str]]],
    mask_buffer: int,
    accepted_event_buffer: int,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    panel: list[dict[str, object]] = []
    routed: list[dict[str, object]] = []
    for region in regions:
        sample = sample_by_key.get(key2(region))
        if not sample or sample.get("stage2_ready_with_mask_flag") != "1":
            continue
        masked, mask_reason = inside_any_mask(region, masks_by_mode, buffer=mask_buffer)
        if masked:
            routed.append(
                {
                    **region,
                    "stage_route": "STAGE1_UNRESOLVED_MASK_BLOCKS_STAGE23",
                    "level1_error_type": "BROKEN_BACKBONE_CONNECTIVITY",
                    "level2_error_subtype": "masked_unresolved_stage1_region",
                    "stage_id": 1,
                    "route_reason": mask_reason,
                }
            )
            continue
        overlaps_gap, gap_reason = inside_accepted_gap_event(region, accepted_by_mode, buffer=accepted_event_buffer)
        if overlaps_gap:
            routed.append(
                {
                    **region,
                    "stage_route": "COVERED_BY_ACCEPTED_GAP_INSERT_CLEANUP_PANEL",
                    "level1_error_type": "BACKBONE_LOCAL_MISFIT",
                    "level2_error_subtype": "gap_insert_cleanup_deduplicated",
                    "stage_id": 2,
                    "route_reason": gap_reason,
                }
            )
            continue
        route, level1, subtype, stage, reason = classify_raw_region(region)
        routed.append(
            {
                **region,
                "stage_route": route,
                "level1_error_type": level1,
                "level2_error_subtype": subtype,
                "stage_id": stage,
                "route_reason": reason,
            }
        )
        if stage not in {2, 3}:
            continue
        add_action_rows(
            panel=panel,
            base=region,
            stage=stage,
            level1=level1,
            subtype=subtype,
            route=route,
            reason=reason,
            current_model=sample.get("final_model", ""),
            source_kind="raw_qc_region_after_stage1_mask_filter",
            region_id=region.get("region_id", ""),
            confidence="post_stage1_reentry_candidate",
        )
    return panel, routed


def counter_rows(counter: Counter[object], column: str, total: int) -> list[dict[str, object]]:
    return [
        {column: key, "count": count, "fraction": pct(count, total)}
        for key, count in sorted(counter.items(), key=lambda item: (-item[1], str(item[0])))
    ]


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    sample_rows = read_tsv(Path(args.sample_summary))
    event_rows = read_tsv(Path(args.events))
    mask_rows = read_tsv(Path(args.unresolved_masks))
    region_rows = read_tsv(Path(args.region_candidates))

    sample_by_key = {key2(row): row for row in sample_rows}
    masks_by_mode = mode_rows_by_key(mask_rows)
    accepted_by_mode = accepted_event_spans(event_rows)

    gap_cleanup_panel = build_gap_cleanup_panel(events=event_rows, sample_by_key=sample_by_key)
    residual_panel, routed_regions = build_raw_residual_panel(
        regions=region_rows,
        sample_by_key=sample_by_key,
        masks_by_mode=masks_by_mode,
        accepted_by_mode=accepted_by_mode,
        mask_buffer=args.mask_buffer,
        accepted_event_buffer=args.accepted_event_buffer,
    )
    combined_panel = gap_cleanup_panel + residual_panel

    sample_release_path = output_dir / f"{args.prefix}.sample_mode_release.tsv"
    gap_cleanup_path = output_dir / f"{args.prefix}.gap_insert_cleanup_panel.tsv"
    residual_panel_path = output_dir / f"{args.prefix}.raw_residual_stage23_panel.tsv"
    combined_panel_path = output_dir / f"{args.prefix}.combined_stage23_action_panel.tsv"
    routed_regions_path = output_dir / f"{args.prefix}.routed_raw_regions.tsv"
    summary_path = output_dir / f"{args.prefix}.summary.json"

    write_tsv(sample_release_path, sample_rows)
    write_tsv(gap_cleanup_path, gap_cleanup_panel)
    write_tsv(residual_panel_path, residual_panel)
    write_tsv(combined_panel_path, combined_panel)
    write_tsv(routed_regions_path, routed_regions)

    released_samples = [row for row in sample_rows if row.get("stage2_ready_with_mask_flag") == "1"]
    strict_samples = [row for row in sample_rows if row.get("stage2_ready_strict_no_mask_flag") == "1"]
    unique_released = {row.get("sample_id", "") for row in released_samples}
    unique_strict = {row.get("sample_id", "") for row in strict_samples}

    combined_regions = {
        (row.get("sample_id", ""), row.get("init_mode", ""), row.get("region_id", ""))
        for row in combined_panel
    }
    gap_cleanup_regions = {
        (row.get("sample_id", ""), row.get("init_mode", ""), row.get("region_id", ""))
        for row in gap_cleanup_panel
    }
    residual_regions = {
        (row.get("sample_id", ""), row.get("init_mode", ""), row.get("region_id", ""))
        for row in residual_panel
    }
    stage_counter = Counter(str(row.get("stage_id", "")) for row in combined_panel)
    action_counter = Counter(str(row.get("action_name", "")) for row in combined_panel)
    level1_counter = Counter(str(row.get("level1_error_type", "")) for row in combined_panel)
    subtype_counter = Counter(str(row.get("level2_error_subtype", "")) for row in combined_panel)
    route_counter = Counter(str(row.get("stage_route", "")) for row in routed_regions)

    summary = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "definitions": {
            "sample_mode_release": "Stage1 repaired model exists and can enter Stage2/3; unresolved Stage1 gaps are passed as masks.",
            "strict_release": "Stage1 remaining_gap_count == 0.",
            "masked_release": "Stage1 remaining gaps remain; Stage2/3 may only act outside unresolved masks.",
            "gap_insert_cleanup_panel": "Dedicated Stage2/3 actions around accepted Stage1 gap insertions, especially backbone pose and sequence sidechain placement.",
            "raw_residual_stage23_panel": "Original QC regions re-routed after Stage1 masks; excludes unresolved masks and accepted gap insert cleanup spans.",
        },
        "inputs": {
            "sample_summary": args.sample_summary,
            "events": args.events,
            "unresolved_masks": args.unresolved_masks,
            "region_candidates": args.region_candidates,
        },
        "sample_modes_total": len(sample_rows),
        "sample_modes_released_to_stage2_with_mask": len(released_samples),
        "sample_modes_strict_stage2_release_no_mask": len(strict_samples),
        "unique_samples_released_to_stage2_with_mask": len(unique_released),
        "unique_samples_strict_stage2_release_no_mask": len(unique_strict),
        "unresolved_mask_rows": len(mask_rows),
        "accepted_gap_events": len([row for row in event_rows if truthy(row.get("accepted", ""))]),
        "gap_insert_cleanup_action_rows": len(gap_cleanup_panel),
        "gap_insert_cleanup_unique_regions": len(gap_cleanup_regions),
        "raw_residual_stage23_action_rows": len(residual_panel),
        "raw_residual_stage23_unique_regions": len(residual_regions),
        "combined_stage23_action_rows": len(combined_panel),
        "combined_stage23_unique_regions": len(combined_regions),
        "stage_action_rows": counter_rows(stage_counter, "stage_id", len(combined_panel)),
        "level1_error_type_rows": counter_rows(level1_counter, "level1_error_type", len(combined_panel)),
        "level2_error_subtype_rows": counter_rows(subtype_counter, "level2_error_subtype", len(combined_panel)),
        "action_rows": counter_rows(action_counter, "action_name", len(combined_panel)),
        "raw_region_route_rows": counter_rows(route_counter, "stage_route", len(routed_regions)),
        "outputs": {
            "sample_mode_release": str(sample_release_path),
            "gap_insert_cleanup_panel": str(gap_cleanup_path),
            "raw_residual_stage23_panel": str(residual_panel_path),
            "combined_stage23_action_panel": str(combined_panel_path),
            "routed_raw_regions": str(routed_regions_path),
            "summary": str(summary_path),
        },
    }
    write_json(summary_path, summary)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


