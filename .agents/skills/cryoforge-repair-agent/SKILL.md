---
name: cryoforge-repair-agent
description: "Guide local CryoForge installation and checks, run the 9W9H workstation tutorial, supervise staged cryo-EM repairs, or review residual defects, QC and expert reports. Distinguish the standard checkpoint from a full agent-assisted repair."
---

# CryoForge repair agent

Translate the user's request into the appropriate commands in the active checkout.
Report the working directory, actual run ID, progress, missing prerequisites and
paths to verified outputs. Use the user's language. Keep a check, status request
or report review read-only. Do not start a repair just because setup succeeds.

## Choose the entry point

- **Local installation or 9W9H:** locate `deployment/rescue-v1/LOCAL-INSTALL.md`
  and `deployment/rescue-v1/local_9w9h.py` in the project. Read that guide
  before executing its commands. If either is absent, this is not the workstation
  checkout. Direct the user to the [workstation ZIP](https://github.com/WeiFeng0726/CryoForge/archive/refs/heads/download/workstation-20261130.zip).
  Do not substitute a source install, Stage 0 demo, web preview, or cluster job.
- **Stage supervision, QC or audit:** read [stage policy](references/stage-policy.md).
  Use only scripts and policies present in the selected checkout. The 9W9H
  launcher is case-specific; never substitute other coordinates under that name.
- **Full agent-assisted repair:** establish the standard checkpoint, then use
  [follow-up review](references/follow-up.md). An explicit standard-only example
  ends at its own QC and coordinates. Do not silently upgrade it to an extra pass.
  Never count a script, an existing HTML page or a CIF as proof of agent work.

## Workstation procedure

1. Check x86-64 Linux (or WSL2), Python 3.10 or 3.12, virtual environment
   support, CPU availability, memory and disk. The tutorial needs 32 available
   logical CPUs; 128 GiB is the reference allocation. Run locally in Bash,
   not on a cluster login node. Keep paths on the Linux filesystem without
   spaces. Establish REPO, DEP, EX, WORK and PY from the guide each time a
   fresh shell is started. Do not assume shell exports persist across calls.
2. For an authorized installation, use a new environment or verify an existing
   one. Do not overwrite site.json or install licensed tools on the user's behalf
   without authorization. Read `deployment/rescue-v1/site-setup/README.md`
   for native prerequisites. Resolve the eight paths against actual installations.
   Report missing programs by name. Require a successful `doctor` check before
   launch; this is not scientific validation. Stop here for setup-only requests.
3. For a new run, check for an active or completed matching run first. Use the
   supplied initializer and sequence, fetch and verify the full map, both half
   maps and the three priors as in the guide. Never use deposited coordinates to
   choose, fit or accept an edit. Use an unused run path for a fresh launch.
   Record the printed local ID. Report progress from the five stage records in
   `case_status/9W9H`, not elapsed time. A status request must not restart a job.
   On failure preserve the directory, identify the first failing phase and
   state what blocked it. Do not lower QC or reset prior attempt budgets.
4. On completion verify the archive, the run ID in all five receipts and the
   final validation record. Use the bundled `view_qc.py` with the original
   ID and a new extraction directory if rechecking a ZIP. Match the SHA-256
   of the delivered coordinates to the verified archive and report. Return
   links to `result/QC.html`, `result/final.cif` and `9W9H-postQC.zip` for
   this run. Missing or mismatched evidence means unverified. Never serve
   the manuscript illustration, a cached result or an intermediate model.
5. The local QC page is a receipt, not the interactive expert workbench. For
   a full repair, identify this result as the standard checkpoint. Report the
   actual next step and any unavailable tool or QC input. Preserve the initial
   coordinates and checkpoint separately from any accepted follow-up result.
