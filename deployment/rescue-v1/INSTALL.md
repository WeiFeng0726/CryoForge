# Install CryoForge and repair 9W9H

For a local Linux or WSL2 computer without Slurm, use the
[workstation installation guide](LOCAL-INSTALL.md).

This is the **existing-model, single-case** rescue-v1 example. Use a Linux x86-64 Slurm site with shared storage. It runs on CPUs; it does not require a ModelAngelo rebuild, a GPU, an LLM API key, archived repair results, or access to the developers' filesystem. The optional workstation web form is not the compute backend.

## 1. Get the software and make a new environment

Authenticate to this private repository with your own GitHub account. Run the following from a Linux shell on the shared filesystem. Use simple absolute paths without spaces for site installations, inputs and runs.

```bash
git clone --branch private-sync/9w9h-workstation-20261128 https://github.com/WeiFeng0726/CryoForge.git
cd CryoForge
git rev-parse HEAD
export REPO="$(pwd -P)" DEP="$PWD/deployment/rescue-v1"
export WORK="$HOME/cryoforge-9w9h"
mkdir "$WORK"
python3.10 -m venv "$WORK/venv"
export PY="$WORK/venv/bin/python"
export PATH="$WORK/venv/bin:$PATH"
"$PY" -m pip install --upgrade pip
"$PY" -m pip install -r "$DEP/requirements-linux.txt"
"$PY" -m pip install "$REPO"
"$PY" -I "$REPO/scripts/verify_installed_configs.py"
```

If compute nodes cannot access PyPI, download the wheels **on a compatible Linux/Python platform** with `pip download --only-binary=:all: -r requirements-linux.txt setuptools wheel packaging -d WHEELHOUSE`. Install with `--no-index --find-links WHEELHOUSE` for both pip install commands. Build dependencies also need to be in the wheelhouse. A Windows or macOS wheelhouse is not interchangeable. The pinned Python packages include PyTorch; its binary download may be large even for a CPU job.

## 2. Install external tools once per site

Follow the [native installation recipe](site-setup/README.md) for exact MapQ and Xmipp source revisions, the MapQ reporting patch, build settings and integrity checks.

The repository provides the CryoForge drivers, support source archive and registries, three trained checkpoints, case input checks, stage scripts, collector and QC viewer. **It does not redistribute the following vendor tools or grant their licenses.** Install as an authorized user under the vendor terms; a site installation shared read-only by users is sufficient.

