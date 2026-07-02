# Data availability and reconstruction

This repository does not include raw cryo-EM density maps, half maps, deposited coordinate models, generated initial models, repaired output structures or benchmark run directories.

The intended reconstruction path is:

1. Prepare an entry-level manifest with `entry_id`, `emdb_id`, `pdb_id`, optional `resolution`, `split`, and optional explicit URL/path columns.
2. Run `scripts/build_sample_manifest.py` to normalize public EMDB/RCSB URLs.
3. Run `scripts/download_benchmark_inputs.py` to download files into a local, untracked data directory.
4. Generate initial models and QC tables using the workflow described in `docs/` and the manuscript supplementary methods.

Deposited reference models are benchmark-only annotations in CryoForge. Runtime repair decisions must not use deposited benchmark structures as evidence.

