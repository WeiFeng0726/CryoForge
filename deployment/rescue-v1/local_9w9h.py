"""Launch one fresh 9W9H tutorial on a Linux or WSL2 workstation, without Slurm."""
import argparse
import os
import platform
import secrets
from pathlib import Path
import subprocess
import sys

from deploy_9w9h import EX, deploy, label, site


def check_workstation():
    if sys.platform != "linux" or platform.machine() != "x86_64":
        raise ValueError("The tutorial runtime requires Linux x86-64 (native or WSL2).")
    if any(os.getenv(k) for k in ("SLURM_JOB_ID", "SLURM_JOB_NODELIST")):
        raise ValueError("Use tutorial.sbatch inside a Slurm allocation.")
    if len(os.sched_getaffinity(0)) < 32:
        raise ValueError("The unchanged tutorial requires 32 available logical CPUs.")
    if os.getenv("CF_LOCAL_RUN_ID"):
        raise ValueError("Start a new standalone run from a clean shell.")


def standalone_environment():
    check_workstation()
    for k in ("PYTHONHOME", "PYTHONPATH", "MAP_AGENT_SUITE_ROOT", "MAP_AGENT_CODE_ROOT"):
        os.environ.pop(k, None)
    run_id = "local-" + secrets.token_hex(6)
    os.environ.update(CF_LOCAL_RUN_ID=run_id, PYTHONNOUSERSITE="1", CUDA_VISIBLE_DEVICES="")
    os.umask(0o077)
    return run_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("site", "run", "maps", "priors"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    run_id = standalone_environment()
    root = label(args.run.absolute())
    if root.exists() or root.is_symlink():
        parser.error("Choose a new run directory. Existing state is never reused.")
    config, executables = site(args.site)
    deploy(root, config, executables, args.maps.resolve(), args.priors.resolve())
    print("Local run ID:", run_id, flush=True)
    subprocess.run(["bash", str(EX / "tools/run_9w9h.sbatch")],
                   env=dict(os.environ, RUN_ROOT=str(root), TUTORIAL_DIR=str(EX),
                            CF_PYTHON=str(config["python"])), check=True)
    subprocess.run([str(config["python"]), "-B", str(Path(__file__).with_name("view_qc.py")),
                    str(root / "9W9H-postQC.zip"), str(root / "result"),
                    "--job", run_id], check=True)


if __name__ == "__main__":
    main()
