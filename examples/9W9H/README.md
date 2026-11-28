# Run the 9W9H repair

Follow the [installation guide](../../deployment/rescue-v1/INSTALL.md) or [English user manual (PDF)](CryoForge_User_Manual.pdf). Both start from this repository: install the scientific environment and external tools, verify the inputs, submit a single repair, then download the ZIP and open its job-specific QC report. The optional web workstation is not the scientific backend.

The original ModelAngelo initializer, canonical starting PDB and chain FASTA are supplied under `inputs/`. Full and half maps come from EMD-65777. The prior downloader checks three AFDB monomers against pinned hashes. The manuscript illustration is not used as input. Neither the published final model nor an old repair receipt is needed.

To rebuild the manual, run `pdflatex -halt-on-error CryoForge_User_Manual.tex` twice in this folder. Keep `figures/kif3b_linkage.png` next to the sources in the indicated subdirectory.
