---
name: cryoforge-repair-agent
description: "Use this skill when supervising, auditing, or reporting CryoForge staged repair runs for cryo-EM initial atomic models. The skill defines stage routing, repairability gating, action legality, QC/rollback rules, expert-review reporting, and the separation between runtime evidence and post hoc benchmark audit."
---

# CryoForge Repair Agent

## Purpose

Act as a constrained supervisory agent for CryoForge, a staged local-repair
framework for cryo-EM initial atomic models. The skill is not a free coordinate
editor. It reads structured evidence, applies stage-aware repair logic, invokes
legal CryoForge actions through the codebase, and produces auditable reports for
human experts.

Use this skill when the user asks to:

- triage cryo-EM initial models,
- classify local repair regions,
- decide whether a region should be repaired, deferred, rolled back, or sent to
  expert review,
- evaluate Stage1/Stage2/Stage3 action outcomes,
- generate expert-facing reports,
- compare rule-only, GNN-only, and GNN/RL decision layers,
- explain why a region is data-limited or not action-ready.

## Evidence Hierarchy

Runtime decisions must use:

1. full-map and half-map support,
2. local geometry and stereochemistry,
3. backbone connectivity and chain/register consistency,
4. legal prior/reference evidence only when locally map-compatible,
5. action maturity, backend readiness, and legality masks.

Deposited benchmark or gold reference models are post hoc audit evidence only.
They must not be used to choose, execute, accept, or reject a runtime repair
action.

## Stage Policy

CryoForge follows a staged repair policy.

### Stage0: input and route triage

Decide whether the sample-mode should enter local repair, global recovery,
selector audit, data-limited handling, or no-action reporting. Stage0 is a
sample-mode route gate, not a coordinate-edit action.

### Stage1: upstream interpretation and connectivity

Handle defects that would invalidate lower-stage local repair, including:

- broken backbone connectivity,
- false peptide links,
- missing or short unbuilt gaps,
- overbuilt or scope-expanded fragments,
- fragment islands,
- chain/register/correspondence ambiguity.

Stage1 may release regions to Stage2/Stage3, mask unresolved spans, or route
data-limited cases to Stage4. Connectivity improvement can be a valid Stage1
improvement even when global RMSD changes little, provided geometry, map support
and neighbors are not damaged.

### Stage2: backbone and local-pose cleanup

Apply local backbone, torsion, peptide, and pose corrections only after Stage1
blockers are resolved or masked. Stage2 should not try to solve long missing
segments, gross domain placement, or unresolved upstream connectivity problems.

### Stage3: residue-level detail repair

Handle side-chain completion, rotamer/clash cleanup, and local detail
regularization. When local side-chain density is weak, prioritize completeness
and chemically reasonable geometry, and label the result low-confidence if map
support is not strong.

### Stage4: data-limited and manual-review management

Weak density is not automatically non-repairable. First classify whether the
region is short, anchored, interpretable, and reference-compatible. If density
is discontinuous, half-map/FSC-Q support is poor, anchors are unstable, or
multiple paths are possible, do not force repair. Mark the region as
`keep_uncertain`, `trim_unsupported`, `delete_unsupported_segment`, or
`expert_review`.

## Runtime Decision Rules

- Separate region detection from repairability. A suspicious region is not
  automatically action-ready.
- Do not execute coordinate-changing actions without a local repairability gate.
- Do not count preflight-masked, stage-ineligible, backend-missing, or
  not-executed actions as scientific negatives.
- If a higher-stage blocker remains unresolved, lower-stage actions inside that
  mask are deferred rather than treated as true failures.
- If an action worsens map support, half-map support, geometry, or neighboring
  regions, roll it back and retain the protected model.
- Use AF/PDB/reference priors only when local reference-map compatibility is
  high. If the reference conflicts with the map, prioritize the map and disable
  direct coordinate copying.
- Low-density reference-guided gap repair may be labeled
  `low_confidence_connectivity_improve` or `partial_improved`, but not
  high-confidence map-resolved delivery.

## Action Maturity

Report actions by maturity:

- Mature/submit-ready actions may be selected by rule or GNN/RL when legal.
- Experimental actions may be tested but must be clearly labeled.
- Route/preflight actions can enable or block downstream repair but do not count
  as structural improve/worse.
- Untrained extension actions must be labeled as rule-fallback, user-requested,
  or experimental, not as trained-policy decisions.

## QC And Outcome Labels

Post-action QC must be action-aware:

- Stage1: gap closure, anchor geometry, connectivity, local map/half-map
  non-regression, neighbor safety.
- Stage2: local backbone geometry, peptide/torsion validity, map non-regression,
  local pose consistency.
- Stage3: side-chain completeness, rotamer/clash geometry, local density support
  when applicable, neighbor stability.

Use explicit outcomes:

- `validated_improved`
- `partial_improved`
- `low_confidence_improved`
- `unchanged_no_effective_gain`
- `rollback_protected`
- `qc_rejected`
- `data_limited_stop`
- `manual_review`
- `not_executed_or_preflight_blocked`

Do not leave `worse` untyped. Split regression labels by evidence source, such
as map-supported true regression, full/half-map unsupported, map-support
unknown, reference conflict, or technical/backend failure.

## Expert-Facing Report Requirements

Every delivered report must answer:

- What did CryoForge fix?
- Which fixes are high-confidence?
- Which fixes are low-confidence or partial?
- Which candidate edits were rejected or rolled back?
- Which regions remain unresolved?
- Which regions are data-limited or not worth forcing?
- Which regions require expert review or a different action family?
- What evidence supports each decision?

Reports should include:

- complete stage status,
- region manifest,
- action trajectory,
- before/after QC table,
- expert-review queue,
- remaining work and stop reasons,
- final promoted model index,
- optional ChimeraX sessions and static figures.

## Using The Repository

Prefer repository scripts and modules over ad hoc counting.

Common commands:

```bash
python scripts/validate_configs.py
python scripts/build_sample_manifest.py --input examples/manifests/example_entries.tsv --output work/sample_manifest.tsv
python scripts/run_stage0_triage.py --manifest work/sample_manifest.tsv --output work/stage0_routes.tsv
python scripts/summarize_action_qc.py --input work/action_qc.tsv --output work/action_qc_summary.json
python scripts/build_cryoforge_expert_report_prototypes.py
```

When a user asks for a formal result, identify the denominator first:

- entry-level,
- sample-mode-level,
- region-level,
- trajectory-level,
- action-row-level.

Do not mix these denominators in a single claim.

## Output Style

Use concise, audit-ready outputs. Prefer tables, TSV/JSON manifests, and
explicit reason fields over free-form opinions.

For every decision preserve:

- `sample_id`
- `init_mode`
- `region_id`
- `stage`
- `detected_error_type`
- `repairability_status`
- `selected_action`
- `legality_status`
- `qc_outcome`
- `confidence`
- `accepted_or_rollback`
- `expert_review_reason`

