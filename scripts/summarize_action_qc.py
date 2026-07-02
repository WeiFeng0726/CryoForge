#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cryoforge_agent.reporting import read_tsv, write_json, summarize_action_qc


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize action-QC results with the canonical fixed denominator.")
    parser.add_argument("--input", nargs="+", required=True, help="One or more benchmark/action QC TSV files.")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--outcome-column", default="", help="Optional explicit outcome column to use, e.g. deployable_outcome or oracle_outcome.")
    parser.add_argument("--stage0-filter", action="store_true", help="Apply formal Stage0 pass-route denominator if route fields are present.")
    args = parser.parse_args()

    rows = []
    for item in args.input:
        rows.extend(read_tsv(Path(item)))
    if args.outcome_column:
        for row in rows:
            row["outcome"] = row.get(args.outcome_column, "")

    out_dir = Path(args.output_dir)
    summary = summarize_action_qc(rows, stage0_filter=args.stage0_filter)
    write_json(out_dir / "canonical_action_qc_summary.json", summary)

    print(f"raw_total={summary['rows']['raw_total']}")
    print(f"repair_action_rows={summary['rows']['repair_action_rows']}")
    print(f"evaluable_repair_action_rows={summary['rows']['evaluable_repair_action_rows']}")
    print(f"strict_row_rate={summary['repair_action_strict_row_rate']:.4f}")
    print(f"strict_sample_mode_rate={summary['sample_mode']['strict_positive_sample_mode_rate']:.4f}")
    print(out_dir / "canonical_action_qc_summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


