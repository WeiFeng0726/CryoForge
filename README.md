# CryoForge

**[Open the review workspace](https://weifeng0726.github.io/CryoForge/)** · [Five expert reports](https://weifeng0726.github.io/CryoForge/#examples) · [Nine-case blinded reader study](https://weifeng0726.github.io/CryoForge/blind/#cases)

## Download and install

**[Download the workstation ZIP](https://github.com/WeiFeng0726/CryoForge/archive/refs/heads/download/workstation-20261130.zip)** · [User manual (PDF, 7 pages)](https://github.com/WeiFeng0726/CryoForge/blob/download/workstation-20261130/examples/9W9H/CryoForge_User_Manual.pdf) · [Terminal instructions](https://github.com/WeiFeng0726/CryoForge/blob/download/workstation-20261130/deployment/rescue-v1/LOCAL-INSTALL.md) · [Slurm guide](https://github.com/WeiFeng0726/CryoForge/blob/private-sync/9w9h-workstation-20261128/deployment/rescue-v1/INSTALL.md)

For the **9W9H example**, use the workstation ZIP above, not the default branch's source ZIP. Use x86-64 Linux or Ubuntu under WSL2. The local example requires 32 available logical CPUs; the reference configuration uses 128 GiB of memory. [Native tools](https://github.com/WeiFeng0726/CryoForge/blob/download/workstation-20261130/deployment/rescue-v1/site-setup/README.md) are installed separately.

### Using Codex (recommended)

Open the extracted folder containing `pyproject.toml` in Codex with access to the Linux shell. The [CryoForge skill](.agents/skills/cryoforge-repair-agent/SKILL.md) is included. Enter these requests **in Codex, not in Bash**, one at a time. No separate skill installation is needed.

1. **Set up and check the workstation.** Resolve any missing prerequisites before Step 2.

   > `$cryoforge-repair-agent Set up CryoForge locally for 9W9H. Check the native tools, list anything missing and stop before repair.`

2. **Run the standard example.** Match the local run ID in `QC.html` to the launch ID before downloading the coordinates.

   > `$cryoforge-repair-agent Run the standard 9W9H example locally. Verify the inputs, show progress and give me this run's QC report, final.cif and ZIP.`

3. **For a full agent-assisted repair**, continue in the same session. The standard launcher does not perform this review on its own.

   > `$cryoforge-repair-agent Continue from this verified checkpoint. Review residual gaps and geometry, assess the whole model, repeat QC and compare the selected final model with the original input.`

The standard example can also run from Bash without Codex. Choose one route to avoid duplicate runs. The browser preview does not launch a repair. A successful installation check is not a completed repair.

**See an example result:** open the [9W9H expert report](https://weifeng0726.github.io/CryoForge/report.html#9W9H). Page 6 of the manual shows the archived report at chain B, residues 159–162. Your local `QC.html` records your own run.

### Terminal alternative

**Codex is recommended.** Existing Codex users do not need a separate model API
key. For manual use, open Bash at the root of the **workstation ZIP** and run
`source ./cryoforge` once per shell. Run each command separately, in order:

```bash
cryoforge install
cryoforge run --example 9W9H
cryoforge report --case 9W9H
```

If setup lists missing tools, configure `~/cryoforge-9w9h/site.json` and repeat
`cryoforge install` before running the example. Use `--open` on the report
command to open the QC page. Without Codex, another terminal-capable assistant
can follow the same commands; this is not a built-in model API integration.

## Overview

**CryoForge is an evidence-gated local repair framework for cryo-EM initial atomic models.**

CryoForge is designed for the stage after an initial model has been generated or
refined by tools such as ModelAngelo, CryoAtom, PHENIX-based workflows or other
map-to-model pipelines. Rather than rebuilding a structure from scratch,
CryoForge identifies local model defects, triages their repairability, applies
stage-specific legal repair actions, and promotes only edits that pass map-,
geometry- and safety-aware post-action QC.

The central goal of CryoForge is to make post-builder cryo-EM model correction
**auditable**: every accepted edit, rollback, unresolved region and manual-review
recommendation is recorded with structured evidence.

Frozen release date: `2026-07-02`

### Staged repair

Cryo-EM initial models often contain residual local defects that are difficult to
handle with a single global refinement step. These include fragmented backbone
traces, missing short segments, unsupported overbuilt fragments, local backbone
misplacement, side-chain incompleteness, rotamer/clash defects and data-limited
weak-density regions.

CryoForge treats local model repair as a staged decision process:

1. **Stage0: input and route triage**  
   Determine whether a model is suitable for local repair, requires upstream or
   global recovery, contains no actionable local target, or should enter
   data-limited/manual-review handling.

2. **Stage1: upstream interpretation and connectivity triage**  
   Triage gap/connectivity defects, missing short segments, overbuilt-like
   fragments and scope-expanded regions before lower-level refinement.

3. **Stage2: backbone and local-pose cleanup**  
   Apply conservative backbone/local-pose actions only after Stage1 blockers are
   resolved or masked.

4. **Stage3: residue-level detail repair**  
   Complete or regularize side chains, rotamers and local clashes under strict
   post-QC.

5. **Stage4: data-limited and manual-review handling**  
   Mark regions that should not be forced into density, including weak-density,
   ambiguous or unsupported regions.

CryoForge does not assume that every low-quality region should be rebuilt. A
region may be detected as suspicious but still be classified as data-limited,
unsafe for automatic repair or requiring expert review.

![CryoForge staged repair workflow](docs/assets/fig2a_cryoforge_workflow.png)

*Schematic overview of the staged CryoForge workflow. Candidate regions are
detected from residue-level evidence, routed through stage-specific repair
policies, filtered by QC gates and summarized in expert-facing reports.*

## Key design principles

- **Map-first runtime decisions**  
  Runtime repair decisions use map support, half-map consistency, geometry,
  connectivity, sequence information when available and permitted structural
  priors when locally compatible with the map.

- **Deposited references are post hoc only**  
  Deposited or benchmark reference models are used only for offline evaluation
  and audit. They are not used to select or promote runtime repair actions.

- **Stage-specific legality masks**  
  Each action is only allowed when its required inputs, backend, region type and
  safety conditions are satisfied.

- **Rollback-protected execution**  
  Candidate edits that worsen local evidence, geometry or neighborhood stability
  are rejected and do not overwrite the protected model.

- **Expert-facing reporting**  
  CryoForge reports what was fixed, what was accepted with low confidence, what
  was rolled back, what remains unresolved and which regions require expert
  inspection.

## What do I need if I already have an initial model?

CryoForge is a post-builder repair framework. If you already have an initial
atomic model, the recommended input package is:

| Input | Required? | Role |
| --- | --- | --- |
| Initial model (`.cif` / `.pdb`) | Required | Structure to triage and repair. |
| Full cryo-EM map (`.mrc` / `.map`) | Required | Primary runtime evidence for local model support. |
| Half maps | Strongly recommended | Used to separate repeatable signal from overfitting/noise. |
| Sequence FASTA | Recommended when available | Enables sequence-aware gap filling and residue identity checks. |
| AF/PDB/prior model | Optional | Used only as a permitted prior when locally compatible with the map. |
| Sample-level QC table | Required by current public scripts | Q-score/FSC-Q reliability, geometry, clash and connectivity summaries. |
| Region-candidate table | Required by current public scripts | Candidate repair windows, error subtype, repairability and map-support labels. |

The current public repository exposes the staged decision, QC, reporting and
manifest interfaces. Full end-to-end repair on a new structure also requires
local installation of the relevant external backends, such as model-building,
map-validation, geometry-validation and refinement tools.

## Repository contents

```text
configs/
  Frozen stage policies, action registry, QC gates and action-selection rules.

src/cryoforge_agent/
  Core staged routing, legality masks, QC policies, reporting utilities and
  repair-planning code.

scripts/
  Command-line utilities for manifest construction, stage routing, QC-gated
  panels, action-QC summaries, training-table construction, Codex skill
  installation and expert-report generation.

.agents/skills/cryoforge-repair-agent/
  One project skill for setup, standard repair, follow-up review and reporting.

docs/
  Workflow notes, supplementary methods drafts and static expert-report examples.

examples/manifests/
  Minimal template manifests for reconstructing local datasets.
```

## Developer installation (main branch)

For development and prepared-evidence tests, install the Python package below.
This is not the workstation installer for the 9W9H tutorial.

```bash
git clone https://github.com/WeiFeng0726/CryoForge.git
cd CryoForge
python -m pip install -e .
python scripts/validate_configs.py
```

For use outside this project only, you can copy the same skill to your
personal Codex skills directory. Skip this if you use the project skill.

```bash
python scripts/install_codex_skill.py
```

After restarting or reloading Codex skills, the agent skill can be invoked as:

```text
$cryoforge-repair-agent
```

The Python package provides executable policies, schemas and utilities. The
Codex skill provides the supervisory layer: stage routing, evidence hierarchy,
repairability logic, action legality, QC/rollback rules and expert-reporting
requirements.

## Minimal workflow

The commands below illustrate manifest construction, configuration validation
and dry-run utilities. Full repair execution requires locally available cryo-EM
maps, initial models, QC outputs and configured repair backends.

Create a local sample manifest:

```bash
python scripts/build_sample_manifest.py \
  --input examples/manifests/example_entries.tsv \
  --output work/sample_manifest.tsv
```

Dry-run input reconstruction:

```bash
python scripts/download_benchmark_inputs.py \
  --manifest work/sample_manifest.tsv \
  --output-root data/raw \
  --dry-run
```

Run Stage0 triage on a prepared manifest:

```bash
python scripts/run_stage0_triage.py \
  --manifest work/sample_manifest.tsv \
  --output work/stage0_routes.tsv
```

Summarize action-QC outcomes:

```bash
python scripts/summarize_action_qc.py \
  --input work/action_qc.tsv \
  --output work/action_qc_summary.json
```

Generate example expert-review reports:

```bash
python scripts/build_cryoforge_expert_report_prototypes.py
```

Run a prepared-evidence Stage0 demo:

```bash
python scripts/run_stage0_triage.py \
  --frozen-sample-modes examples/prepared_evidence/example_frozen_sample_modes.tsv \
  --sample-metrics examples/prepared_evidence/example_sample_metrics.tsv \
  --region-candidates examples/prepared_evidence/example_region_candidates.tsv \
  --output-dir work/demo_stage0
```

Inspect the Stage0 route output:

```bash
cat work/demo_stage0/stage0_summary.json
cat work/demo_stage0/stage0_sample_modes.tsv
```

This demo shows the public CryoForge interface for prepared evidence tables. In
a real run, the paths and QC fields in the example TSV files should be replaced
with evidence generated from the user's own map, half maps, initial model,
sequence/prior files and local validation tools.

The example intentionally includes multiple route types: Stage1
connectivity/gap cases, a Stage2 backbone/local-pose case and a conservative
selector-audit/data-limited boundary case.

## Expert-report examples

- **[View the five expert reports](https://weifeng0726.github.io/CryoForge/#examples)** to compare initial and post-QC models against experimental density and inspect repaired and unresolved regions: [9VJ4](https://weifeng0726.github.io/CryoForge/report.html#9VJ4), [9W9H](https://weifeng0726.github.io/CryoForge/report.html#9W9H), [9LL0](https://weifeng0726.github.io/CryoForge/report.html#9LL0), [9V3V](https://weifeng0726.github.io/CryoForge/report.html#9V3V) and [37IB](https://weifeng0726.github.io/CryoForge/report.html#37IB).
- **[Open the nine-case blinded reader study](https://weifeng0726.github.io/CryoForge/blind/#cases)** to compare Models A, B and C across all nine cases. Complete [one overall assessment](https://weifeng0726.github.io/CryoForge/blind/#assessment) across six dimensions and export a single CSV.

No installation or sign-in is required. Scores stay in your browser and are not submitted automatically.

**Offline option:** [Download the expert review workspace](https://github.com/WeiFeng0726/CryoForge/releases/download/expert-review-workspace-v1/CryoForge-Review-Workspace.zip), extract the ZIP and open `index.html` in Chrome or Edge. [Workspace guide and original-resolution map downloads](docs/reports/README.md).

## Data policy

This repository is code-first. Raw cryo-EM maps, half maps, deposited structures,
large initial/repaired model sets, trained checkpoint binaries and
benchmark-scale run outputs are not included.

Small static demonstration reports are included for documentation and review
purposes. Deposited reference models displayed in the reports are post hoc audit
annotations only and are not runtime repair evidence.

## Relationship to initial model builders

CryoForge is not intended to replace initial model builders. It is designed to
complement them by analyzing and repairing residual local defects after model
generation.

It can be applied to initial models from different sources, including
sequence-aware and sequence-free workflows, provided that the required map,
model, sequence/prior and QC evidence are available.

## Citation

A manuscript describing CryoForge is in preparation.

If you use this repository or the staged repair framework, please cite the
associated manuscript once available.

## License

This repository is currently released for review. A formal open-source license
will be added with the final public release.
