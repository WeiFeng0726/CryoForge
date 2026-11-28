#!/usr/bin/env bash
# Single-case launcher for a separately provisioned historical rescue-v1 site.
set -euo pipefail
: "${RUN_ROOT:?Set RUN_ROOT to the newly provisioned job directory}"
: "${TUTORIAL_DIR:?Set TUTORIAL_DIR to the extracted manual directory}"
: "${CF_PYTHON:?Set CF_PYTHON to the absolute runtime Python executable}"
: "${SLURM_JOB_ID:?Submit via Slurm; do not execute on the login node}"
cd -P -- "$RUN_ROOT"
root="$PWD"
helper="$TUTORIAL_DIR/tools/case9w9h.py"
sample="samples/EMD_65777__PDB_9w9h"
idx=$("$CF_PYTHON" - <<'PY'
import hashlib, json, pathlib
p = pathlib.Path.cwd()
if p.name == "cryoforge_functional30_historical_rescue_v1_20261113":
    raise SystemExit("Refusing the published run directory")
for f in ("SUBMISSION.json","ARCHIVED_SOURCE_LOCK.json","ADAPTER_SOURCE_LOCK.json",
          "RESCUE_SOURCE_LOCK.json","case_manifest.tsv","cpu_batch18.py"):
    if not (p/f).is_file():
        raise SystemExit("Missing site deployment component: "+f)
for f in (p/"slurm").glob("phase*.sbatch"):
    roots = [s.split("=",1)[1].strip('"') for s in f.read_text().splitlines() if s.startswith("ROOT=")]
    if roots != [str(p)]:
        raise SystemExit("Site adapter not bound to new root: "+str(f))
rows = json.loads((p/"cohort.json").read_bytes())
hits = [i for i,r in enumerate(rows) if r["pdb"]=="9W9H" and str(r["emd"])=="65777"]
if len(hits)!=1:
    raise SystemExit("Case is absent or duplicated")
ready = json.loads((p/"initializers/9W9H/READY.json").read_bytes())
expected = "b7d03c48ceb7bbe52f2d53e62d6ed6d4534f1b199bcfb73a197a1d3ebb8735d8"
if ready.get("status")!="ready" or ready["model_sha256"]!=expected or hashlib.sha256(pathlib.Path(ready["model"]).read_bytes()).hexdigest()!=expected:
    raise SystemExit("Unverified original initializer")
print(hits[0])
PY
)
[[ ! -e case_status/9W9H && ! -e "$sample/runtime_inputs" && ! -e "$sample/cryoforge_v1_runtime" ]] || {
    echo "Existing case state: do not submit twice or clear previous results." >&2; exit 1; }
mkdir -- .tutorial-9W9H-job
printf '%s\n' "$SLURM_JOB_ID" > .tutorial-9W9H-job/job-id
for group in initial_qc stage1 connectivity_rescue stage23 rescue_final; do
    "$CF_PYTHON" -B "$root/cpu_batch18.py" "$group" "$idx"
    if [[ $group == initial_qc ]]; then
        "$CF_PYTHON" "$helper" inputs "$sample/runtime_inputs"
    fi
done
"$CF_PYTHON" "$helper" result "$root" --zip "$root/9W9H-postQC.zip"
