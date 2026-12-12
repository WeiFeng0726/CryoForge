# Install CryoForge on a workstation and run 9W9H

## 1. Download and unpack

[Download the workstation installation ZIP](https://github.com/WeiFeng0726/CryoForge/archive/refs/heads/download/workstation-20261130.zip).
This is a source installer: it includes the CryoForge installer, policies,
trained checkpoints, 9W9H starting coordinates and sequence, and result
verification tools. The installer does not bundle licensed vendor binaries or
the maps, and the tutorial does not use cached 9W9H repair results. Do not use
the default branch's ZIP for this tutorial.

Use x86-64 Linux or Windows with WSL2 and an x86-64 Ubuntu distribution. Run all
commands in the Linux shell. For WSL2, put the installation and work files on
the Linux filesystem (for example under `$HOME`), not under `/mnt/c`.
Install Bash, GNU coreutils, Git, unzip and Python 3.12 or 3.10 with its venv
support. On Ubuntu 24.04, for example:

```bash
sudo apt install python3 python3-venv git unzip coreutils
```

Extract the ZIP into an empty parent directory and enter the extracted directory
that contains `pyproject.toml`. The tutorial retains the published CPU
configuration: it requires 32 available logical CPUs and has a 128 GiB
reference allocation. Allow space for uncompressed maps, vendor tool trees,
and intermediate QC volumes. No GPU, LLM key or Slurm is needed for the local
entry point. Do not use this entry point on a cluster login node.

**Recommended: ask Codex to run the commands.** Open the extracted project
in Codex with the Linux shell available. Follow the [three example requests](../../README.md#start-with-codex-recommended)
or the [illustrated manual](../../examples/9W9H/CryoForge_User_Manual.pdf).
Use the bundled `$cryoforge-repair-agent` skill in the project. Do not paste
Codex requests into Bash. The commands below are the manual alternative;
do not repeat a step that Codex has already completed.

## 2. Install the CryoForge environment

```bash
export REPO="$(pwd -P)"
export DEP="$REPO/deployment/rescue-v1"
export EX="$REPO/examples/9W9H"
export WORK="$HOME/cryoforge-9w9h"
mkdir -p "$WORK"
bash "$DEP/install-local.sh" /usr/bin/python3 "$WORK/venv"
export PY="$WORK/venv/bin/python"
```

Keep this shell open. In a new shell only repeat the variable assignments,
not the environment installation or configuration file copy. Use a new
venv path. The installer checks the installed policy files,
dependency consistency, scientific imports and CPU PyTorch. A third argument
can point to an offline wheelhouse containing all dependencies (including the
matching CPU PyTorch wheel, wheel and setuptools). These checks do not run
the repair.

If the system Python does not have `ensurepip` and you cannot install its
venv package, put `uv` on your PATH. The installer can seed the venv with
`uv` when online.

## 3. Install and check native tools

Follow the [native tool recipes](site-setup/README.md). Install Phenix,
UCSF Chimera classic and patched MapQ, CCP-EM v1 with `coot-mini-rsr`, Bsoft,
and the Scipion/Xmipp build tree. The optional workstation preview or
ChimeraX is not a substitute for these tools.

```bash
cp -n "$DEP/site.example.json" "$WORK/site.json"
```

In `site.json`, give each of the eight keys an absolute Linux path without
spaces, including `python` set to the venv Python under `$WORK`. Validate
the configuration with:

```bash
"$PY" "$DEP/deploy_9w9h.py" doctor "$WORK/site.json"
```

The doctor checks native executable paths and Python imports. It does not
prove that every native tool can run successfully on a scientific input.

## 4. Prepare and run 9W9H

```bash
mkdir -p "$WORK/maps" "$WORK/priors"
cp "$EX/inputs/initial.pdb" "$EX/inputs/runtime_chain_sequences.fasta" "$WORK/maps/"
"$PY" "$EX/tools/case9w9h.py" inputs "$WORK/maps" --fetch
"$PY" "$DEP/deploy_9w9h.py" priors "$WORK/priors"
"$PY" "$DEP/local_9w9h.py" "$WORK/site.json" "$WORK/run-01" "$WORK/maps" "$WORK/priors"
```

The input tools fetch and verify the official experimental map, both half
maps and the pinned sequence priors. Intermediate coordinate and QC records
are written in the new run directory. The deposited model is not used during
repair; a separate post hoc audit can require access to RCSB after composition.

Keep the printed `local-...` run ID. If a stage stops, inspect
`run-01/case_status/9W9H` and the first failed phase. Do not delete receipts,
restart the same run directory or present intermediate coordinates as a final
model. No Slurm jobs are submitted by the local launcher.

## 5. Open the new result

After five completed phase groups and verified final QC, the launcher produces
`run-01/9W9H-postQC.zip` and `run-01/result/QC.html`. Open the HTML in a browser
to check this run's ID and download the newly generated `final.cif`. Under WSL2,
you can open the output folder in Windows Explorer with
`explorer.exe "$(wslpath -w "$WORK/run-01/result")"`.

The QC receipt page is not the interactive expert workbench. See the
[workstation guide](../../workstation/README.md) for preview and expert report
export. For a full agent-assisted repair, continue from this verified
checkpoint using the [same project skill](../../.agents/skills/cryoforge-repair-agent/SKILL.md).
The standard launcher does not run that review or overwrite the checkpoint.

**Verification status:** this local launcher is provided for workstation
testing. Installation and input checks are not evidence of a completed
end-to-end 9W9H repair; wait for the run-specific archive and QC before
claiming completion. For a managed cluster, use the separate
[Linux/Slurm guide](INSTALL.md).
