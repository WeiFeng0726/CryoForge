"""9W9H tutorial: fetch official maps, check inputs, or collect a finished job."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import urllib.request
import zipfile

MAPS = {
    "emd_65777.map": "f7c6da36ea872554750f1389e2021a17298745001dce68195c5fd6299d608ad0",
    "emd_65777_half_map_1.map": "33f6b7bb4838de1f2209db09d66c199294780c3d2654ebd3ec753b83cad8d3ec",
    "emd_65777_half_map_2.map": "f94fef19b287f70d9a82916e0479e4987f15e7bd014de02703e5446749809eb1",
}
MODEL = "e4bd5b60bdeb407bc52bf9d22d69608cd1d2d4c3b962bebe037021740ef23c51"
FASTA = "f351ec21e6a03c63776353fdec7a1d27527eab3e93951952835c0cb6b774aeae"
SAMPLE = "samples/EMD_65777__PDB_9w9h"
GROUPS = ["initial_qc", "stage1", "connectivity_rescue", "stage23", "rescue_final"]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(4 << 20), b""):
            h.update(b)
    return h.hexdigest()


def inputs(d, fetch):
    model = d / "initial.pdb"
    if not model.exists():
        model = d / "modelangelo_init_runtime_canonical.pdb"
    for p, expected in [(model, MODEL), (d / "runtime_chain_sequences.fasta", FASTA)]:
        require(sha(p) == expected, "Input mismatch: " + str(p))
    for name, expected in MAPS.items():
        p = d / name
        if fetch and not p.exists():
            branch = "other" if "half" in name else "map"
            url = "https://ftp.ebi.ac.uk/pub/databases/emdb/structures/EMD-65777/" + branch + "/" + name + ".gz"
            with tempfile.TemporaryDirectory(dir=d) as td:
                tmp = Path(td) / name
                with urllib.request.urlopen(url, timeout=120) as resp, gzip.GzipFile(fileobj=resp) as gz, tmp.open("xb") as out:
                    shutil.copyfileobj(gz, out, length=1 << 20)
                require(sha(tmp) == expected, "Downloaded map differs: " + name)
                os.link(tmp, p)
        require(sha(p) == expected, "Input mismatch: " + str(p))
    print("Verified: the starting coordinates, chain FASTA, full map and two half maps.")


def ledger(p):
    return {path: h for h, path in (line.split(maxsplit=1) for line in p.read_text().splitlines() if line.strip())}


def collect(root, dest):
    root = root.resolve()
    case = root / SAMPLE
    r = case / "cryoforge_v1_runtime/unresolved_rescue_v1"
    final = r / "final/CryoForge_postQC_rescue_v1.cif"
    qc = r / "final_qc"
    files = {}
    for g in GROUPS:
        receipt = root / "case_status/9W9H" / (g + ".json")
        obj = read(receipt)
        phases = obj.get("phases", [])
        require(obj.get("status") == "completed" and phases and all(
            i.get("status") == "completed" and i.get("exit_code") == 0 for i in phases
        ), "Incomplete stage group: " + g)
        files["receipts/" + receipt.name] = receipt
        if g == "rescue_final":
            require(phases[-1]["phase"] == "phase20_rescue_final_qc.sbatch", "No final QC receipt")
    require(sha(case / "runtime_inputs/modelangelo_init_runtime_canonical.pdb") == MODEL, "Wrong initial model")
    require(sha(final) == ledger(r / "final/rescue_v1_sha256.tsv").get(str(final)), "Final model differs from composition ledger")
    checks = ledger(r / "final_qc_and_audit_sha256.tsv")
    items = ["qscore/qscore_summary.json", "qscore/qscore_residue_scores.tsv",
             "phenix/validation_cryoem.stdout.log", "residue_geometry/clashscore.json",
             "residue_geometry/ramalyze.json", "residue_geometry/rotalyze.json",
             "halfmap_proxy/residue_halfmap_density_proxy.summary.json"]
    for name in items:
        p = qc / name
        require(p.stat().st_size and sha(p) == checks.get(str(p)), "Missing or changed QC output: " + name)
        files["qc/" + name] = p
    q = read(qc / items[0])
    require(q["status"] == "completed" and q["return_code"] == 0 and Path(q["inputs"]["model"]).resolve() == final,
            "Q-score does not identify this final model")
    clash = read(qc / "residue_geometry/clashscore.json")
    require(Path(clash["model_name"]).resolve() == final, "Clashscore does not identify this final model")
    print("Verified five stage groups, final-model identity and final QC files.")
    print("Final model SHA-256:", sha(final))
    if dest:
        files["final.cif"] = final
        with zipfile.ZipFile(dest, "x", compression=zipfile.ZIP_DEFLATED) as z:
            for name, path in files.items():
                z.write(path, name)
            z.writestr("SHA256SUMS", "".join(sha(f) + "  " + n + "\n" for n, f in files.items()))
        print("Created", dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    s = parser.add_subparsers(dest="cmd", required=True)
    a = s.add_parser("inputs")
    a.add_argument("directory", type=Path)
    a.add_argument("--fetch", action="store_true", help="download missing full-resolution maps")
    a = s.add_parser("result")
    a.add_argument("run_root", type=Path)
    a.add_argument("--zip", type=Path, help="write a new archive; existing files are not replaced")
    args = parser.parse_args()
    if args.cmd == "inputs":
        inputs(args.directory, args.fetch)
    else:
        collect(args.run_root, args.zip)
