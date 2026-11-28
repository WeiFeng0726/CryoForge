#!/usr/bin/env bash
# Local equivalent of the uploaded-model validation commands. Not a repair gate.
set -eo pipefail
role="$1"; runner_root="$2"; model="$3"; map="$4"; resolution="$5"; out="$6"
cd "$out"
tools="$HOME/.local/opt/cryoforge-workstation"
export PHENIX="$tools/phenix-2.0-5936-cuda12"
export PHENIX_PREFIX="$PHENIX"
export OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8 MKL_NUM_THREADS=8
unset PYTHONHOME PYTHONPATH
case "$role" in
  phenix)
    export PATH="$PHENIX/bin:$PATH"
    "$tools/qscore-env/bin/python" - "$PHENIX" > phenix.version.txt <<'PY'
import json, pathlib, sys
records = list((pathlib.Path(sys.argv[1]) / "conda-meta").glob("phenix-2.0.5936-*.json"))
if len(records) != 1:
    raise SystemExit("Expected exactly one Phenix 2.0.5936 package record.")
pkg = json.loads(records[0].read_text())
if (pkg["name"], pkg["version"]) != ("phenix", "2.0.5936"):
    raise SystemExit("Unexpected Phenix package.")
print("Phenix", pkg["version"], pkg["build"])
PY
    phenix.version > phenix-startup.log
    phenix.validation_cryoem "$model" "$map" resolution="$resolution" --json-filename=validation_cryoem.json --overwrite > phenix.txt 2> phenix.stderr.log
    grep -Eq '^Job complete[[:space:]]*$' phenix.txt
    phenix.ramalyze "$model" outliers_only=True --json --json-filename ramalyze.json > ramalyze.log
    phenix.rotalyze "$model" outliers_only=True --json --json-filename rotalyze.json > rotalyze.log
    phenix.cbetadev "$model" outliers_only=True --json --json-filename cbetadev.json > cbetadev.log
    phenix.clashscore "$model" --json --json-filename clashscore.json > clashscore.log
    ;;
  mapq)
    export CRYOFORGE_MAPQ_CMD="$runner_root/external/mapq_cmd.py"
    export PATH="$(dirname "$(realpath "$0")"):$tools/qscore-env/bin:$PATH"
    "$tools/qscore-env/bin/python" "$runner_root/external/run_qscore_mapq.py" --model "$model" --full-map "$map" --resolution "$resolution" --np 8 --outdir "$out/qscore"
    ;;
  *) exit 2 ;;
esac
