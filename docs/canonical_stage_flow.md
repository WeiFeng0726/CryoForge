# Canonical Staged Agent Flow

## Core Principle

The agent is a staged, map-first, reference-aware, rollback-safe local repair
system. Its goal is not to promise full autonomous model finishing. It should:

- improve fixable local regions when evidence supports repair
- avoid wasting heavy actions on stage-ineligible or data-limited regions
- preserve accepted improvements
- rollback regressions
- mask unresolved upstream regions
- produce an expert-review-ready evidence package

## Independent QC-Gate

QC-Gate is independent from the numbered repair stages and is invoked both before
and after action execution. Stage0 decides whether a sample-mode can enter local
repair. Stage1/2/3 propose regions and actions. Pre-action QC-Gate decides
whether a region/action pair is admissible before job submission. Post-action
QC-Gate decides whether each executed edit should be accepted, partially
accepted, rolled back, deferred, masked, or routed to Stage4.

QC-Gate uses runtime evidence only:

- full and half maps
- Q-score/FSC-Q/local density support
- geometry and connectivity
- neighbor stability
- AF/PDB reference only when locally map-compatible

Benchmark gold is not a runtime QC-Gate input. It is restricted to offline
benchmark labels, training audit, and paper metrics.

## Region Detection vs Repairability

Region detection asks: "Is there a local signal that may represent an error?"

Repairability asks: "Can this region be safely edited by the current automatic
action library?"

A detected region may be non-actionable when full/half-map support is weak,
the density path is not unique, AF/PDB conflicts with the map, or an upstream
connectivity/register defect blocks lower-stage repair.

Low-density does not automatically mean non-actionable. QC-Gate must first
classify whether the region is short, modelable/anchored, and locally compatible
with a reference. If so, it may allow a conservative low-confidence repair:

```text
low_density_reference_guided
low_density_backbone_only
```

These outputs are reported separately from high-confidence map-supported
repairs. Sidechain-only repair is not allowed without sidechain density support;
trim, polyAla downgrade, keep_uncertain, delete unsupported segment, or expert
review are preferred.

Required fields:

```text
region_candidate_flag
repairability_status
repairability_reason
repairability_confidence
qc_gate_label
qc_gate_decision
qc_gate_training_label
```

Recommended repairability states:

```text
REPAIRABLE_MAP_SUPPORTED
REPAIRABLE_WITH_REFERENCE_SUPPORT
NOT_REPAIRABLE_WEAK_DENSITY
NOT_REPAIRABLE_REFERENCE_MAP_CONFLICT
NOT_REPAIRABLE_NO_UNIQUE_DENSITY_PATH
ESCALATE_HIGHER_LEVEL_ACTION
AUDIT_REQUIRED
```

## Stage1 v4.5 Split-First Action Policy

Stage1 is upstream interpretation and connectivity recovery, not simply "large
error repair". The latest action policy no longer treats
`BREAK_BAD_LINK -> BACKBONE_ONLY_RSR` as the default mature chain. That route is
kept only for legacy audit because the latest full run showed many no-effect or
QC-regressed rows.

The preferred submit-ready coordinate actions are split-first:

```text
FALSE_LINK_SPLIT_ONLY
SPLIT_THEN_LOCAL_STITCH
DELETE_WRONG_TRACE_AND_REBUILD_FROM_ANCHORS
```

The intended order is:

```text
1. split impossible connection without forced reconnect
2. scan anchors and map/half-map path
3. stitch only when the local path is admissible
4. delete/rebuild from anchors only for map-supported or short/modelable windows
```

`BACKBONE_ONLY_RSR` is restricted to a micro-regularizer after an accepted
split/stitch candidate. It is not a default repair and should not be used to
rescue a false-link region before the connection has been split and anchors have
been checked.

Map-first gap candidates remain available:

```text
LOCAL_BACKBONE_STITCH
SHORT_GAP_POLYALA_BUILD
```

Reference-driven actions remain conditional and must pass local reference-map
compatibility before they can influence repair:

```text
MISSING_FRAGMENT_BUILD
ANCHOR_TO_ANCHOR_BACKBONE_REBUILD
AF_RESTRAINTED_LOCAL_RSR  # registered as planned until backend verification
```

Reference conflict is not a "do not repair" label. It only means:

```text
do not use AF/PDB/reference-guided coordinates for this region
reroute to map-first repairability checks
```

If map/half-map evidence and geometry/connectivity signals support repair, the
region can still use map-first actions such as `FALSE_LINK_SPLIT_ONLY`,
`SPLIT_THEN_LOCAL_STITCH`, `LOCAL_BACKBONE_STITCH`,
`SHORT_GAP_POLYALA_BUILD`, `COOT_LOCAL_RSR`, or
anchor-scan/fragment-graph preflight. Only when reference conflict is combined
with weak/discontinuous map support, unstable anchors, or no unique density path
should the region be routed to Stage4/manual review.

Sidechain detail actions are blocked by pre-action QC-Gate in weak density.
When density is weak but short/modelable anchors exist, only low-confidence
backbone-only or reference-guided repair is allowed, and the output must be
reported as low-confidence/reference-supported rather than high-confidence
map-resolved.

## Runtime QC vs Benchmark QC

Runtime/deployable decisions never use benchmark gold.

