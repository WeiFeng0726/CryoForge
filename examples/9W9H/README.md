# CryoForge: run the 9W9H repair

Start with the PDF. Sections 1-4 take a user from installation and full-resolution inputs to a new Slurm job, final QC, and download. Section 5 explains how to review the resulting model. The ZIP contains no archived final model.

## Requirements by step

- Prepare inputs: Python 3.8+ with the standard library; EMDB access or the three original uncompressed maps. Run `python tools/case9w9h.py inputs inputs --fetch`.
- Submit: a separately provisioned historical rescue-v1 site, a fresh isolated run root, a site-approved CPU allocation, and the scientific Python environment. The included launcher calls that site's actual case driver. It does not deploy the engine, use the archived web example, or generate fake prerequisites. Do not point it at a frozen project.
- Collect: the five stage-group receipts, final phase, composition ledger, and native validation outputs for the same final model. The helper verifies integrity and provenance; it does not perform new scientific validation.
- Review: ChimeraX or Coot. Use full-resolution density and your own newly downloaded final CIF.

## Provenance and verification

Historical run: functional30 historical rescue-v1, case EMD_65777__PDB_9w9h. The starting PDB, original ModelAngelo initializer and chain FASTA are provided. The original initializer SHA-256 is `b7d03c48ceb7bbe52f2d53e62d6ed6d4534f1b199bcfb73a197a1d3ebb8735d8`. The five runtime-input hashes are pinned in the input checker. The before/after image is an excerpt from manuscript Figure 6B and is not part of the compute inputs.

The input checker and result checker were tested read-only against the original site files and phase receipts. The historical final CIF hash was `fc5364de8d1eeac94a7e2bdb7a9f5581556eb334819b3227684887b56638f4a6`; it is not imposed on new jobs. The new single-case launcher has not been tested in a fresh end-to-end replay. The workstation's upload worker and the manuscript GitHub source distribution must not be represented as a verified turnkey 9W9H deployment.

## Rebuild the manual

Run `pdflatex -halt-on-error CryoForge_User_Manual.tex` twice from the extracted folder. Use a standard TeX Live installation and leave the image in the figures directory.
