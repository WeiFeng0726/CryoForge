#!/usr/bin/env bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=32
#SBATCH --mem=128G
#SBATCH --time=12:00:00
set -euo pipefail
umask 077
[[ $# -eq 4 ]] || { echo "Usage: sbatch tutorial.sbatch SITE_JSON NEW_RUN MAP_CACHE AF_CACHE" >&2; exit 2; }
repo="$(pwd -P)"
dep="$repo/deployment/rescue-v1"
[[ -f "$dep/deploy_9w9h.py" && ! -e "$2" ]] || { echo 'Submit from your checkout; choose a new job directory.' >&2; exit 2; }
export TUTORIAL_DIR="$repo/examples/9W9H" RUN_ROOT="$2" PYTHONNOUSERSITE=1
unset PYTHONPATH PYTHONHOME MAP_AGENT_SUITE_ROOT MAP_AGENT_CODE_ROOT
bootstrap="${CF_BOOTSTRAP_PYTHON:-python3}"
if ! command -v "$bootstrap" >/dev/null; then
  echo "Set CF_BOOTSTRAP_PYTHON to the absolute installed Python and export it with sbatch." >&2
  exit 127
fi
CF_PYTHON=$("$bootstrap" -c 'import json,sys;print(json.load(open(sys.argv[1]))["python"])' "$1")
export CF_PYTHON
[[ "${SLURM_CPUS_PER_TASK:-0}" -ge 32 ]] || { echo 'Requires at least 32 allocated CPUs.' >&2; exit 2; }
"$CF_PYTHON" -I "$dep/deploy_9w9h.py" prepare "$1" "$2" "$3" "$4"
exec bash "$TUTORIAL_DIR/tools/run_9w9h.sbatch"