Runtime accepts an edit only when stage-appropriate evidence improves or remains
safe: map/half-map support, geometry, connectivity, neighbor stability, and
AF/PDB consistency only when the reference is locally map-compatible.

Benchmark QC may add gold agreement as an offline audit and paper metric.

## Stage1 Masks and Partial Advance

Unresolved Stage1 regions must become masks. Stage2/3 actions are forbidden
inside those masks, but independent regions outside the masks can still proceed.

Stage1 outcomes:

```text
STAGE1_RESOLVED_READY_FOR_STAGE2
STAGE1_LOW_CONFIDENCE_RESOLVED_READY_FOR_STAGE2
STAGE1_PARTIAL_RESOLVED_MASK_REMAINDER
STAGE1_IMPROVED_BUT_NOT_READY
STAGE1_UNRESOLVED_KEEP_OR_REVIEW
STAGE1_DATA_LIMITED_DO_NOT_FORCE
STAGE1_BACKEND_NOT_READY
STAGE1_REFERENCE_CONFLICT_OR_UNUSABLE
```

Connectivity improvement counts as Stage1 improvement when false links,
impossible C-N/CA-CA jumps, or local break/connectivity defects are reduced,
provided map support, geometry, and neighbors are not damaged.

Only `STAGE1_RESOLVED_READY_FOR_STAGE2` and
`STAGE1_LOW_CONFIDENCE_RESOLVED_READY_FOR_STAGE2` release the whole region to
Stage2/3. `STAGE1_PARTIAL_RESOLVED_MASK_REMAINDER` keeps the accepted edit but
masks the unresolved span. `STAGE1_IMPROVED_BUT_NOT_READY` is useful for
learning and expert review, but does not clear the region-level Stage1 blocker.

Sample-mode release is intentionally broader than region-level release. Stage1
does not need to make every upstream region perfect before the sample-mode can
advance. The release question is whether a clear Stage1 action space remains:

```text
STRICT_READY_RELEASE
  at least one region is fully/low-confidence ready for Stage2.

RELAXED_RELEASE_WITH_STAGE1_MASK
  Stage1 produced an accepted partial improvement; preserve it, mask unresolved
  residue spans, and allow Stage2 only outside or around the masks.

RELAXED_RELEASE_NO_MORE_STAGE1_SPACE
  no positive Stage1 edit exists, but current evidence does not point to a
  concrete Stage1 reroute such as split-region/fragment-graph/anchor-check.
  Release to Stage2 with caution so Stage2 can attempt its own error classes
  without pretending unresolved Stage1 spans are solved.

HOLD_FOR_STAGE1_REROUTE_OR_REVIEW
  a concrete Stage1 reroute/retry still exists, or evidence requires manual
  review before lower-stage repair.
```

Low-density AF/reference-guided edits are connectivity-only unless full/half-map
evidence becomes supportive. If density is weak but anchors are stable and
AF/reference does not conflict with the map, Stage1 may conservatively connect
backbone/poly-Ala and label the result as low-confidence connectivity improve.
Such regions are frozen or masked for Stage2 sidechain/detail refinement unless
a later QC pass shows map support.

The canonical script is:

```text
scripts/apply_stage1_resolution_status.py
```

It emits row-level resolution labels, region-level readiness summaries,
sample-mode summaries, and a `no_positive_regions.tsv` table for regions that
remain actionable but have no positive Stage1 action.

## Legacy Stage1 Regression Audit

The old `BREAK_BAD_LINK -> BACKBONE_ONLY_RSR` chain is retained only for audit.
Earlier reports treated some legacy `worse` labels as obsolete, but the later
full Stage1 rerun showed that this refine-first chain is not reliable enough to
remain a mature default action. The legacy audit table is:

```text
corrected_full_237_after_backend61_rerun.action_qc.tsv
```

Do not use this chain as the primary Stage1 repair policy. Its remaining
regressions and no-effect rows are now routed to split-first region-boundary,
fragment-graph, anchor-scan, or Stage4/manual-review decisions.

The remaining strict QC-Gate regression rows must be interpreted with the
regression audit script:

```text
scripts/analyze_stage1_regressions.py
```

For the 2026-05-27 audit, the strict regression set was:

```text
map-supported regression: 49
low-density regression: 99
```

They were split as:

```text
action_parameter_issue: 4
region_boundary_issue: 48
stage4_or_manual_review: 96
```

Training should not collapse these into one negative class. Recommended labels:

```text
action_parameter_issue
region_boundary_issue
stage4_or_manual_review
benchmark_reference_conflict_not_runtime_failure
```

Action-parameter rows are candidates for optional `BACKBONE_ONLY_RSR`
micro-regularization only after split/stitch has produced an accepted candidate.
Region-boundary rows should be rerouted through `SPLIT_REGION`,
`FRAGMENT_GRAPH_BUILD`, `GAP_BOUNDARY_ANCHOR_SCAN`, `FALSE_LINK_SPLIT_ONLY`, or
`SPLIT_THEN_LOCAL_STITCH` before another coordinate edit. Stage4/manual rows
should train repairability/routing or benchmark-conflict review, not action
failure.

## Route/Preflight Evaluation

Route/preflight actions do not produce structural improve/worse labels by
themselves. They are evaluated by whether they:

- release a safe downstream action
- block an unsafe action
- reclassify a region
- reduce action space
- trigger correct expert review
- identify selector false positives or false negatives

