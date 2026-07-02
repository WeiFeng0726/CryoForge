#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Dict, Iterable, List


URL_COLUMNS = [
    "full_map_url",
    "half_map1_url",
    "half_map2_url",
    "pdb_model_url",
    "sequence_url",
    "af_model_url",
    "prior_model_url",
]


def read_table(path: Path) -> List[Dict[str, str]]:
    delimiter = "\t" if path.suffix.lower() in {".tsv", ".tab"} else ","
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter=delimiter))


def write_tsv(path: Path, rows: Iterable[Dict[str, str]], fieldnames: List[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def normalize_emdb_id(value: str) -> str:
    text = str(value or "").strip().upper().replace("EMD_", "EMD-")
    if not text:
        return ""
    if text.startswith("EMD-"):
        suffix = text.split("-", 1)[1]
    else:
        suffix = text
    if suffix.isdigit() and len(suffix) < 4:
        suffix = suffix.zfill(4)
    return f"EMD-{suffix}"


def normalize_pdb_id(value: str) -> str:
    return str(value or "").strip().upper()


def emdb_map_url(emdb_id: str) -> str:
    normalized = normalize_emdb_id(emdb_id)
    if not normalized or "X" in normalized or "Y" in normalized:
        return ""
    suffix = normalized.split("-", 1)[1].lower()
    return f"https://ftp.ebi.ac.uk/pub/databases/emdb/structures/{normalized}/map/emd_{suffix}.map.gz"


def rcsb_cif_url(pdb_id: str) -> str:
    normalized = normalize_pdb_id(pdb_id)
    if not normalized or "X" in normalized or "Y" in normalized:
        return ""
    return f"https://files.rcsb.org/download/{normalized}.cif"


def build_rows(rows: List[Dict[str, str]]) -> List[Dict[str, str]]:
    normalized_rows: List[Dict[str, str]] = []
    for index, row in enumerate(rows, start=1):
        emdb_id = normalize_emdb_id(row.get("emdb_id") or row.get("emdb") or row.get("emd_id") or "")
        pdb_id = normalize_pdb_id(row.get("pdb_id") or row.get("pdb") or "")
        entry_id = str(row.get("entry_id") or row.get("sample_id") or f"{emdb_id}__{pdb_id}" or f"entry_{index}").strip()
        out = {
            "entry_id": entry_id,
            "emdb_id": emdb_id,
            "pdb_id": pdb_id,
            "resolution": str(row.get("resolution") or row.get("resolution_angstrom") or "").strip(),
            "split": str(row.get("split") or row.get("partition") or "").strip(),
            "notes": str(row.get("notes") or "").strip(),
            "full_map_url": str(row.get("full_map_url") or row.get("map_url") or emdb_map_url(emdb_id)).strip(),
            "half_map1_url": str(row.get("half_map1_url") or row.get("half1_url") or "").strip(),
            "half_map2_url": str(row.get("half_map2_url") or row.get("half2_url") or "").strip(),
            "pdb_model_url": str(row.get("pdb_model_url") or row.get("model_url") or rcsb_cif_url(pdb_id)).strip(),
            "sequence_url": str(row.get("sequence_url") or "").strip(),
            "af_model_url": str(row.get("af_model_url") or row.get("reference_model_url") or "").strip(),
            "prior_model_url": str(row.get("prior_model_url") or "").strip(),
        }
        normalized_rows.append(out)
    return normalized_rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a standardized CryoForge sample download manifest.")
    parser.add_argument("--input", required=True, help="Input TSV/CSV with entry_id, emdb_id and pdb_id columns.")
    parser.add_argument("--output", required=True, help="Output manifest TSV.")
    args = parser.parse_args()

    rows = build_rows(read_table(Path(args.input)))
    fieldnames = ["entry_id", "emdb_id", "pdb_id", "resolution", "split", *URL_COLUMNS, "notes"]
    write_tsv(Path(args.output), rows, fieldnames)
    print(f"Wrote {len(rows)} rows to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

