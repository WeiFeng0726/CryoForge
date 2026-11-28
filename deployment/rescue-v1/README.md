# Rescue-v1: source snapshot for private review

This directory contains the case driver, stage and post-QC adapters, and Slurm templates used in the historical 9W9H workflow. Templates from the named run were checked against the original source manifests before replacing site-specific paths. The three inference weight files were checked against the model files referenced by that run. See the per-file SHA-256 records in ../SYNC_PROVENANCE.json.

The root Python package installs policy and reporting utilities. It does not install this scientific runtime. The manual, case inputs and collection tools are in ../../examples/9W9H. Do not use a manuscript model as the output of a new task.

## Site installation boundary

The render_templates.py script renders sources into a new Linux directory. Supply a JSON object containing absolute paths for RUN_ROOT, PROJECT_DATA, SITE_STORAGE, TOOLS_HOME, and simple identifiers for SITE_USER and SLURM_ACCOUNT. No credentials belong in these settings. The files under backends/ are source adapters, not vendor software. Staging them alone does not install the tools at the locations expected by the phase scripts.

Before running the launcher, a site administrator must provision the native tools and project-side dependencies, confirm the model and registry locations, supply the routing, action and validator environments, and produce the site-specific source locks, cohort and submission manifests, and case/initializer readiness records from verified inputs. This snapshot is not a portable installer for those steps. The historical drivers also enforce Slurm compute-node and allocation requirements. Do not weaken these checks, synthesize completion receipts, reuse an earlier job root, or use an old output model instead of a new run.

Phenix, Chimera/MapQ, Xmipp/FSC-Q, Coot and their environments are not distributed here. Validation of a new end-to-end 9W9H run on a clean external installation is pending.
