#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import shutil
import time
import urllib.request
from pathlib import Path
from typing import Dict, Iterable, List
from urllib.parse import urlparse


DOWNLOAD_COLUMNS = [
    "full_map_url",
    "half_map1_url",
    "half_map2_url",
    "pdb_model_url",
    "sequence_url",
    "af_model_url",
    "prior_model_url",
]


def read_tsv(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def write_tsv(path: Path, rows: Iterable[Dict[str, str]], fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def filename_from_url(url: str, fallback: str) -> str:
    parsed = urlparse(url)
    name = Path(parsed.path).name
    return name or fallback


def download_one(url: str, destination: Path, timeout: int, dry_run: bool, skip_existing: bool) -> str:
    if not url:
        return "missing_url"
    if destination.exists() and skip_existing:
        return "exists"
    if dry_run:
        return "dry_run"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=timeout) as response, destination.open("wb") as handle:
        shutil.copyfileobj(response, handle)
    return "downloaded"


def main() -> int:
    parser = argparse.ArgumentParser(description="Download public benchmark inputs from a CryoForge sample manifest.")
    parser.add_argument("--manifest", required=True, help="TSV produced by build_sample_manifest.py.")
    parser.add_argument("--output-root", required=True, help="Local output directory. This directory should stay untracked.")
    parser.add_argument("--max-entries", type=int, default=0, help="Optional maximum number of entries to process.")
    parser.add_argument("--timeout", type=int, default=120, help="Per-file download timeout in seconds.")
    parser.add_argument("--sleep", type=float, default=0.0, help="Optional pause between downloads.")
    parser.add_argument("--dry-run", action="store_true", help="Print and record planned downloads without writing files.")
    parser.add_argument("--skip-existing", action="store_true", default=True, help="Skip files already present.")
    args = parser.parse_args()

    manifest = read_tsv(Path(args.manifest))
    if args.max_entries > 0:
        manifest = manifest[: args.max_entries]

    output_root = Path(args.output_root)
    resolved_rows: List[Dict[str, str]] = []
    for row in manifest:
        entry_id = str(row.get("entry_id") or "entry").strip()
        entry_dir = output_root / entry_id
        resolved = dict(row)
        for column in DOWNLOAD_COLUMNS:
            url = str(row.get(column) or "").strip()
            path_column = column.replace("_url", "_path")
            fallback = f"{column.replace('_url', '')}.dat"
            destination = entry_dir / filename_from_url(url, fallback)
            status = download_one(url, destination, args.timeout, args.dry_run, args.skip_existing)
            resolved[f"{column}_download_status"] = status
            resolved[path_column] = "" if status == "missing_url" else str(destination)
            if args.sleep and status == "downloaded":
                time.sleep(args.sleep)
        resolved_rows.append(resolved)

    fieldnames = list(dict.fromkeys([*manifest[0].keys(), *DOWNLOAD_COLUMNS, *[c.replace("_url", "_path") for c in DOWNLOAD_COLUMNS], *[f"{c}_download_status" for c in DOWNLOAD_COLUMNS]])) if manifest else []
    out_manifest = output_root / "download_manifest.resolved.tsv"
    if fieldnames:
        write_tsv(out_manifest, resolved_rows, fieldnames)
    print(f"Processed {len(resolved_rows)} entries; resolved manifest: {out_manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

