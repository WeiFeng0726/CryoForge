# CryoForge agent freeze

Freeze date: 2026-07-02

This folder freezes the latest staged agent policy as a GitHub-ready code package.

## Frozen Configuration

- Stage policy: `staged_repair_policy_v4_7_stage0_router_20260607`
- Action registry: `action_registry_v5_1_stage3_sidechain_completion_20260618`
- Repair-action count: 30

## Current Logic

CryoForge is organized as a staged repair controller rather than a flat action enumerator.

1. Stage0 performs sample-mode triage and assigns a route.
2. Stage1 handles connectivity, gap filling, overbuilt-like segment trimming and upstream interpretation problems.
3. Stage2 handles backbone/local-pose cleanup after unresolved Stage1 masks are respected.
4. Stage3 handles side-chain completion, rotamer/clash cleanup and residue-level detail repair.
5. Stage4 records data-limited, unresolved and manual-review regions.
6. Stage5 summarizes post-QC outputs and promoted model indices.

## Runtime Evidence Boundary

Runtime decisions use:

- full-map and half-map support when available;
- local geometry and connectivity;
- stage-specific QC;
- legally available prior/reference evidence only when locally compatible with map evidence.

Deposited benchmark references are excluded from runtime decisions and used only for post hoc audit, benchmarking and figure source data.

## Repository Boundary

This release intentionally excludes raw maps, raw structures, generated models, repaired outputs, replay buffers and checkpoints. Those artifacts should be reconstructed or linked from external storage.
