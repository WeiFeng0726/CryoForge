# Follow-up review after standard CryoForge QC

Use for an authorized full repair or a requested continuation. Do not run
it for installation, a standard-only tutorial, status or report inspection.

## Starting state

- With only the original initial model (Init), complete standard repair and
  verify its checkpoint before working on a copy.
- With a matching verified checkpoint, begin from the last accepted state.
  Recover the actual inputs, maps, sequence, tool versions, QC policy, prior
  attempts and remaining budget. Do not repeat work or reset limits.
- Reuse a prior final result only when input hashes, agent decisions, QC,
  selected coordinates and stop evidence all match the request. Label reuse.
  If provenance or the remaining budget is unknown, hold for clarification.

Record the actual agent and effort. No silent substitution of a fixed script
for an unavailable agent. Default to one global proposal and 60 minutes for
the review unless otherwise authorized. A time limit is not completion evidence.

## Review and validation

1. Visually review the entire model in registered density, including breaks and
   sequence gaps outside the original flags. Check numbering, anchors, alternate
   interpretations and unsupported spans. Address supported gaps first. A
   provisional insertion is not an accepted closure. Check both junctions,
   contacting neighbors and plausible alternatives, including leaving it open.
2. Review residual backbone and side-chain geometry, including both partners
   of clashes. Use appropriate available tools within the authorized scope.
   Protect well-supported sites and record actual candidates and coordinate
   changes or site-specific reasons not to intervene.
3. Review whole-model strain and registration. If a restrained global trial
   is warranted and within budget, evaluate it, not just the preflight.
   Otherwise record the evidence for skipping it. Preserve atom identity,
   numbering, occupancy and B factors in coordinate-only trials. Record which
   maps informed the fit and which provided cross-checks. A second half map is
   not an independent specimen. Never use the deposited model in this process.
4. Apply the original native geometry, connectivity, neighborhood and map
   checks to the exact assembled coordinates. Use matched sites, fixed masks
   and consistent frames, including the unfitted half map where required.
   Check protected contacts, local losses and new outliers. Do not substitute
   a global mean or a local Stage 3 threshold for the required validation.
   For localized failures, consider correction or reversion of the affected
   span within budget and recheck the assembled result. Do not promote an
   unvalidated combination. Missing validators are a technical hold.

## Delivery

Distinguish three states: a newly accepted change with complete evidence;
review complete without a new acceptance (record attempted alternatives, no
indication or budget stop); and pending or blocked work. Do not describe a
budget stop as scientific impossibility. Log partial and unresolved regions.

Seal the chosen model, QC, decisions and hashes before any post hoc comparison.
For the expert report use original Init versus the selected final model, with
registered density, residue-level Q-scores, geometry, decision evidence and
verified downloads. Report changes relative to the standard checkpoint
separately. An exploratory parent-versus-candidate view is not the released
comparison. Read `workstation/README.md` for exporter requirements. If the
necessary exporter, evidence or assets are missing, report the outstanding
delivery rather than substituting the tutorial receipt or fabricating evidence.