| Site setting | Install and verify |
| --- | --- |
| `python` | Absolute path to the scientific virtual environment's **bin/python**, not the environment directory. |
| `phenix` | Obtain [Phenix](https://phenix-online.org/download/); install the Linux distribution (reference: 2.0-5936). Use its installation root with `phenix_env.sh` and its geometry libraries, not a directory containing copied executable links. Requires `phenix.validation_cryoem`, `ramalyze`, `rotalyze`, `cbetadev` and `clashscore` under their `phenix.` names. |
| `chimera`, `mapq_cmd` | Install **UCSF Chimera classic** (reference: 1.19), then install [MapQ](https://github.com/gregdp/mapq) into Chimera's `share/mapq` per its manual. Provide the Chimera root and the separate full path to the MapQ command-line frontend `mapq/mapq_cmd.py`. ChimeraX alone does not provide this backend. |
| `ccpem` | Install the [CCP-EM v1 suite](https://www.ccpem.ac.uk/software/downloads/) (reference: 1.6.0) including `bin/coot-mini-rsr` and its Coot monomer dictionaries. The newer Doppio application alone is not the required executable. |
| `bsoft` | Install [Bsoft](https://bsoft.ws/) for Linux; `bin/blocres` must be executable. |
| `scipion`, `xmipp_build` | Install a [Scipion](https://scipion-em.github.io/docs/) environment and the [Xmipp plugin](https://github.com/I2PC/scipion-em-xmipp). For the historical FSC-Q wrapper, keep the **Xmipp CMake build tree**, not just the plugin UI or a bin-only installation. The reference CPU build uses Release, CUDA/MPI/MATLAB off, linkage to Scipion on, and the Scipion prefix as CMake prefix. Required binaries under `src/xmipp/applications/programs/`: `xmipp_volume_from_pdb`, `xmipp_volume_align`, `xmipp_image_convert`, `xmipp_image_operate`, `xmipp_transform_threshold`, `xmipp_transform_morphology`, `xmipp_pdb_label_from_volume`. Keep matching libraries under `src/xmipp` and `src/xmippCore`. |
| Scheduler | An existing [Slurm](https://slurm.schedmd.com/quickstart.html) CPU partition with `sbatch`, `scontrol`, `squeue`, `sacct`, Bash and GNU coreutils. The full launcher requests one node, 32 CPUs and 128 GiB. The 12-hour request is a scheduler limit, not an expected runtime. The partition must allow it or the operator must specify an appropriate limit. |

Copy the site profile and replace **all eight paths** with installed paths visible to compute nodes. The site profile contains no passwords or tokens.

```bash
cp "$DEP/site.example.json" "$WORK/site.json"
# Edit site.json: in particular, set "python" to the actual value of $PY.
"$PY" -I "$DEP/deploy_9w9h.py" doctor "$WORK/site.json"
```

The doctor checks required programs and imports. Only a completed repair exercises the native toolchains together. Other versions, schedulers or operating systems are not qualified by this example.

## 3. Prepare the experimental inputs

```bash
export EX="$REPO/examples/9W9H"
mkdir "$WORK/maps"
cp "$EX/inputs/initial.pdb" "$EX/inputs/runtime_chain_sequences.fasta" "$WORK/maps/"
"$PY" "$EX/tools/case9w9h.py" inputs "$WORK/maps" --fetch
"$PY" "$DEP/deploy_9w9h.py" priors "$WORK/priors"
```

The first command with `--fetch` downloads the full map and both half maps from [EMD-65777](https://www.ebi.ac.uk/emdb/EMD-65777). The prior downloader retrieves three **version 6** monomer predictions (P28741, Q61771, P70188) from AlphaFold DB. On an offline compute site, transfer the checked files from an online staging machine; the repair checks their hashes again. Only two chains admit placement under the original rule. Do not use the deposited 9W9H coordinates as a prior. The initializer mmCIF and canonical starting PDB are in the repository. Allow space for uncompressed maps, the Python wheel cache and intermediate QC volumes.

## 4. Submit one repair

```bash
cd "$REPO"
export RUN="$WORK/run-01"     # must NOT exist; do not mkdir it
job=$(sbatch --parsable --export=ALL,CF_BOOTSTRAP_PYTHON="$PY" --account=YOUR_ACCOUNT --partition=YOUR_CPU_PARTITION \
  --output="$WORK/9W9H-%j.log" "$DEP/tutorial.sbatch" \
  "$WORK/site.json" "$RUN" "$WORK/maps" "$WORK/priors")
job=${job%%;*}
printf '%s\n' "$job" > "$WORK/job-id"
squeue -j "$job"
sacct -j "$job" --format=JobID,State,Elapsed,ExitCode
```

Add your site QoS option if required. The installer checks the Slurm allocation, newly supplied volumes and initializer. It then writes fresh manifests and hashes and calls the five groups: initial QC, Stage 1, connectivity rescue, Stages 2/3, and final rescue/QC. Follow the job log and `$RUN/case_status/9W9H/*.json`. The deposited reference is fetched **only after final composition**, for a separate retrospective audit; outbound access to RCSB is needed at that point. If a stage is held, keep the run directory and inspect the first failed phase. Do not reset budgets or promote intermediate coordinates.

## 5. Verify, download and open final QC

```bash
"$PY" "$EX/tools/case9w9h.py" result "$RUN"
ls -lh "$RUN/9W9H-postQC.zip"
```

On your computer, from a checkout of the same revision:

```bash
scp YOUR_LOGIN@YOUR_CLUSTER:/absolute/run-01/9W9H-postQC.zip .
python deployment/rescue-v1/view_qc.py 9W9H-postQC.zip 9W9H-result --job YOUR_NUMERIC_JOB_ID
```

Open `9W9H-result/QC.html` in a browser. The report links the final mmCIF, per-residue Q-scores, geometry files, half-map support and Phenix output. Compare the displayed job ID to your scheduler receipt. The viewer fails on a wrong job ID, changed archive member or incomplete stage. A completed run does not mean every candidate edit was accepted.
