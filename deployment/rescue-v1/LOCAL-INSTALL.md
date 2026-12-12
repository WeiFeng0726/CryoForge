# Install CryoForge and run 9W9H locally

[Workstation ZIP](https://github.com/WeiFeng0726/CryoForge/archive/refs/heads/download/workstation-20261130.zip) · [User manual](../../examples/9W9H/CryoForge_User_Manual.pdf) · [Native software](site-setup/README.md) · [Slurm guide](INSTALL.md)

## 1. Open the workstation package in Codex (recommended)

Use the workstation ZIP, not the default branch's source ZIP. Extract to a
directory without spaces under your Linux home directory. Open the folder
containing `cryoforge`, `pyproject.toml` and `.agents` in Codex with access to
the Linux shell. Follow the [three prompts](../../README.md#start-with-codex-recommended).
The project skill is included. No additional model API key is needed.
Choose one route: do not repeat commands already completed by Codex.

**System requirements.** Use x86-64 Linux or Ubuntu in WSL2, not a cluster
login node. Keep the files on the Linux filesystem, not under `/mnt/c`.
The tutorial needs 32 available logical CPUs. The reference allocation is
128 GiB of memory. Allow storage for the full map, two half maps and intermediate
QC volumes. The standard run does not need a GPU or Slurm.

Use Bash, Python 3.10 or 3.12 with venv support, Git, unzip and GNU coreutils.
On Ubuntu 24.04, if needed:

```bash
sudo apt install python3 python3-venv git unzip coreutils
```

## 2. Install and check

The rest of this guide describes what Codex runs. To use Bash instead,
enter the extracted project directory and **load the command once in each new
shell**. This does not modify your shell profile.

```bash
source ./cryoforge
cryoforge install
```

You can also use `bash ./cryoforge install` directly. The launcher creates
`~/cryoforge-9w9h/venv` and a local `site.json` when missing. It checks Python
packages, policy files and native tools. If Python lacks venv support, the
installer can use `uv` on PATH to seed a new environment online.

**Install native programs separately.** Follow [the setup guide](site-setup/README.md)
for Phenix, classic UCSF Chimera with patched MapQ, CCP-EM v1 with
`coot-mini-rsr`, Bsoft, Scipion and the Xmipp build tree. These tools are
not bundled. The browser preview and ChimeraX cannot replace them.

Inspect the eight paths in `~/cryoforge-9w9h/site.json`. The initial profile
uses the new Python executable, looks for programs on PATH, checks for MapQ
under Chimera, and uses `SCIPION_ENV` and `XMIPP_BUILD` if available. Replace
any remaining placeholders with absolute Linux paths. The doctor must pass:
a nonzero exit after Python installation is not a successful setup. Rerun
`cryoforge install` to recheck; it preserves existing paths and environments.
Use a new work directory if an earlier environment is incomplete.

## 3. Run the standard example

```bash
cryoforge run --example 9W9H
```

The launcher rechecks the workstation before downloading data. It verifies the
bundled ModelAngelo coordinates and sequences, retrieves missing EMD-65777
maps and three sequence-specific priors, and runs the standard workflow in
the foreground. Deposited 9W9H coordinates do not guide edits. The post hoc
audit may need access to RCSB after coordinate assembly.

Keep the printed `local-` ID. Check `~/cryoforge-9w9h/run-01/case_status/9W9H/`
for progress. If a phase stops, inspect that phase and preserve existing records.
The launcher refuses concurrent installs or launches in the same work directory
and never replaces an existing run.

## 4. Verify the report and download coordinates

```bash
cryoforge report --case 9W9H
```

The command checks the local ID, the five phase groups, native QC records,
coordinate hashes and archive. It prints paths to `result/QC.html`,
`result/final.cif` and `9W9H-postQC.zip`. Use `--open` to open the page in a
desktop browser. Select **Download final coordinates (mmCIF)**. Keep the
run directory, including its original records. If the entire result folder
is missing the command can reconstruct it from a verified run. Modified or
incomplete existing results are never silently replaced.

For a separate new attempt select e.g. `--run-name run-02` on **both** run
and report. They default to `run-01`, never an inferred latest result.
Use the same `--work /absolute/path` on all three commands to choose a
different workspace. Use `cryoforge --help` for options.

The standard QC receipt is not the [interactive workbench](../../workstation/README.md).
For a full agent-assisted repair, ask [the same skill](../../.agents/skills/cryoforge-repair-agent/SKILL.md)
to continue from the verified checkpoint. It must keep any further work and
QC separate. Installation tests or a report from a previous case are not
evidence of a new completed repair.
