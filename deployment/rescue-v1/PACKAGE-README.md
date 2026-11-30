# CryoForge workstation installer

Start with the [local Linux / WSL2 installation guide](deployment/rescue-v1/LOCAL-INSTALL.md).
It describes installing the Python environment, provisioning separately
licensed native tools, validating the site configuration, and running and
verifying a fresh 9W9H case. For a managed cluster, use the
[Slurm installation guide](deployment/rescue-v1/INSTALL.md).

This package does not include vendor binaries, experimental maps, deposited
reference models or previous repair outputs. The 9W9H starter coordinates,
construct sequence, checkpoints and tool adapters are included. Successful
installation alone does not mean the tutorial repair passed QC.

The [workstation preview and expert export](workstation/README.md) and the
[optional Codex whole-model review](.agents/skills/cryoforge-whole-model-review/SKILL.md)
are separate from the 9W9H repair launcher.
