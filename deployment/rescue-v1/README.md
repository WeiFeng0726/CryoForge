# Rescue-v1: single-case deployment

Start with the [Codex walkthrough](../../README.md) or [local terminal guide](LOCAL-INSTALL.md) for Linux or WSL2. For a managed cluster only, use the [Slurm guide](INSTALL.md). The installer assembles a new job from the shipped sources, registries, trained checkpoints and verified inputs.

- [Site profile](site.example.json): eight paths. Install the [third-party tools](site-setup/README.md) separately.
- [Python dependencies](requirements-linux.txt) and [preflight and installation](deploy_9w9h.py).
- [Single-case job](tutorial.sbatch) and [downloaded QC viewer](view_qc.py).
- [Worked example](../../examples/9W9H/README.md) and [source provenance](../SYNC_PROVENANCE.json).

The historical phase templates and inference weights are retained. Their checksums are verified before rendering for your site. Do not submit the cohort launcher, reuse an old run directory or substitute archived coordinates for a new result.
