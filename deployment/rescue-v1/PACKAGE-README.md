# CryoForge workstation installer

[User manual (PDF, 7 pages)](https://github.com/WeiFeng0726/CryoForge/blob/download/workstation-20261130/examples/9W9H/CryoForge_User_Manual.pdf) · [Terminal instructions](https://github.com/WeiFeng0726/CryoForge/blob/download/workstation-20261130/deployment/rescue-v1/LOCAL-INSTALL.md) · [Native tools](https://github.com/WeiFeng0726/CryoForge/blob/download/workstation-20261130/deployment/rescue-v1/site-setup/README.md) · [Managed Slurm sites](https://github.com/WeiFeng0726/CryoForge/blob/download/workstation-20261130/deployment/rescue-v1/INSTALL.md)

## Start with Codex (recommended)

Open this folder in Codex with access to a Linux or WSL2 shell. Keep the hidden
`.agents` directory. The [project skill](https://github.com/WeiFeng0726/CryoForge/blob/download/workstation-20261130/.agents/skills/cryoforge-repair-agent/SKILL.md)
is included; you do not need a second skill or a global installation. If the
skill is missing, check that you opened the folder containing `pyproject.toml`
and `.agents`, then reload Codex.

Enter each request **in Codex**, not in the shell. Start with setup:

> `$cryoforge-repair-agent Set up CryoForge locally for 9W9H. Check the native tools, list anything missing and stop before repair.`

After installing the separately supplied tools and passing the environment check:

> `$cryoforge-repair-agent Run the standard 9W9H example locally. Verify the inputs, show progress and give me this run's QC report, final.cif and ZIP.`

Check the local run ID and download the standard endpoint from `result/QC.html`.
For a **full agent-assisted repair**, continue from the verified standard result:

> `$cryoforge-repair-agent Continue from this verified checkpoint. Review residual gaps and geometry, assess the whole model, repeat QC and compare the selected final model with the original input.`

The standard launcher does not run the agent follow-up automatically.
Keep the standard output intact; report any additional accepted changes separately.
The offline QC page is different from the [interactive workbench](https://github.com/WeiFeng0726/CryoForge/blob/download/workstation-20261130/workstation/README.md).

**See an example result:** open [Expert-report examples](https://github.com/WeiFeng0726/CryoForge#expert-report-examples) and select **9W9H**. Page 6 of the manual shows the archived report at chain B, residues 159–162. Your local `QC.html` records your own run.

## Terminal alternative

**Codex is recommended.** Existing Codex users do not need a separate model API
key. For manual use, open Bash at the root of the **workstation ZIP** and run
`source ./cryoforge` once per shell. Run each command separately, in order:

```bash
cryoforge install
cryoforge run --example 9W9H
cryoforge report --case 9W9H
```

If setup lists missing tools, configure `~/cryoforge-9w9h/site.json` and repeat
`cryoforge install` before running the example. Use `--open` on the report
command to open the QC page. Without Codex, another terminal-capable assistant
can follow the same commands; this is not a built-in model API integration.

## Requirements

The local 9W9H example uses x86-64 Linux or Ubuntu under WSL2, Python 3.10 or
3.12 and 32 available logical CPUs. The reference allocation is 128 GiB.
The ZIP includes model weights, initial coordinates, sequences and verification
tools. Vendor programs are installed separately. The input commands download
the full map, both half maps and three priors. No prior result is required.

The standard tutorial also works from a Linux shell without Codex.
Use one route per run. Installation checks do not certify an end-to-end repair.
