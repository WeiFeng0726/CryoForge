# CryoForge workstation source

This directory contains the local web client, FastAPI server and diagnostic worker entry point. No original databases, uploads, native map files or result archives are distributed. The example catalog starts empty. Install frontend dependencies from the pnpm lockfile and run pnpm run build here. The Python server can serve the built frontend on loopback:

    python -m pip install -r backend/requirements.txt gemmi
    python -m uvicorn backend.app:app --host 127.0.0.1 --port 8026

This starts a preview. It can save a submitted task; it does not run the full scientific repair. The separate diagnostic configuration launched by scripts/serve-workstation.py needs a matched runtime with the original source manifest. Native maps and case-specific sequence files for optional desktop exports must be installed separately in native-maps/ and case-sequences/. The special historical continuation publisher must not be treated as a general 9W9H job backend.

## Optional whole-model review

Use the [companion Codex skill](../.agents/skills/cryoforge-whole-model-review/SKILL.md)
after an explicitly authorized CryoForge run with a verified post-QC endpoint.
Open the checkout in Codex to make the repository-scoped skill available. This
is an expert-led optional pass, not a new automatic stage or a reason to overwrite
the original post-QC model. Install and license Phenix separately if using its
real-space refinement, and install the native validation tools (including MapQ
for Q-score) as described in the [deployment guide](../deployment/rescue-v1/INSTALL.md).
Keep the experimental full map and both registered half maps available. Do not
use deposited coordinates during review or fitting.

The standard workstation can export an interactive, standalone comparison from
an evaluated coordinate-only proposal. The browser report needs WebGL but no
worker, server or network. Its bundled density preview is for visualization; QC
uses the original registered maps. The installer archive includes a prebuilt
`workstation/dist`. For a source checkout run `pnpm install --frozen-lockfile`
and `pnpm run build` inside `workstation` first.

From `workstation`, in a Python environment with the exporter dependencies:

```sh
python -m pip install gemmi mrcfile numpy scipy
python scripts/export_global_refinement_report.py \
  --baseline /path/to/CryoForge_postQC.cif --full-map /path/to/full.map \
  --run /path/to/evaluated-proposal --dist dist \
  --case CASE --title "Case title" --emd EMD-0000 --output CASE-expert-report.html
```

Use a new output name. The exporter consumes evaluated artifacts; it does not
fit or validate coordinates. The proposal directory must contain
`global_candidate.cif`, `result.json`, `input-lock.json`,
`coordinate-audit.json`, `map-qc.json`, `paired_local_density.tsv`, and
`peptide_distances.tsv`. Endpoint and map hashes in the receipts must match.
Both `native/parent` and `native/candidate` must contain the bound
`validation_input.cif` and `validation_input.input.json`, native validator
outputs under `native_qc/`, and the Q-score summary and residue TSV under
`qscore/`. See the field usage in the
[exporter](scripts/export_global_refinement_report.py) when adapting another QC
runner. This export is not proof that any candidate passed a release QC rule.
