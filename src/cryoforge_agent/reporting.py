from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Sequence, Tuple

from .qc_policy import outcome_label, is_strict_positive, is_review_positive, is_non_evaluable, training_label
from .stage_policy import REPAIR_ACTIONS, ROUTE_PREFLIGHT_ACTIONS, is_formal_stage0_pass


def read_tsv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [{k: "" if v is None else v for k, v in row.items()} for row in csv.DictReader(handle, delimiter="\t")]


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


def sample_key(row: Mapping[str, object]) -> Tuple[str, str]:
    return str(row.get("sample_id", "") or ""), str(row.get("init_mode", "") or row.get("mode", "") or "")


def region_key(row: Mapping[str, object]) -> Tuple[str, str, str]:
    sample_id, init_mode = sample_key(row)
    return sample_id, init_mode, str(row.get("region_id", "") or row.get("region_key", "") or "")


def _safe_rate(num: int, den: int) -> float:
    return 0.0 if den == 0 else num / den


def _positive_sets(rows: Iterable[Mapping[str, object]]) -> Dict[str, set]:
    strict_samples, review_samples = set(), set()
    strict_regions, review_regions = set(), set()
    evaluable_samples, evaluable_regions = set(), set()
    for row in rows:
        label = outcome_label(row)
        if is_non_evaluable(label) or label == "not_executed":
            continue
        skey = sample_key(row)
        rkey = region_key(row)
        evaluable_samples.add(skey)
        evaluable_regions.add(rkey)
        if is_strict_positive(label):
            strict_samples.add(skey)
            strict_regions.add(rkey)
        if is_review_positive(label):
            review_samples.add(skey)
            review_regions.add(rkey)
    return {
        "strict_samples": strict_samples,
        "review_samples": review_samples,
        "strict_regions": strict_regions,
        "review_regions": review_regions,
        "evaluable_samples": evaluable_samples,
        "evaluable_regions": evaluable_regions,
    }


def summarize_action_qc(rows: List[Mapping[str, object]], stage0_filter: bool = False) -> Dict[str, object]:
    if stage0_filter:
        rows = [row for row in rows if is_formal_stage0_pass(str(row.get("stage0_route_class", "") or row.get("route_class", "")))]

    repair_rows = [row for row in rows if str(row.get("action_name", "") or "") in REPAIR_ACTIONS]
    route_rows = [row for row in rows if str(row.get("action_name", "") or "") in ROUTE_PREFLIGHT_ACTIONS]
    evaluable_repair_rows = [
        row for row in repair_rows
        if outcome_label(row) not in {"not_executed", "preflight_masked", "stage_ineligible", "upstream_blocked"}
    ]

    positives = _positive_sets(evaluable_repair_rows)
    outcome_counts = Counter(outcome_label(row) for row in repair_rows)
    training_counts = Counter(training_label(row) for row in repair_rows)
    by_action = defaultdict(Counter)
    for row in repair_rows:
        by_action[str(row.get("action_name", "") or "")][outcome_label(row)] += 1

    strict_row_n = sum(1 for row in evaluable_repair_rows if is_strict_positive(outcome_label(row)))
    review_row_n = sum(1 for row in evaluable_repair_rows if is_review_positive(outcome_label(row)))

    return {
        "policy": {
            "denominator": "repair actions only; route/preflight reported separately; not_executed excluded from evaluable rates",
            "stage0_filter_applied": stage0_filter,
        },
        "rows": {
            "raw_total": len(rows),
            "repair_action_rows": len(repair_rows),
            "route_preflight_rows": len(route_rows),
            "evaluable_repair_action_rows": len(evaluable_repair_rows),
        },
        "outcome_counts_repair_actions": dict(outcome_counts),
        "training_label_counts_repair_actions": dict(training_counts),
        "repair_action_strict_positive_rows": strict_row_n,
        "repair_action_strict_or_mixed_rows": review_row_n,
        "repair_action_strict_row_rate": _safe_rate(strict_row_n, len(evaluable_repair_rows)),
        "repair_action_strict_or_mixed_row_rate": _safe_rate(review_row_n, len(evaluable_repair_rows)),
        "region": {
            "evaluable_regions": len(positives["evaluable_regions"]),
            "strict_positive_regions": len(positives["strict_regions"]),
            "strict_or_mixed_regions": len(positives["review_regions"]),
            "strict_positive_region_rate": _safe_rate(len(positives["strict_regions"]), len(positives["evaluable_regions"])),
            "strict_or_mixed_region_rate": _safe_rate(len(positives["review_regions"]), len(positives["evaluable_regions"])),
        },
        "sample_mode": {
            "evaluable_sample_modes": len(positives["evaluable_samples"]),
            "strict_positive_sample_modes": len(positives["strict_samples"]),
            "strict_or_mixed_sample_modes": len(positives["review_samples"]),
            "strict_positive_sample_mode_rate": _safe_rate(len(positives["strict_samples"]), len(positives["evaluable_samples"])),
            "strict_or_mixed_sample_mode_rate": _safe_rate(len(positives["review_samples"]), len(positives["evaluable_samples"])),
        },
        "by_action_outcome_counts": {action: dict(counter) for action, counter in sorted(by_action.items())},
    }


