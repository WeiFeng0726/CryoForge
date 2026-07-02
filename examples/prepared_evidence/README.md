# Prepared evidence demo

This directory contains tiny TSV files that demonstrate the input format used by
the public CryoForge Stage0 router.

These files are not real cryo-EM data and do not contain maps or coordinate
models. They illustrate the *prepared evidence* interface expected after a user
has assembled local paths and computed basic model/map/region QC features.

Files:

- `example_frozen_sample_modes.tsv`: sample-mode manifest with local input paths
  and path-resolution status fields.
- `example_sample_metrics.tsv`: sample-level QC summary, including Q-score,
  FSC-Q, geometry, clash and connectivity summaries.
- `example_region_candidates.tsv`: candidate regions with level1/level2 error
  labels, repairability status, map support and actionability fields.

Run:

```bash
python scripts/run_stage0_triage.py \
  --frozen-sample-modes examples/prepared_evidence/example_frozen_sample_modes.tsv \
  --sample-metrics examples/prepared_evidence/example_sample_metrics.tsv \
  --region-candidates examples/prepared_evidence/example_region_candidates.tsv \
  --output-dir work/demo_stage0
```

The output demonstrates how CryoForge separates Stage1 connectivity/gap targets,
Stage2 backbone/local-pose targets and selector-audit/data-limited boundary
cases. In full runs, later stage-specific panels further separate Stage3
side-chain/detail targets and Stage4 manual-review or uncertainty-management
regions.
