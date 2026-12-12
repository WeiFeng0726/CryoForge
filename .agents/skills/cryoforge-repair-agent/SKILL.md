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

1. Use a local x86-64 Linux or WSL2 Bash shell from the extracted workstation
   root. Confirm the top-level `cryoforge` file is present. If it is missing,
   use the current workstation ZIP, not the developer checkout. In each new
   Bash shell run `source ./cryoforge` once before the commands below, or use
   `bash ./cryoforge` in place of the command name. This is a shell-local
   launcher; no provider configuration or second skill is needed.
2. Check Python 3.10 or 3.12, virtual environment support, free disk, CPU
   availability and memory. The example requires 32 available logical CPUs;
   128 GiB is the reference allocation. Use Linux paths without spaces.
   For authorized setup use `cryoforge install`. Verify all eight paths in
   `~/cryoforge-9w9h/site.json` against actual installations. Consult
   `deployment/rescue-v1/site-setup/README.md` and report missing tools.
   Preserve existing settings. Do not install licensed software without
   authorization. Repeat the installation check after resolving gaps. Stop
   here for installation-only requests. An installation check is not QC.
3. For a requested new standard run, first check for an active or completed
   matching run. Use `cryoforge run --example 9W9H` once after setup passes.
   This prepares and verifies the model, sequences, maps and priors, then
   invokes the local launcher in the foreground. Track the printed local ID
   and the five records under `~/cryoforge-9w9h/run-01/case_status/9W9H`.
   Preserve the first failed phase. Never restart for a status request,
   change QC to resolve a tool error, reset budgets or consult deposited
   coordinates to guide repair. A separately authorized new attempt needs
   an unused run name. Keep matching --work and --run-name options for review.
4. Use `cryoforge report --case 9W9H` to verify the selected run, not merely
   locate an existing page. On success provide the local ID and links to
   `result/QC.html`, `result/final.cif` and `9W9H-postQC.zip`. Missing,
   mismatched or incomplete evidence means blocked. A request just to inspect
   an existing report is read-only; ask before rebuilding absent files.
5. The QC page is a receipt, not the interactive expert workbench. The
   standard result is the checkpoint for a requested full repair. Use
   [follow-up review](references/follow-up.md) and report agent decisions,
   tools, budget and any unresolved blockers separately. Preserve the
   initial model and verified standard result; do not overwrite either.
