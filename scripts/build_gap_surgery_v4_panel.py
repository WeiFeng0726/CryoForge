#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cryoforge_agent.gap_repair_v4 import build_candidate_plan, classify_gap, qc_contract_for_plan  # noqa: E402
from cryoforge_agent.gap_repair_v4.io import (  # noqa: E402
    classification_to_row,
    plan_to_rows,
    read_tsv,
    write_summary,
    write_tsv,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build Gap Surgery v4 inventory and candidate plan from Stage1 gap rows.")
    parser.add_argument("--input-tsv", required=True, help="Input gap/action/QC table. One row per region or action candidate.")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--prefix", default="gap_surgery_v4")
    parser.add_argument("--dedupe-region", action="store_true", help="Keep one representative row per sample/mode/region.")
    parser.add_argument("--max-candidates-per-generator", type=int, default=6)
    return parser.parse_args()


def region_key(row: dict[str, str]) -> tuple[str, str, str]:
    return (
        row.get("sample_id") or row.get("qc_sample_id") or "",
        row.get("init_mode") or row.get("qc_mode") or "",
        row.get("region_id") or row.get("qc_region_id") or "",
    )


def representative_rows(rows: list[dict[str, str]], dedupe: bool) -> list[dict[str, str]]:
    if not dedupe:
        return rows
    seen: set[tuple[str, str, str]] = set()
    out: list[dict[str, str]] = []
    priority_actions = {
        "LOCAL_BACKBONE_STITCH": 0,
        "SHORT_GAP_POLYALA_BUILD": 1,
        "REF_GUIDED_GAP_BRIDGE_LOWCONF": 2,
        "MISSING_FRAGMENT_BUILD": 3,
        "ANCHOR_TO_ANCHOR_BACKBONE_REBUILD": 4,
    }
    rows_sorted = sorted(rows, key=lambda r: priority_actions.get(r.get("action_name") or r.get("qc_action_name") or "", 99))
    for row in rows_sorted:
        key = region_key(row)
        if key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def main() -> None:
    args = parse_args()
    out_dir = Path(args.output_dir)
    rows = representative_rows(read_tsv(Path(args.input_tsv)), args.dedupe_region)

    classifications = [classify_gap(row) for row in rows]
    plans = [build_candidate_plan(c, max_candidates_per_generator=args.max_candidates_per_generator) for c in classifications]
    contracts = [qc_contract_for_plan(plan) for plan in plans]

    inventory_rows = [classification_to_row(c) for c in classifications]
    plan_rows = []
    for plan, contract in zip(plans, contracts):
        plan_rows.extend(plan_to_rows(plan, contract))

    write_tsv(out_dir / f"{args.prefix}.inventory.tsv", inventory_rows)
    write_tsv(out_dir / f"{args.prefix}.candidate_plan.tsv", plan_rows)
    summary = write_summary(out_dir / f"{args.prefix}.summary.json", classifications, plans)

    md = [
        "# Gap Surgery v4 Panel",
        "",
        f"- Input rows: {len(rows)}",
        f"- Gap regions: {summary['gap_regions']}",
        "",
        "## Gap Classes",
        "",
    ]
    for key, value in summary["gap_class_counts"].items():
        md.append(f"- {key}: {value}")
    md.extend(["", "## Repairability", ""])
    for key, value in summary["repairability_status_counts"].items():
        md.append(f"- {key}: {value}")
    md.extend(["", "## Plan Status", ""])
    for key, value in summary["plan_status_counts"].items():
        md.append(f"- {key}: {value}")
    (out_dir / f"{args.prefix}.summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"Wrote {out_dir / (args.prefix + '.inventory.tsv')}")
    print(f"Wrote {out_dir / (args.prefix + '.candidate_plan.tsv')}")
    print(f"Wrote {out_dir / (args.prefix + '.summary.json')}")


if __name__ == "__main__":
    main()


