# Rescue-v1: single-case deployment

Start with **[Install CryoForge and repair 9W9H](INSTALL.md)**. The installer assembles a new job from the shipped sources, registries, trained checkpoints and verified inputs. It creates the run-specific locks on the allocated node; users do not have to produce scientific receipts manually.

- [Site profile](site.example.json): eight paths. Install the listed third-party tools separately on your cluster.
- [Python dependencies](requirements-linux.txt) and [preflight and installation](deploy_9w9h.py).
- [Single-case job](tutorial.sbatch) and [downloaded QC viewer](view_qc.py).
- [Worked example](../../examples/9W9H/README.md) and [source provenance](../SYNC_PROVENANCE.json).

The historical phase templates and inference weights are retained. Their checksums are verified before rendering for your site. Do not submit the cohort launcher, reuse an old run directory or substitute archived coordinates for a new result.
