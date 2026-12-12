# Run the 9W9H repair

Open the extracted project root in Codex and follow the [three requests](../../README.md) or the [English user manual (PDF)](CryoForge_User_Manual.pdf). Alternatively, follow the [Linux/WSL2 terminal guide](../../deployment/rescue-v1/LOCAL-INSTALL.md). Use the [Slurm guide](../../deployment/rescue-v1/INSTALL.md) only for a managed cluster. The web preview does not start a scientific repair.

The original ModelAngelo initializer, canonical starting PDB and chain FASTA are supplied under `inputs/`. Full and half maps come from EMD-65777. The prior downloader checks three AFDB monomers against pinned hashes. The manuscript illustration is not used as input. Neither the published final model nor an old repair receipt is needed.

To rebuild the manual, run `pdflatex -halt-on-error CryoForge_User_Manual.tex` twice in this folder. Keep `figures/kif3b_linkage.png` next to the sources in the indicated subdirectory.
