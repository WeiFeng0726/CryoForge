from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Mapping, Sequence

from .types import GapCandidatePlan, GapClassification, GapQCContract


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
        for col in row:
            if col not in seen:
                seen.add(col)
                columns.append(col)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, delimiter="\t", extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in columns})


def classification_to_row(c: GapClassification) -> dict[str, object]:
    row: dict[str, object] = {
        "sample_id": c.sample_id,
        "init_mode": c.init_mode,
        "region_id": c.region_id,
        "chain_id": c.chain_id,
        "start_residue": c.start_residue,
        "end_residue": c.end_residue,
        "gap_class": c.gap_class,
        "repairability_status": c.repairability_status,
        "confidence_label": c.confidence_label,
        "primary_strategy": c.primary_strategy,
        "classification_reasons": ";".join(c.reasons),
    }
    row.update({f"evidence_{key}": value for key, value in c.evidence.items()})
    return row


def plan_to_rows(plan: GapCandidatePlan, contract: GapQCContract) -> list[dict[str, object]]:
    rows = []
    for step in plan.steps:
        rows.append(
            {
                "sample_id": plan.sample_id,
                "init_mode": plan.init_mode,
                "region_id": plan.region_id,
                "gap_class": plan.gap_class,
                "repairability_status": plan.repairability_status,
                "confidence_label": plan.confidence_label,
                "primary_strategy": plan.primary_strategy,
                "plan_status": plan.plan_status,
                "deferred_reason": plan.deferred_reason,
                "step_order": step.step_order,
                "step_name": step.step_name,
                "step_kind": step.step_kind,
                "action_name": step.action_name,
                "expected_output": step.expected_output,
                "rationale": step.rationale,
                "max_candidates": step.max_candidates,
                "qc_contract_name": contract.contract_name,
                "qc_hard_gates": ";".join(contract.hard_gates),
                "qc_primary_success_metrics": ";".join(contract.primary_success_metrics),
                "qc_acceptance_labels": ";".join(contract.acceptance_labels),
                "qc_rollback_labels": ";".join(contract.rollback_labels),
            }
        )
    return rows


def write_summary(path: Path, classifications: Sequence[GapClassification], plans: Sequence[GapCandidatePlan]) -> dict[str, object]:
    summary = {
        "gap_regions": len(classifications),
        "gap_class_counts": dict(Counter(c.gap_class for c in classifications)),
        "repairability_status_counts": dict(Counter(c.repairability_status for c in classifications)),
        "confidence_label_counts": dict(Counter(c.confidence_label for c in classifications)),
        "plan_status_counts": dict(Counter(p.plan_status for p in plans)),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary

