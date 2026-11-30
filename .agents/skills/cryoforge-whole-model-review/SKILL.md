---
name: cryoforge-whole-model-review
description: Extend an already completed CryoForge cryo-EM repair with an authorized, time-bounded model-wide Codex refinement pass and the standard expert result report. Use for residual structural review, not for replaying CryoForge stages.
---

# CryoForge whole-model review

Load only for an explicitly requested post-CryoForge review. A completed but
still unverified process, archived example, or initial-model check is not a
post-QC baseline. Verify the released coordinates and proof against their
hashes. Keep that model immutable and place the new pass in its own directory.

1. Inspect the complete registered model and density visually, then prioritize
   apparent residual defects with geometry, connectivity and paired map evidence.
   Look outside regions originally nominated by CryoForge. Choose tools from the
   available scientific stack; do not turn this into an action-registry replay.
2. For widespread clashes or strain and reliable registration, test one
   restrained, coordinate-only Phenix real-space global minimization against
   half-map 1. Set reference coordinate restraints for CryoForge-added or
   otherwise trusted sites. A useful starting example is one macro-cycle and
   0.12 A restraint sigma on added residues; these settings are not QC cutoffs.
   Preserve residue/atom identities, chain numbering, occupancy and B factors.
   Register any cropped map exactly, restore the model to its original physical
   frame, and prove what moved. Do not force missing density to be rebuilt.
3. Record exact tool versions, inputs, actions, protected sites and elapsed
   compute. Default to one global proposal and a 60-minute review budget
   unless the user specifies otherwise; stop on low evidence, unavailable
   validation or diminishing returns. No silent reset of original repair
   attempts. Do not use deposited coordinates for search, fitting or selection.
4. Recompute the same native geometry validators and compare both models in
   the same map frame, including full-map fit, Q-score, paired local support
   and a fixed parent mask on unfitted half-map 2. Inspect matched residue
   support, peptide continuity, new clashes/outliers, and all protected sites.
   Distinguish symmetry-equivalent atom relabeling from motion. Half-map 2 is
   a same-specimen cross-check, not an independent test specimen; if it
   informs subsequent candidate selection, disclose that. Do not use a
   model-wide mean to excuse a local loss or apply a local Stage 3 threshold
   as a whole-model acceptance rule. Keep the baseline on any unresolved
   regression or when no explicit release rule has been met.
5. Export the **standard CryoForge expert workbench HTML** (paired Mol*
   structures, registered density, residue Q-scores, native validation,
   location controls and downloads). Label the left role "CryoForge post-QC"
   and the right role "Refinement candidate" until reviewed and released.
   Bind coordinates, validation and decisions to the exact file hashes.
   Include improvements, losses, withheld changes, and downloadable models.
   A text-only HTML summary is supplemental evidence, not the expert report.
