from __future__ import annotations

import csv
import json
import shutil
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List


ROOT = Path(__file__).resolve().parents[1]
OUT_ROOT = ROOT / "cryoem_reports" / "cryoforge_expert_report_prototype_20260702"
EXECUTION_TABLE = (
    ROOT
    / "plot"
    / "cryoatom_test129_20260630"
    / "latest_execution_tables"
    / "cryoatom129_complete_execution_table_with_stage3.tsv"
)


def read_tsv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def write_tsv(path: Path, rows: Iterable[Dict[str, object]], fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def copy_file(src: Path, dst: Path) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return dst


def rel(path: Path, base: Path) -> str:
    return path.relative_to(base).as_posix()


def html_escape(value: object) -> str:
    text = str(value if value is not None else "")
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def load_execution_rows(sample_id: str) -> List[Dict[str, str]]:
    if not EXECUTION_TABLE.exists():
        return []
    return [row for row in read_tsv(EXECUTION_TABLE) if row.get("sample_id") == sample_id]


def parse_note_counts(notes: str) -> Dict[str, str]:
    parsed: Dict[str, str] = {}
    for part in notes.split(";"):
        if "=" not in part:
            continue
        key, value = part.strip().split("=", 1)
        parsed[key.strip()] = value.strip()
    return parsed


CSS = """
:root {
  --blue: #4E79A7;
  --green: #59A14F;
  --yellow: #F2C14E;
  --orange: #F28E2B;
  --red: #E15759;
  --gray: #8C8C8C;
  --purple: #7B61FF;
  --ink: #202124;
  --muted: #666;
  --line: #D7DCE2;
  --panel: #F8FAFC;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  color: var(--ink);
  font-family: Arial, Helvetica, sans-serif;
  background: #fff;
  line-height: 1.45;
}
a { color: #245CA6; text-decoration: none; }
a:hover { text-decoration: underline; }
.page { max-width: 1280px; margin: 0 auto; padding: 28px 34px 60px; }
.topbar { display: flex; justify-content: space-between; gap: 20px; align-items: flex-start; border-bottom: 2px solid #111; padding-bottom: 18px; }
.eyebrow { font-size: 13px; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }
h1 { margin: 4px 0 2px; font-size: 30px; line-height: 1.1; }
h2 { margin: 32px 0 12px; font-size: 21px; border-bottom: 1px solid var(--line); padding-bottom: 7px; }
h3 { margin: 16px 0 8px; font-size: 16px; }
.status {
  display: inline-flex; align-items: center; padding: 6px 10px;
  border-radius: 6px; font-weight: 700; font-size: 13px; color: #111;
}
.status.green { background: #DDEFD8; border: 1px solid #8BC47F; }
.status.yellow { background: #FFF0C2; border: 1px solid #E0B02B; }
.status.gray { background: #EEEEEE; border: 1px solid #BBBBBB; }
.status.orange { background: #FFE0C2; border: 1px solid #E59342; }
.status.purple { background: #E8E2FF; border: 1px solid #9B85FF; }
.summary-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-top: 20px; }
.metric { border: 1px solid var(--line); background: var(--panel); padding: 14px; border-radius: 8px; min-height: 92px; }
.metric .value { font-size: 28px; font-weight: 800; margin-bottom: 2px; }
.metric .label { color: var(--muted); font-size: 13px; }
.expert-summary { border-left: 5px solid var(--blue); background: #F4F8FE; padding: 15px 18px; border-radius: 6px; margin-top: 18px; }
.notice { border: 1px solid #E7C86D; background: #FFF8DE; padding: 12px 14px; border-radius: 8px; margin-top: 14px; font-size: 13px; }
.audit-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-top: 10px; }
.audit-box { border: 1px solid var(--line); border-radius: 8px; padding: 12px; background: #fff; }
.audit-box b { display: block; font-size: 15px; margin-bottom: 3px; }
.audit-box span { color: var(--muted); font-size: 12px; }
.table-note { color: var(--muted); font-size: 12px; margin-top: -3px; }
.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; align-items: start; }
.three-col { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; align-items: start; }
.figure-card { border: 1px solid var(--line); border-radius: 8px; padding: 10px; background: #fff; }
.figure-card img { width: 100%; display: block; border-radius: 4px; background: #fff; }
.caption { color: var(--muted); font-size: 12px; margin-top: 7px; }
.flow { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; margin: 12px 0; }
.flow-card { border: 1px solid var(--line); border-top: 5px solid var(--blue); border-radius: 8px; padding: 10px; background: #fff; }
.flow-card.stage1 { border-top-color: var(--green); }
.flow-card.stage2 { border-top-color: var(--orange); }
.flow-card.stage3 { border-top-color: var(--purple); }
.flow-card.stage4 { border-top-color: var(--gray); }
.flow-card .stage { font-weight: 800; margin-bottom: 6px; }
.mini-list { margin: 0; padding-left: 18px; font-size: 13px; }
.region-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; }
.region-card { border: 1px solid var(--line); border-radius: 8px; padding: 14px; background: #fff; }
.region-card.manual { border-left: 6px solid var(--purple); }
.region-card.data { border-left: 6px solid var(--gray); }
.region-card.rollback { border-left: 6px solid var(--orange); }
.region-card.lowconf { border-left: 6px solid var(--yellow); }
.region-card.accepted { border-left: 6px solid var(--green); }
.kv { display: grid; grid-template-columns: 170px 1fr; gap: 6px 10px; font-size: 13px; }
.kv b { color: #3A3A3A; }
table { border-collapse: collapse; width: 100%; font-size: 13px; margin: 10px 0; }
th, td { border: 1px solid var(--line); padding: 7px 8px; text-align: left; vertical-align: top; }
th { background: #EEF3F8; font-weight: 700; }
.badge { display: inline-block; padding: 3px 7px; border-radius: 5px; font-size: 12px; font-weight: 700; }
.badge.accepted { background: #DDEFD8; }
.badge.lowconf { background: #FFF0C2; }
.badge.rollback { background: #FFE0C2; }
.badge.data { background: #EEEEEE; }
.badge.manual { background: #E8E2FF; }
.footer { margin-top: 34px; padding-top: 14px; border-top: 1px solid var(--line); color: var(--muted); font-size: 12px; }
@media print {
  .page { max-width: none; padding: 18px; }
  .figure-card, .region-card, .metric, .flow-card { break-inside: avoid; }
}
"""


def write_assets() -> None:
    assets = OUT_ROOT / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    (assets / "style.css").write_text(CSS, encoding="utf-8")


def make_cxc(path: Path, lines: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_stage_status_rows(execution_rows: List[Dict[str, str]]) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    by_stage: Dict[str, List[Dict[str, str]]] = defaultdict(list)
    for row in execution_rows:
        by_stage[row.get("stage", "unknown")].append(row)
    for stage in ["Stage0", "Stage1", "Stage2", "Stage3", "Stage4"]:
        stage_rows = by_stage.get(stage, [])
        if not stage_rows:
            rows.append(
                {
                    "stage": stage,
                    "status": "not recorded in this table",
                    "region_rows": 0,
                    "action_rows": 0,
                    "accepted_or_improved": 0,
                    "low_confidence_or_partial": 0,
                    "deferred_or_needs_qc": 0,
                    "rollback_or_rejected": 0,
                    "expert_meaning": "No complete stage-level runtime record for this sample/report.",
                }
            )
            continue
        decisions = Counter(row.get("stage_decision", "") for row in stage_rows)
        routes = Counter(row.get("stage_route", "") for row in stage_rows)
        granularities = Counter(row.get("row_granularity", "") for row in stage_rows)
        accepted = sum(count for key, count in decisions.items() if ("improved" in key or "accepted" in key) and "partial" not in key)
        partial = sum(count for key, count in decisions.items() if "partial" in key or "low_conf" in key)
        deferred = sum(
            1
            for row in stage_rows
            if row.get("stage_decision") in {"triage_only_or_deferred", "stage3_passthrough_from_stage2_tight"}
            or "deferred" in row.get("stage_decision", "")
            or "passthrough" in row.get("stage_decision", "")
            or row.get("stage_route") in {"LOCAL_QC_REQUIRED_BEFORE_STAGE2", "RETURN_STAGE1_OR_WINDOW_EXPAND"}
        )
        rejected = sum(
            count
            for key, count in decisions.items()
            if "worse" in key or "rollback" in key or "reject" in key or "problematic" in key
        )
        status = "completed"
        meaning = "Stage has recorded runtime decisions."
        if stage == "Stage0":
            status = stage_rows[0].get("stage_route") or "triage_recorded"
            meaning = "Entry route selected; gold/reference benchmark labels are not used at runtime."
        elif stage == "Stage1" and any("WITH_SCOPE_REVIEW" in row.get("stage_route", "") for row in stage_rows):
            status = "accepted with scope-review notes"
            meaning = "Core model was accepted after conservative cleanup, but ambiguous fragments remain in expert-review queue."
        elif stage == "Stage1" and any("ACCEPTED_FOR_TIGHT_STAGE23" in row.get("stage_route", "") for row in stage_rows):
            status = "released to Stage2/3"
            meaning = "Upstream scope/connectivity gate accepted the model for downstream local-detail checks."
        elif stage == "Stage2":
            status = "region-level triage and candidate actions"
            meaning = "Rows marked LOCAL_QC_REQUIRED or RETURN_STAGE1 are not final failures; they tell the expert where the current action family is insufficient."
        elif stage == "Stage3":
            status = "side-chain/detail pass"
            meaning = "Accepted patches are promoted; no-op, partial, or rejected events remain auditable and do not overwrite the protected model."
        elif stage == "Stage4":
            status = "manual/data-limited boundary"
            meaning = "Regions here are not silently fixed; the report must expose why automation stopped."
        rows.append(
            {
                "stage": stage,
                "status": status,
                "region_rows": granularities.get("region", 0),
                "action_rows": sum(1 for row in stage_rows if row.get("action_name")),
                "accepted_or_improved": accepted,
                "low_confidence_or_partial": partial,
                "deferred_or_needs_qc": deferred,
                "rollback_or_rejected": rejected,
                "expert_meaning": meaning,
            }
        )
    return rows


def build_expert_queue_rows(execution_rows: List[Dict[str, str]], limit: int = 18) -> List[Dict[str, object]]:
    queue: List[Dict[str, object]] = []
    for row in execution_rows:
        stage = row.get("stage", "")
        route = row.get("stage_route", "")
        decision = row.get("stage_decision", "")
        granularity = row.get("row_granularity", "")
        if stage == "Stage1" and "WITH_SCOPE_REVIEW" in route:
            notes = parse_note_counts(row.get("notes", ""))
            queue.append(
                {
                    "priority": "medium",
                    "stage": stage,
                    "region": "scope-level fragments",
                    "issue": "ambiguous scope-expanded fragments",
                    "agent_decision": "accepted core but kept review notes",
                    "expert_action": f"Review scope_review={notes.get('scope_review', '')}, quarantine={notes.get('quarantine', '')}, auto_delete={notes.get('auto_delete', '')}.",
                }
            )
        if route == "RETURN_STAGE1_OR_WINDOW_EXPAND" and granularity == "region":
            queue.append(
                {
                    "priority": "high",
                    "stage": stage,
                    "region": f"{row.get('chain_id')}:{row.get('start_residue')}-{row.get('end_residue')}",
                    "issue": row.get("dominant_error_type") or row.get("level2_error_subtype") or "local path / boundary mismatch",
                    "agent_decision": "not suitable for current Stage2 action window",
                    "expert_action": "Reroute to Stage1 gap/window expansion or inspect boundary before local polish.",
                }
            )
        elif route == "LOCAL_QC_REQUIRED_BEFORE_STAGE2" and granularity == "region":
            queue.append(
                {
                    "priority": "medium",
                    "stage": stage,
                    "region": f"{row.get('chain_id')}:{row.get('start_residue')}-{row.get('end_residue')}",
                    "issue": row.get("dominant_error_type") or row.get("level2_error_subtype") or "local QC needed",
                    "agent_decision": "deferred until local QC support is sufficient",
                    "expert_action": "Check local map/geometry evidence; do not treat as failed repair.",
                }
            )
        elif decision == "no_op_still_problematic":
            queue.append(
                {
                    "priority": "high",
                    "stage": stage,
                    "region": f"{row.get('chain_id')}:{row.get('start_residue')}-{row.get('end_residue')}",
                    "issue": row.get("level2_error_subtype") or "residual local-detail defect",
                    "agent_decision": "legal actions produced no useful change",
                    "expert_action": "Needs new action family, manual edit, or Stage4 escalation.",
                }
            )
        elif "worse" in decision or "rollback" in decision or "reject" in decision:
            queue.append(
                {
                    "priority": "high",
                    "stage": stage,
                    "region": f"{row.get('chain_id')}:{row.get('start_residue')}-{row.get('end_residue')}",
                    "issue": "QC rejected or rollback-protected edit",
                    "agent_decision": decision,
                    "expert_action": "Protected model retained; inspect rejected candidate only if alternative strategy is desired.",
                }
            )
    return queue[:limit]


def build_remaining_work_rows(execution_rows: List[Dict[str, str]]) -> List[Dict[str, object]]:
    categories = Counter()
    examples: Dict[str, str] = {}
    for row in execution_rows:
        route = row.get("stage_route", "")
        decision = row.get("stage_decision", "")
        key = ""
        if route == "RETURN_STAGE1_OR_WINDOW_EXPAND":
            key = "needs Stage1 reroute / wider window"
        elif route == "LOCAL_QC_REQUIRED_BEFORE_STAGE2":
            key = "needs local QC before action"
        elif decision == "no_op_still_problematic":
            key = "legal action no-op but problem remains"
        elif "partial" in decision:
            key = "low-confidence or partial improvement"
        elif "worse" in decision or "rollback" in decision or "reject" in decision:
            key = "rollback/QC rejected candidate"
        elif route.startswith("STABLE_ACCEPT"):
            key = "stable enough; no forced repair"
        if not key:
            continue
        categories[key] += 1
        examples.setdefault(key, f"{row.get('stage')} {row.get('chain_id')}:{row.get('start_residue')}-{row.get('end_residue')}")
    if not categories:
        return [
            {
                "category": "no remaining work flagged in current execution table",
                "count": 0,
                "example": "",
                "expert_next_step": "No extra region-level audit was exported for this sample.",
            }
        ]
    next_steps = {
        "needs Stage1 reroute / wider window": "Inspect boundary; retry as gap/connectivity or larger-window repair rather than local polish.",
        "needs local QC before action": "Check local map/half-map/geometry evidence before spending repair time.",
        "legal action no-op but problem remains": "Suppress weak actions; consider manual edit, new action, or Stage4.",
        "low-confidence or partial improvement": "Can be useful for expert time-saving, but should not be labeled fully resolved.",
        "rollback/QC rejected candidate": "Original model retained; review only if the rejected candidate suggests a better action.",
        "stable enough; no forced repair": "Do not spend more automated actions unless expert requests extra polishing.",
    }
    return [
        {
            "category": key,
            "count": count,
            "example": examples.get(key, ""),
            "expert_next_step": next_steps.get(key, "Review evidence."),
        }
        for key, count in categories.most_common()
    ]


def execution_metrics(execution_rows: List[Dict[str, str]]) -> List[tuple[object, str]]:
    decisions = Counter(row.get("stage_decision", "") for row in execution_rows)
    routes = Counter(row.get("stage_route", "") for row in execution_rows)
    accepted = sum(v for k, v in decisions.items() if "improved" in k or "accepted" in k)
    partial = sum(v for k, v in decisions.items() if "partial" in k)
    reroute = routes.get("RETURN_STAGE1_OR_WINDOW_EXPAND", 0)
    local_qc = routes.get("LOCAL_QC_REQUIRED_BEFORE_STAGE2", 0)
    return [
        (len(execution_rows), "Execution records"),
        (accepted, "Accepted/improved records"),
        (partial, "Low-confidence/partial records"),
        (reroute + local_qc, "Deferred/reroute records"),
    ]


def write_stage_status_svg(path: Path, stage_status_rows: List[Dict[str, object]], title: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    width, height = 980, 360
    max_total = max((int(row.get("region_rows", 0)) + int(row.get("action_rows", 0)) for row in stage_status_rows), default=1)
    max_total = max(max_total, 1)
    colors = {
        "accepted_or_improved": "#59A14F",
        "low_confidence_or_partial": "#F2C14E",
        "deferred_or_needs_qc": "#4E79A7",
        "rollback_or_rejected": "#E15759",
    }
    y0 = 78
    rows_svg = []
    for idx, row in enumerate(stage_status_rows):
        y = y0 + idx * 48
        stage = str(row["stage"])
        total = int(row.get("region_rows", 0)) + int(row.get("action_rows", 0))
        x = 210
        rows_svg.append(f'<text x="30" y="{y + 18}" font-size="20" font-family="Arial" fill="#222">{html_escape(stage)}</text>')
        rows_svg.append(f'<rect x="{x}" y="{y}" width="640" height="26" fill="#EEF3F8" stroke="#D7DCE2"/>')
        offset = x
        for key in ["accepted_or_improved", "low_confidence_or_partial", "deferred_or_needs_qc", "rollback_or_rejected"]:
            value = int(row.get(key, 0))
            if value <= 0:
                continue
            w = max(2, int(640 * value / max_total))
            rows_svg.append(f'<rect x="{offset}" y="{y}" width="{w}" height="26" fill="{colors[key]}"/>')
            if w > 34:
                rows_svg.append(f'<text x="{offset + w/2}" y="{y + 19}" text-anchor="middle" font-size="14" font-family="Arial" fill="#111">{value}</text>')
            offset += w
        rows_svg.append(f'<text x="865" y="{y + 18}" font-size="15" font-family="Arial" fill="#555">rows={total}</text>')
    legend_x = 210
    legend = []
    for idx, (key, label) in enumerate(
        [
            ("accepted_or_improved", "accepted/improved"),
            ("low_confidence_or_partial", "partial/low-conf"),
            ("deferred_or_needs_qc", "deferred/QC/reroute"),
            ("rollback_or_rejected", "rollback/rejected"),
        ]
    ):
        lx = legend_x + idx * 180
        legend.append(f'<rect x="{lx}" y="315" width="18" height="18" fill="{colors[key]}"/>')
        legend.append(f'<text x="{lx + 24}" y="329" font-size="14" font-family="Arial" fill="#333">{label}</text>')
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<rect width="{width}" height="{height}" fill="white"/>
<text x="30" y="38" font-size="26" font-weight="700" font-family="Arial" fill="#111">{html_escape(title)}</text>
{''.join(rows_svg)}
{''.join(legend)}
</svg>
'''
    path.write_text(svg, encoding="utf-8")


def case_8c29() -> Dict[str, object]:
    sample = "EMD_16389__PDB_8c29__cryoatom_with_sequence"
    case_dir = OUT_ROOT / "samples" / sample
    figures = case_dir / "figures"
    structures = case_dir / "structures"
    sessions = case_dir / "sessions"
    audit = case_dir / "audit_tables"
    src_case = ROOT / "cryoatom_scope_subtraction_v2c_smoke34_20260629" / "case_02_EMD_16389__PDB_8c29"
    src_fig = ROOT / "plot" / "part5" / "cryoatom_triplet_cases_20260630" / "EMD_16389__PDB_8c29"

    summary = read_tsv(src_case / "before_after_and_summary.tsv")[0]
    execution_rows = load_execution_rows("EMD_16389__PDB_8c29")
    stage_status_rows = build_stage_status_rows(execution_rows)
    expert_queue_rows = build_expert_queue_rows(execution_rows)
    remaining_work_rows = build_remaining_work_rows(execution_rows)

    image_map = {
        "cryoatom_init.png": src_fig / "cryoatom_init_single_view.png",
        "cryoatom_final.png": src_fig / "cryoatom_best_combo_single_view.png",
        "gold_posthoc.png": src_fig / "gold_single_view.png",
        "density.png": src_fig / "density_zoned_same_view.png",
        "triplet_with_density.png": src_fig / "triplet_with_density.png",
    }
    for name, src in image_map.items():
        copy_file(src, figures / name)

    structure_map = {
        "cryoatom_init.cif": src_case / "cryoatom_init.cif",
        "cryoforge_final.cif": src_case / "cryoatom_subtraction_v2c_filtered.cif",
        "classic_best_combo.cif": src_case / "classic_best_combo.cif",
        "gold_posthoc_audit.cif": src_case / "gold_audit.cif",
    }
    copied_structures = {name: copy_file(src, structures / name) for name, src in structure_map.items()}

    make_cxc(
        sessions / "open_initial_final_gold_overlay.cxc",
        [
            "close session",
            f'open "{copied_structures["cryoatom_init.cif"]}"',
            f'open "{copied_structures["cryoforge_final.cif"]}"',
            f'open "{copied_structures["gold_posthoc_audit.cif"]}"',
            "color #1 #F58518",
            "color #2 #59A14F",
            "color #3 #202020",
            "cartoon #1-3",
            "style #1-3 stick",
            "set bgColor white",
            "graphics silhouettes true",
            "view #1-3",
            "zoom 1.25",
        ],
    )
    make_cxc(
        sessions / "open_final_only.cxc",
        [
            "close session",
            f'open "{copied_structures["cryoforge_final.cif"]}"',
            "color #1 #59A14F",
            "cartoon #1",
            "style #1 stick",
            "set bgColor white",
            "view #1",
        ],
    )

    region_rows = [
        {
            "region_id": "aggregate_overbuilt_scope_cleanup",
            "stage": "Stage1",
            "chain": "multiple",
            "residue_range": "fragment-level",
            "level1_error_type": "OVERBUILT_OR_SCOPE_EXPANDED",
            "level2_error_subtype": "overbuilt_like_segment",
            "repairability": "repairable_map_supported_subtraction",
            "evidence_level": "high",
            "expert_review_priority": "medium",
            "final_status": "accepted",
        },
        {
            "region_id": "scope_review_fragments",
            "stage": "Stage4",
            "chain": "multiple",
            "residue_range": "fragment-level",
            "level1_error_type": "UNSUPPORTED_OR_DATA_LIMITED_REGION",
            "level2_error_subtype": "scope_expanded_or_ambiguous_fragment",
            "repairability": "manual_review_needed",
            "evidence_level": "moderate",
            "expert_review_priority": "medium",
            "final_status": "manual_review",
        },
    ]
    action_rows = [
        {
            "trajectory_id": "8c29_stage1_overbuild_subtraction",
            "region_id": "aggregate_overbuilt_scope_cleanup",
            "stage": "Stage1",
            "selected_action": "conservative_overbuilt_segment_subtraction",
            "action_source": "rule_gate",
            "outcome": "accepted",
            "confidence": "high",
            "why": "Deleted short/extra fragments while preserving or improving mean local map support.",
            "rollback": "no",
        },
        {
            "trajectory_id": "8c29_scope_review",
            "region_id": "scope_review_fragments",
            "stage": "Stage4",
            "selected_action": "keep_uncertain_or_manual_review",
            "action_source": "safety_gate",
            "outcome": "manual_review",
            "confidence": "moderate",
            "why": "Ambiguous scope-expanded fragments were not automatically deleted.",
            "rollback": "not_applicable",
        },
    ]
    qc_rows = [
        {
            "metric": "CA atoms",
            "before": summary["before_ca_total"],
            "after": summary["after_ca_total"],
            "delta": summary["delta_ca_total"],
            "interpretation": "396 CA atoms removed from overbuilt/scope-expanded fragments.",
        },
        {
            "metric": "chain count",
            "before": summary["before_chain_count"],
            "after": summary["after_chain_count"],
            "delta": summary["delta_chain_count"],
            "interpretation": "Fragmented extra chains reduced while preserving core model.",
        },
        {
            "metric": "mean local map support",
            "before": summary["before_map_mean"],
            "after": summary["after_map_mean"],
            "delta": summary["delta_map_mean"],
            "interpretation": "Map-support proxy increased after conservative subtraction.",
        },
        {
            "metric": "positive map-support fraction",
            "before": summary["before_map_pos_frac"],
            "after": summary["after_map_pos_frac"],
            "delta": summary["delta_map_pos_frac"],
            "interpretation": "Removed fragments were not needed to preserve supported model fraction.",
        },
    ]
    final_index = [
        {
            "model_role": "initial_model",
            "path": "structures/cryoatom_init.cif",
            "runtime_or_posthoc": "runtime input",
        },
        {
            "model_role": "final_promoted_model",
            "path": "structures/cryoforge_final.cif",
            "runtime_or_posthoc": "runtime output",
        },
        {
            "model_role": "gold_audit_model",
            "path": "structures/gold_posthoc_audit.cif",
            "runtime_or_posthoc": "post hoc benchmark only",
        },
    ]
    write_tsv(audit / "region_manifest.tsv", region_rows, list(region_rows[0].keys()))
    write_tsv(audit / "action_trajectory.tsv", action_rows, list(action_rows[0].keys()))
    write_tsv(audit / "qc_before_after.tsv", qc_rows, list(qc_rows[0].keys()))
    write_tsv(audit / "final_model_index.tsv", final_index, list(final_index[0].keys()))
    if stage_status_rows:
        write_tsv(audit / "complete_stage_status.tsv", stage_status_rows, list(stage_status_rows[0].keys()))
    if expert_queue_rows:
        write_tsv(audit / "expert_review_queue.tsv", expert_queue_rows, list(expert_queue_rows[0].keys()))
    if remaining_work_rows:
        write_tsv(audit / "remaining_work_and_stop_reasons.tsv", remaining_work_rows, list(remaining_work_rows[0].keys()))
    (audit / "run_manifest.json").write_text(
        json.dumps(
            {
                "sample_mode_id": sample,
                "generated_at": datetime.now().isoformat(timespec="seconds"),
                "report_mode": "expert_review_with_posthoc_benchmark_panel",
                "runtime_gold_usage": "forbidden",
                "post_hoc_gold_display": "enabled_for_this_prototype_only",
                "source_summary": str(src_case / "before_after_and_summary.tsv"),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    cards = [
        region_card(
            "accepted",
            "Stage1 overbuilt/scope cleanup",
            "aggregate_overbuilt_scope_cleanup",
            [
                ("Stage", "Stage1"),
                ("Region", "fragment-level, multiple chains"),
                ("Error", "overbuilt-like / scope-expanded fragments"),
                ("Action", "conservative overbuilt-segment subtraction"),
                ("Outcome", "Accepted high-confidence repair"),
                ("Evidence", f"CA {summary['before_ca_total']} -> {summary['after_ca_total']}; mean map support {float(summary['before_map_mean']):.3f} -> {float(summary['after_map_mean']):.3f}"),
            ],
            "Agent removed clearly unsupported/extra fragments while preserving the supported core. Remaining ambiguous fragments are not forced.",
        ),
        region_card(
            "manual",
            "Scope-review fragments",
            "scope_review_fragments",
            [
                ("Stage", "Stage4"),
                ("Region", "ambiguous fragment set"),
                ("Error", "scope-expanded or ambiguous support"),
                ("Action", "manual review / keep uncertain"),
                ("Outcome", "Not auto-deleted"),
                ("Evidence", f"scope review fragments: {summary['scope_review_fragments']}; quarantine fragments: {summary['quarantine_fragments']}"),
            ],
            "These fragments are surfaced to the expert instead of being silently deleted.",
        ),
    ]

    html = render_report(
        sample_dir=case_dir,
        title="EMD-16389 / PDB 8C29 - CryoAtom overbuild cleanup",
        eyebrow="Prototype expert report - successful subtraction / scope-control case",
        status_badge='<span class="status green">Deliverable with scope-review notes</span>',
        meta={
            "sample_mode_id": sample,
            "entry_id": "EMD_16389__PDB_8c29",
            "resolution_bucket": "2.5-3.0 A",
            "init_source": "CryoAtom with sequence",
            "runtime_gold_usage": "forbidden",
            "benchmark_mode": "gold shown as post hoc audit only",
        },
        metrics=[
            (summary["auto_delete_fragments"], "Auto-deleted overbuilt fragments"),
            (summary["scope_review_fragments"], "Scope-review fragments"),
            (summary["delta_ca_total"], "Delta CA atoms"),
            (f"{float(summary['delta_map_mean']):+.3f}", "Mean map-support delta"),
        ],
        expert_summary=(
            "CryoForge treated this CryoAtom initial model as mostly map-compatible but scope-expanded. "
            "The Stage1 scope-subtraction gate removed clear overbuilt fragments, reduced chain fragmentation, "
            "and preserved or improved local map-support proxies. Ambiguous fragments are retained for expert review "
            "rather than being aggressively deleted."
        ),
        figures=[
            ("CryoAtom initial", "figures/cryoatom_init.png", "Orange model. Extra fragments are visible around the main body."),
            ("CryoForge final", "figures/cryoatom_final.png", "Green model after conservative overbuilt-fragment subtraction."),
            ("Deposited reference (post hoc)", "figures/gold_posthoc.png", "Post hoc audit only; not used by runtime repair."),
            ("Density context", "figures/density.png", "Map context used for visual review."),
            ("Same-view comparison", "figures/triplet_with_density.png", "Initial / final / post hoc reference with density in a shared view."),
        ],
        flow_cards=[
            ("Stage0", "Triage", ["CryoAtom init", "Map-compatible core", "Scope expansion suspected"]),
            ("Stage1", "Overbuild cleanup", [f"auto-delete {summary['auto_delete_fragments']}", f"scope review {summary['scope_review_fragments']}", "accepted final"]),
            ("Stage2", "Backbone/local pose", ["not primary in this prototype", "core retained"]),
            ("Stage3", "Side-chain/detail", ["not primary in this prototype", "no broad repair"]),
            ("Stage4", "Expert boundary", [f"quarantine {summary['quarantine_fragments']}", "manual review notes"]),
        ],
        region_cards=cards,
        qc_rows=qc_rows,
        links=[
            ("Open overlay in ChimeraX", "sessions/open_initial_final_gold_overlay.cxc"),
            ("Open final model", "sessions/open_final_only.cxc"),
            ("Region manifest", "audit_tables/region_manifest.tsv"),
            ("Action trajectory", "audit_tables/action_trajectory.tsv"),
            ("QC before/after", "audit_tables/qc_before_after.tsv"),
            ("Complete stage status", "audit_tables/complete_stage_status.tsv"),
            ("Expert review queue", "audit_tables/expert_review_queue.tsv"),
            ("Remaining work and stop reasons", "audit_tables/remaining_work_and_stop_reasons.tsv"),
        ],
        stage_status_rows=stage_status_rows,
        expert_queue_rows=expert_queue_rows,
        remaining_work_rows=remaining_work_rows,
        report_scope_note=(
            "This is a complete sample-level report backed by the latest Stage0/1/2/3 execution table. "
            "It is designed to tell an expert what was accepted, what was deferred, and what still needs audit."
        ),
    )
    (case_dir / "report.html").write_text(html, encoding="utf-8")

    return {
        "sample": sample,
        "title": "EMD-16389 / PDB 8C29",
        "status": "Deliverable with scope-review notes",
        "report": case_dir / "report.html",
        "type": "complete sample trajectory - accepted overbuilt-fragment cleanup",
    }


def case_7ar8_complete() -> Dict[str, object]:
    entry = "EMD_11876__PDB_7ar8"
    sample = f"{entry}__cryoatom_with_sequence"
    case_dir = OUT_ROOT / "samples" / sample
    figures = case_dir / "figures"
    audit = case_dir / "audit_tables"
    execution_rows = load_execution_rows(entry)
    stage_status_rows = build_stage_status_rows(execution_rows)
    expert_queue_rows = build_expert_queue_rows(execution_rows)
    remaining_work_rows = build_remaining_work_rows(execution_rows)
    write_stage_status_svg(figures / "stage_status_summary.svg", stage_status_rows, "Stage execution and audit summary")

    write_tsv(audit / "complete_execution_rows.tsv", execution_rows, list(execution_rows[0].keys()))
    write_tsv(audit / "complete_stage_status.tsv", stage_status_rows, list(stage_status_rows[0].keys()))
    write_tsv(audit / "expert_review_queue.tsv", expert_queue_rows, list(expert_queue_rows[0].keys()))
    write_tsv(audit / "remaining_work_and_stop_reasons.tsv", remaining_work_rows, list(remaining_work_rows[0].keys()))

    stage1 = next((row for row in execution_rows if row.get("stage") == "Stage1"), {})
    stage1_notes = parse_note_counts(stage1.get("notes", ""))
    stage3_final = next((row for row in execution_rows if row.get("stage") == "Stage3" and row.get("row_granularity") == "sample_mode_final"), {})
    stage3_notes = parse_note_counts(stage3_final.get("notes", ""))
    decisions = Counter(row.get("stage_decision", "") for row in execution_rows)
    routes = Counter(row.get("stage_route", "") for row in execution_rows)

    qc_rows = [
        {
            "metric": "Stage1 auto-delete fragments",
            "before": "CryoAtom init",
            "after": stage1_notes.get("auto_delete", ""),
            "delta": stage1_notes.get("auto_delete", ""),
            "interpretation": "Fragments judged clearly overbuilt/unsupported were removed by the Stage1 scope gate.",
        },
        {
            "metric": "Stage1 scope-review fragments",
            "before": "ambiguous fragments",
            "after": stage1_notes.get("scope_review", ""),
            "delta": stage1_notes.get("scope_review", ""),
            "interpretation": "Ambiguous fragments are exposed to the expert rather than silently deleted.",
        },
        {
            "metric": "Stage2 reroute/window-expand signals",
            "before": routes.get("RETURN_STAGE1_OR_WINDOW_EXPAND", 0),
            "after": routes.get("RETURN_STAGE1_OR_WINDOW_EXPAND", 0),
            "delta": "0 promoted automatically",
            "interpretation": "These are not accepted Stage2 failures; they indicate the local Stage2 action family is insufficient.",
        },
        {
            "metric": "Stage3 accepted patches",
            "before": "local side-chain/detail defects",
            "after": stage3_notes.get("stage3_patch_count", ""),
            "delta": stage3_notes.get("stage3_patch_count", ""),
            "interpretation": "Accepted patches were promoted to the final Stage3 combo; protected model retained elsewhere.",
        },
    ]
    write_tsv(audit / "qc_before_after.tsv", qc_rows, list(qc_rows[0].keys()))

    final_index = [
        {
            "model_role": "initial_model_external_path",
            "path": stage1.get("input_model_path", ""),
            "runtime_or_posthoc": "runtime input; external path recorded for traceability",
        },
        {
            "model_role": "stage1_or_stage3_output_external_path",
            "path": stage3_final.get("output_model_path") or stage1.get("output_model_path", ""),
            "runtime_or_posthoc": "runtime output; external path recorded for traceability",
        },
        {
            "model_role": "gold_audit_model_external_path",
            "path": stage1.get("gold_model_path_audit_only", ""),
            "runtime_or_posthoc": "post hoc benchmark only; forbidden as runtime evidence",
        },
    ]
    write_tsv(audit / "final_model_index.tsv", final_index, list(final_index[0].keys()))

    cards = [
        region_card(
            "accepted",
            "Stage1 scope cleanup",
            "sample-level scope gate",
            [
                ("Stage", "Stage1"),
                ("Region", "fragment-level, sample-wide"),
                ("Error", "overbuilt-like / scope-expanded fragments"),
                ("Action", "CRYOATOM_SCOPE_SUBTRACTION_V2C"),
                ("Outcome", stage1.get("stage_decision", "")),
                ("Evidence", f"auto_delete={stage1_notes.get('auto_delete', '')}; quarantine={stage1_notes.get('quarantine', '')}; scope_review={stage1_notes.get('scope_review', '')}"),
            ],
            "This tells the expert what was removed automatically and what remains ambiguous.",
        ),
        region_card(
            "manual",
            "Stage2 reroute/window-expand queue",
            "Stage2 deferred regions",
            [
                ("Stage", "Stage2"),
                ("Region", f"{routes.get('RETURN_STAGE1_OR_WINDOW_EXPAND', 0)} region/action records"),
                ("Error", "boundary/path too broad for local Stage2 polish"),
                ("Action", "do not force BACKBONE_ONLY_RSR/TORSION if boundary is wrong"),
                ("Outcome", "reroute recommended"),
                ("Evidence", "See expert_review_queue.tsv for region coordinates."),
            ],
            "These are exactly the places where the expert should change strategy rather than keep repeating local RSR.",
        ),
        region_card(
            "accepted",
            "Stage3 accepted local-detail patches",
            "accepted_patch rows",
            [
                ("Stage", "Stage3"),
                ("Region", f"{decisions.get('improved', 0)} improved records; patch_count={stage3_notes.get('stage3_patch_count', '')}"),
                ("Error", "side-chain/detail cleanup"),
                ("Action", "SIDECHAIN_GEOMETRY_REGULARIZE"),
                ("Outcome", "accepted patch promoted"),
                ("Evidence", "Selective local QC completed; final combo written."),
            ],
            "These are reliable small fixes. The expert can treat them as time-saving edits, while still auditing the exact rows if needed.",
        ),
        region_card(
            "rollback",
            "Stage3 no-op/problematic residues",
            "no_op_still_problematic rows",
            [
                ("Stage", "Stage3"),
                ("Region", f"{decisions.get('no_op_still_problematic', 0)} records"),
                ("Error", "legal side-chain/detail actions did not help"),
                ("Action", "suppress weak action / consider new action or manual edit"),
                ("Outcome", "not promoted"),
                ("Evidence", "These rows remain in the expert queue, not silently accepted."),
            ],
            "This is how the report tells the expert where the current action library is insufficient.",
        ),
    ]

    html = render_report(
        sample_dir=case_dir,
        title="EMD-11876 / PDB 7AR8 - full Stage0-3 audit trajectory",
        eyebrow="Prototype expert report - complete sample trajectory",
        status_badge='<span class="status yellow">Partly repaired; expert queue remains</span>',
        meta={
            "sample_mode_id": sample,
            "entry_id": entry,
            "init_source": "CryoAtom with sequence",
            "runtime_gold_usage": "forbidden",
            "source_execution_table": str(EXECUTION_TABLE),
        },
        metrics=execution_metrics(execution_rows),
        expert_summary=(
            "This report shows the intended expert-facing behavior: CryoForge accepts clear scope cleanup, "
            "flags Stage2 regions that need rerouting or local-QC confirmation, promotes only Stage3 patches that pass selective QC, "
            "and exposes residual no-op/problematic residues instead of hiding them in a final model."
        ),
        figures=[
            ("Stage execution summary", "figures/stage_status_summary.svg", "Counts of accepted, partial, deferred/reroute, and rejected/protected records by stage."),
        ],
        flow_cards=[
            ("Stage0", "Triage", [stage_status_rows[0]["status"], "gold not used at runtime"]),
            ("Stage1", "Scope/connectivity", [f"auto-delete {stage1_notes.get('auto_delete', '')}", f"scope review {stage1_notes.get('scope_review', '')}", f"quarantine {stage1_notes.get('quarantine', '')}"]),
            ("Stage2", "Backbone/local pose", [f"RUN_STAGE2 {routes.get('RUN_STAGE2', 0)}", f"return Stage1 {routes.get('RETURN_STAGE1_OR_WINDOW_EXPAND', 0)}", f"local QC required {routes.get('LOCAL_QC_REQUIRED_BEFORE_STAGE2', 0)}"]),
            ("Stage3", "Side-chain/detail", [f"patch count {stage3_notes.get('stage3_patch_count', '')}", f"improved records {decisions.get('improved', 0)}", f"no-op problematic {decisions.get('no_op_still_problematic', 0)}"]),
            ("Stage4", "Boundary", ["unresolved rows are exposed", "manual/new-action queue"]),
        ],
        region_cards=cards,
        qc_rows=qc_rows,
        links=[
            ("Complete execution rows", "audit_tables/complete_execution_rows.tsv"),
            ("Complete stage status", "audit_tables/complete_stage_status.tsv"),
            ("Expert review queue", "audit_tables/expert_review_queue.tsv"),
            ("Remaining work and stop reasons", "audit_tables/remaining_work_and_stop_reasons.tsv"),
            ("Final model index", "audit_tables/final_model_index.tsv"),
        ],
        stage_status_rows=stage_status_rows,
        expert_queue_rows=expert_queue_rows,
        remaining_work_rows=remaining_work_rows,
        report_scope_note=(
            "This is a complete sample-level report backed by Stage0/1/2/3 rows. "
            "The purpose is not to prove every region was fixed; it is to tell the expert what was fixed, what is reliable, and what needs a different strategy."
        ),
    )
    (case_dir / "report.html").write_text(html, encoding="utf-8")

    return {
        "sample": sample,
        "title": "EMD-11876 / PDB 7AR8",
        "status": "Partly repaired; expert queue remains",
        "report": case_dir / "report.html",
        "type": "complete sample trajectory - accepted fixes plus residual audit queue",
    }


def case_7b7u() -> Dict[str, object]:
    sample = "EMD_12087__PDB_7b7u__with_sequence"
    case_dir = OUT_ROOT / "samples" / sample
    figures = case_dir / "figures"
    structures = case_dir / "structures"
    sessions = case_dir / "sessions"
    audit = case_dir / "audit_tables"

    part4 = ROOT / "plot" / "part4"
    op = ROOT / "figures" / "part2_stage_case" / "operation_examples" / "sample_7b7u_with_sequence"
    metadata = read_tsv(part4 / "fig4b_data_limited_stop_real_density_metadata.tsv")[0]

    image_map = {
        "data_limited_panel.png": part4 / "fig4b_data_limited_stop_case.png",
        "density_evidence.png": part4 / "fig4b_data_limited_stop_evidence.png",
        "gap_real3d.png": part4 / "fig4b_data_limited_stop_real3d.png",
        "density_context.png": part4 / "fig4b_data_limited_stop_real_density.png",
        "support_profile.png": part4 / "fig4b_gap_density_support_ratio.png",
    }
    for name, src in image_map.items():
        copy_file(src, figures / name)

    structure_map = {
        "initial_model.cif": op / "init_model.cif",
        "stage1_model.cif": op / "stage1_model.cif",
        "stage12_model.cif": op / "stage12_model.cif",
        "gold_posthoc_audit.cif": op / "gold_7b7u.cif",
    }
    copied_structures = {name: copy_file(src, structures / name) for name, src in structure_map.items()}
    map_path = op / "map.mrc"
    make_cxc(
        sessions / "open_gap_context.cxc",
        [
            "close session",
            f'open "{copied_structures["initial_model.cif"]}"',
            f'open "{copied_structures["stage1_model.cif"]}"',
            f'open "{copied_structures["gold_posthoc_audit.cif"]}"',
            f'open "{map_path}"',
            "color #1 #4E79A7",
            "color #2 #59A14F",
            "color #3 #202020",
            "volume #4 level 0.15 color #B8B8B8 transparency 84",
            "cartoon #1-3",
            "style #1-3 stick",
            "set bgColor white",
            "graphics silhouettes true",
            "view #1-4",
            "zoom 1.4",
        ],
    )

    region_rows = [
        {
            "region_id": metadata["region_id"],
            "stage": "Stage1",
            "chain": metadata["chain"],
            "residue_range": f"{metadata['gap_start']}-{metadata['gap_end']}",
            "level1_error_type": "MISSING_OR_UNBUILT_FRAGMENT",
            "level2_error_subtype": "weak_density_long_gap",
            "repairability": "data_limited_not_actionable",
            "evidence_level": "data_limited",
            "expert_review_priority": "high",
            "final_status": "stopped",
        }
    ]
    action_rows = [
        {
            "trajectory_id": "7b7u_stage1_weak_density_long_gap_stop",
            "region_id": metadata["region_id"],
            "stage": "Stage1",
            "selected_action": "no_safe_edit_passed_qc",
            "action_source": "safety_gate",
            "outcome": "data_limited_stop",
            "confidence": "high",
            "why": "12/13 target residues were below the local density support cutoff; no deposited-reference support in gap in post hoc audit.",
            "rollback": "not_applicable",
        }
    ]
    qc_rows = [
        {
            "metric": "gap length",
            "before": metadata["missing_residue_count"],
            "after": metadata["missing_residue_count"],
            "delta": "0",
            "interpretation": "Long gap retained because support was insufficient for safe automatic completion.",
        },
        {
            "metric": "local support below cutoff",
            "before": "12/13 residues",
            "after": "12/13 residues",
            "delta": "0",
            "interpretation": "Weak/discontinuous density boundary dominates the decision.",
        },
        {
            "metric": "post hoc reference support in gap",
            "before": "0/13",
            "after": "0/13",
            "delta": "0",
            "interpretation": "Post hoc audit annotation only; not runtime evidence.",
        },
    ]
    final_index = [
        {"model_role": "initial_model", "path": "structures/initial_model.cif", "runtime_or_posthoc": "runtime input"},
        {"model_role": "stage1_model", "path": "structures/stage1_model.cif", "runtime_or_posthoc": "runtime output"},
        {"model_role": "gold_audit_model", "path": "structures/gold_posthoc_audit.cif", "runtime_or_posthoc": "post hoc benchmark only"},
        {"model_role": "map_reference", "path": str(map_path), "runtime_or_posthoc": "external local path, not copied because of size"},
    ]
    write_tsv(audit / "region_manifest.tsv", region_rows, list(region_rows[0].keys()))
    write_tsv(audit / "action_trajectory.tsv", action_rows, list(action_rows[0].keys()))
    write_tsv(audit / "qc_before_after.tsv", qc_rows, list(qc_rows[0].keys()))
    write_tsv(audit / "final_model_index.tsv", final_index, list(final_index[0].keys()))
    (audit / "run_manifest.json").write_text(
        json.dumps(
            {
                "sample_mode_id": sample,
                "generated_at": datetime.now().isoformat(timespec="seconds"),
                "report_mode": "expert_review_boundary_case",
                "runtime_gold_usage": "forbidden",
                "post_hoc_gold_display": "enabled_for_this_prototype_only",
                "large_map_file_policy": "map is referenced by local path in ChimeraX session, not copied into report package",
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    cards = [
        region_card(
            "data",
            "Stage1 data-limited long gap",
            metadata["region_id"],
            [
                ("Stage", "Stage1"),
                ("Region", f"Chain {metadata['chain']}, residues {metadata['gap_start']}-{metadata['gap_end']}"),
                ("Error", "weak-density long missing fragment"),
                ("Action", "stop / keep uncertain"),
                ("Outcome", "Data-limited stop"),
                ("Evidence", "12/13 residues below cutoff; gap mean support 24%; post hoc reference support 0/13"),
            ],
            "This is a useful negative-control report: the agent exposes the problem and stops rather than inventing a fragment unsupported by full/half-map evidence.",
        )
    ]

    html = render_report(
        sample_dir=case_dir,
        title="EMD-12087 / PDB 7B7U - weak-density long-gap stop",
        eyebrow="Prototype expert report - data-limited boundary case",
        status_badge='<span class="status gray">Manual review / data-limited stop</span>',
        meta={
            "sample_mode_id": sample,
            "entry_id": "EMD_12087__PDB_7b7u",
            "resolution_bucket": "held-out test example",
            "init_source": "classic with sequence",
            "runtime_gold_usage": "forbidden",
            "benchmark_mode": "gold/reference labels shown as post hoc audit only",
        },
        metrics=[
            ("13", "Gap residues"),
            ("12/13", "Below support cutoff"),
            ("24%", "Gap mean support"),
            ("0/13", "Post hoc reference support"),
        ],
        expert_summary=(
            "CryoForge detected a long missing-fragment region but classified it as data-limited. "
            "The local density-support profile shows that most target residues fall below the support cutoff, "
            "and no safe edit passed QC. The correct delivery behavior is to expose the gap and route it to expert review, "
            "not to force a low-evidence rebuild."
        ),
        figures=[
            ("Decision panel", "figures/data_limited_panel.png", "Summary of the weak-density long-gap stop."),
            ("Density support evidence", "figures/density_evidence.png", "Support profile and reference coverage around the gap."),
            ("Local 3D gap view", "figures/gap_real3d.png", "Local gap geometry shown for expert inspection."),
            ("Density context", "figures/density_context.png", "Density around the target region."),
            ("Support ratio", "figures/support_profile.png", "Residue-level density-support ratio across the long gap."),
        ],
        flow_cards=[
            ("Stage0", "Triage", ["local repair candidate", "gap/connectivity signal"]),
            ("Stage1", "Repairability gate", ["long gap 13 residues", "weak density", "no safe edit"]),
            ("Stage2", "Not released", ["masked unresolved region", "no backbone polish"]),
            ("Stage3", "Not released", ["no side-chain forcing", "avoid overfitting"]),
            ("Stage4", "Manual review", ["data-limited stop", "expert priority high"]),
        ],
        region_cards=cards,
        qc_rows=qc_rows,
        links=[
            ("Open gap context in ChimeraX", "sessions/open_gap_context.cxc"),
            ("Region manifest", "audit_tables/region_manifest.tsv"),
            ("Action trajectory", "audit_tables/action_trajectory.tsv"),
            ("QC before/after", "audit_tables/qc_before_after.tsv"),
        ],
        report_scope_note=(
            "This is a boundary-case report, not a complete Stage0-3 sample trajectory. "
            "It is retained to show how the report should explain a data-limited stop; it should not be used as a full sample-delivery example."
        ),
    )
    (case_dir / "report.html").write_text(html, encoding="utf-8")
    return {
        "sample": sample,
        "title": "EMD-12087 / PDB 7B7U",
        "status": "Manual review / data-limited stop",
        "report": case_dir / "report.html",
        "type": "boundary-case card - data-limited stop, not full trajectory",
    }


def region_card(kind: str, title: str, region_id: str, fields: List[tuple[str, str]], note: str) -> str:
    kv = "\n".join(f"<b>{html_escape(k)}</b><span>{html_escape(v)}</span>" for k, v in fields)
    return f"""
    <article class="region-card {kind}">
      <h3>{html_escape(title)}</h3>
      <div class="caption">{html_escape(region_id)}</div>
      <div class="kv">{kv}</div>
      <p>{html_escape(note)}</p>
    </article>
    """


def render_table(rows: List[Dict[str, object]], cols: List[str]) -> str:
    head = "".join(f"<th>{html_escape(c)}</th>" for c in cols)
    body = "\n".join(
        "<tr>" + "".join(f"<td>{html_escape(row.get(c, ''))}</td>" for c in cols) + "</tr>" for row in rows
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def render_report(
    sample_dir: Path,
    title: str,
    eyebrow: str,
    status_badge: str,
    meta: Dict[str, str],
    metrics: List[tuple[object, str]],
    expert_summary: str,
    figures: List[tuple[str, str, str]],
    flow_cards: List[tuple[str, str, List[str]]],
    region_cards: List[str],
    qc_rows: List[Dict[str, object]],
    links: List[tuple[str, str]],
    stage_status_rows: List[Dict[str, object]] | None = None,
    expert_queue_rows: List[Dict[str, object]] | None = None,
    remaining_work_rows: List[Dict[str, object]] | None = None,
    report_scope_note: str = "",
) -> str:
    meta_rows = "".join(f"<b>{html_escape(k)}</b><span>{html_escape(v)}</span>" for k, v in meta.items())
    metric_html = "\n".join(
        f'<div class="metric"><div class="value">{html_escape(value)}</div><div class="label">{html_escape(label)}</div></div>'
        for value, label in metrics
    )
    figure_html = "\n".join(
        f"""
        <div class="figure-card">
          <h3>{html_escape(label)}</h3>
          <img src="{html_escape(src)}" alt="{html_escape(label)}">
          <div class="caption">{html_escape(caption)}</div>
        </div>
        """
        for label, src, caption in figures
    )
    flow_html = "\n".join(
        f"""
        <div class="flow-card {stage.lower()}">
          <div class="stage">{html_escape(stage)}</div>
          <b>{html_escape(label)}</b>
          <ul class="mini-list">{''.join(f'<li>{html_escape(item)}</li>' for item in items)}</ul>
        </div>
        """
        for stage, label, items in flow_cards
    )
    link_html = "\n".join(f'<li><a href="{html_escape(path)}">{html_escape(label)}</a></li>' for label, path in links)
    qc_table = render_table(qc_rows, ["metric", "before", "after", "delta", "interpretation"])
    scope_html = f'<div class="notice">{html_escape(report_scope_note)}</div>' if report_scope_note else ""
    stage_html = ""
    if stage_status_rows:
        stage_html = (
            "<h2>Complete Stage Status</h2>"
            '<p class="table-note">This is the stage-level execution ledger: what was repaired, deferred, protected, or routed to review.</p>'
            + render_table(
                stage_status_rows,
                [
                    "stage",
                    "status",
                    "region_rows",
                    "action_rows",
                    "accepted_or_improved",
                    "low_confidence_or_partial",
                    "deferred_or_needs_qc",
                    "rollback_or_rejected",
                    "expert_meaning",
                ],
            )
        )
    queue_html = ""
    if expert_queue_rows:
        queue_html = (
            "<h2>Expert Review Queue</h2>"
            '<p class="table-note">These are the regions or stage decisions that should draw expert attention first.</p>'
            + render_table(
                expert_queue_rows,
                ["priority", "stage", "region", "issue", "agent_decision", "expert_action"],
            )
        )
    remaining_html = ""
    if remaining_work_rows:
        remaining_html = (
            "<h2>Remaining Work And Stop Reasons</h2>"
            '<p class="table-note">This separates unfixable/data-limited regions from regions that need a different action family.</p>'
            + render_table(
                remaining_work_rows,
                ["category", "count", "example", "expert_next_step"],
            )
        )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html_escape(title)}</title>
  <link rel="stylesheet" href="../../assets/style.css">
</head>
<body>
<main class="page">
  <section class="topbar">
    <div>
      <div class="eyebrow">{html_escape(eyebrow)}</div>
      <h1>{html_escape(title)}</h1>
      <div class="kv">{meta_rows}</div>
    </div>
    <div>{status_badge}</div>
  </section>

  <section class="summary-grid">{metric_html}</section>

  <section class="expert-summary">
    <h3>Expert summary</h3>
    <p>{html_escape(expert_summary)}</p>
  </section>
  {scope_html}

  {stage_html}

  {queue_html}

  {remaining_html}

  <h2>Structure Overview</h2>
  <section class="three-col">{figure_html}</section>

  <h2>Stage Flow</h2>
  <section class="flow">{flow_html}</section>

  <h2>Priority Region Cards</h2>
  <section class="region-grid">{''.join(region_cards)}</section>

  <h2>QC Before / After</h2>
  {qc_table}

  <h2>Audit And Sessions</h2>
  <ul>{link_html}</ul>

  <section class="footer">
    Generated by CryoForge report prototype builder. Deposited reference or gold models, when displayed, are post hoc benchmark annotations only and are not runtime repair evidence.
  </section>
</main>
</body>
</html>
"""


def write_index(cases: List[Dict[str, object]]) -> None:
    rows = []
    for item in cases:
        report = Path(item["report"])
        rows.append(
            f"""
            <tr>
              <td>{html_escape(item['title'])}</td>
              <td>{html_escape(item['type'])}</td>
              <td>{html_escape(item['status'])}</td>
              <td><a href="{rel(report, OUT_ROOT)}">open report</a></td>
            </tr>
            """
        )
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>CryoForge expert report prototypes</title>
  <link rel="stylesheet" href="assets/style.css">
</head>
<body>
<main class="page">
  <section class="topbar">
    <div>
      <div class="eyebrow">CryoForge report prototype</div>
      <h1>Expert-review report examples</h1>
      <p>Reports are separated into complete sample trajectories and boundary-case cards. Complete reports include stage status, expert-review queues, remaining work, and traceable audit TSV files.</p>
    </div>
    <span class="status green">Prototype v2</span>
  </section>
  <h2>Reports</h2>
  <table>
    <thead><tr><th>Sample</th><th>Case type</th><th>Status</th><th>Report</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>
  <h2>Color legend</h2>
  <table>
    <tr><td><span class="badge accepted">green</span></td><td>Accepted repair</td></tr>
    <tr><td><span class="badge lowconf">yellow</span></td><td>Low-confidence accepted</td></tr>
    <tr><td><span class="badge rollback">orange</span></td><td>Rollback / QC rejected</td></tr>
    <tr><td><span class="badge data">gray</span></td><td>Data-limited / unresolved</td></tr>
    <tr><td><span class="badge manual">purple</span></td><td>Manual review</td></tr>
  </table>
</main>
</body>
</html>
"""
    (OUT_ROOT / "index.html").write_text(html, encoding="utf-8")


def main() -> int:
    if OUT_ROOT.exists():
        shutil.rmtree(OUT_ROOT)
    write_assets()
    cases = [case_8c29(), case_7ar8_complete(), case_7b7u()]
    write_index(cases)
    print(f"Wrote report prototype to {OUT_ROOT}")
    for item in cases:
        print(item["report"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
