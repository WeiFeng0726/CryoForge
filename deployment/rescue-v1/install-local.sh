#!/usr/bin/env bash
set -euo pipefail
umask 077
if [[ $# -lt 2 || $# -gt 3 ]]; then
  echo "Usage: bash install-local.sh /absolute/python3 /absolute/new-venv [/absolute/wheelhouse]" >&2
  exit 2
fi
dep="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd -P -- "$dep/../.." && pwd)"
python="$1"
venv="$2"
[[ "$python" == /* && -x "$python" && "$venv" == /* && ! -e "$venv" && ! -L "$venv" ]] || {
  echo "Use an absolute Python executable and a new absolute environment path." >&2; exit 2;
}
"$python" -c 'import platform,sys; assert sys.platform == "linux" and platform.machine() == "x86_64" and sys.version_info[:2] in [(3,10),(3,12)], "Require Linux x86-64 and Python 3.10 or 3.12"'
wheelhouse=()
if [[ $# -eq 3 ]]; then
  [[ "$3" == /* && -d "$3" ]] || { echo "Wheelhouse must be an existing absolute directory." >&2; exit 2; }
  wheelhouse=(--no-index --find-links "$3")
fi
unset PYTHONHOME PYTHONPATH
export PYTHONNOUSERSITE=1
if "$python" -c 'import ensurepip' 2>/dev/null; then
  "$python" -m venv "$venv"
elif command -v uv >/dev/null && [[ ${#wheelhouse[@]} -eq 0 ]]; then
  uv venv --seed --python "$python" "$venv"
else
  echo "Install Python venv support (Ubuntu: python3-venv), or use uv to seed an online venv." >&2
  exit 2
fi
py="$venv/bin/python"
"$py" -m pip install "${wheelhouse[@]}" 'setuptools>=68' wheel
if [[ ${#wheelhouse[@]} -eq 0 ]]; then
  "$py" -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.6.0'
fi
"$py" -m pip install "${wheelhouse[@]}" --only-binary=:all: -r "$dep/requirements-linux.txt"
"$py" -m pip install "${wheelhouse[@]}" --no-build-isolation --no-deps "$repo"
"$py" -m pip check
"$py" -I "$repo/scripts/verify_installed_configs.py"
"$py" -I -c 'import Bio,gemmi,mrcfile,numpy,pandas,requests,scipy,sklearn,torch,torch_geometric; assert torch.ones(1).item()==1; assert torch.version.cuda is None, "Install the PyTorch CPU wheel"'
printf '\nCryoForge Python verified. Install native tools and run doctor next.\nPython: %s\n' "$py"
