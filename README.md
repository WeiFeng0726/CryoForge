# CryoForge staged repair agent

CryoForge is a staged, map-first, reference-aware local repair agent for cryo-EM initial atomic models. This repository snapshot freezes the current agent logic used for the manuscript workflow.

Frozen local release: `2026-07-02`

Core frozen configuration:

- Stage policy: `staged_repair_policy_v4_7_stage0_router_20260607`
- Action registry: `action_registry_v5_1_stage3_sidechain_completion_20260618`
- Registered repair actions: 30

## What Is Included

- `src/cryoforge_agent`: reusable staged triage, QC, policy, reporting and repair-planning code.
- `configs`: frozen stage policy, action registry, QC gate policy and action-selection rules.
- `scripts`: command-line utilities for stage routing, QC-gated panels, training-table construction, summaries and sample download manifest generation.
- `docs`: workflow notes and manuscript supplementary methods drafts.
- `docs/reports`: static expert-review report examples that can be rendered by GitHub Pages.
- `examples/manifests`: tiny template manifests only.

## What Is Not Included

Raw cryo-EM maps, half maps, deposited structures, initial models, repaired model files, trained checkpoint binaries and large benchmark outputs are intentionally excluded. Use the manifest and download scripts to reconstruct a local working dataset from public sources or from your own paths.

The repository does include a small static demonstration report package under
`docs/reports/cryoforge_expert_report_prototype_20260702/`. These files are
intended for documentation only and show how CryoForge reports accepted repairs,
low-confidence/partial repairs, expert-review queues, rollback-protected events
and data-limited stop decisions.

## Stage Overview

- Stage0: sample-mode triage and route prediction.
- Stage1: connectivity, gap, overbuild and upstream interpretation handling.
- Stage2: backbone/local-pose cleanup after Stage1 blockers are cleared or masked.
- Stage3: side-chain completion, rotamer/clash cleanup and residue-level detail repair.
- Stage4: data-limited, unresolved or manual-review handling.
- Stage5: final post-QC reporting and promoted-output indexing.

Runtime decisions use maps, half-map support, geometry, connectivity and legally available prior/reference evidence. Deposited reference structures are used only for post hoc benchmark audit and source-data analysis.

## Quick Start

```powershell
cd cryoforge-agent
python -m pip install -e .
python scripts\validate_configs.py
```

Open the expert-report examples locally:

```powershell
start docs\reports\cryoforge_expert_report_prototype_20260702\index.html
```

If GitHub Pages is enabled for the repository from the `docs/` directory, the
same reports can be linked as:

```text
https://<owner>.github.io/<repo>/reports/cryoforge_expert_report_prototype_20260702/
```

Create a standardized download manifest:

```powershell
python scripts\build_sample_manifest.py `
  --input examples\manifests\example_entries.tsv `
  --output work\sample_manifest.tsv
```

Dry-run downloads without writing map/model files:

```powershell
python scripts\download_benchmark_inputs.py `
  --manifest work\sample_manifest.tsv `
  --output-root data\raw `
  --dry-run
```

## Data Policy

This GitHub-ready folder is code-first. Do not commit raw `.map`, `.mrc`, `.pdb`, `.cif`, `.mmcif`, checkpoint or large run-output files. The `.gitignore` blocks these by default.
