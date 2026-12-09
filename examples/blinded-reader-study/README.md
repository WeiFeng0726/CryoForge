# Blinded expert review: nine cases

Inspect Models A, B and C in **Case review**. No scores are entered for
individual cases. After all nine, open **Overall assessment** and complete
**one six-item form for the whole set**. The same letter has the same meaning across cases and
in the downloadable coordinates. Scores (1-5) are saved in the current browser.
Use a separate browser profile per reader and export the CSV for the organizer.
Neither reviewer scores nor the organizer's answer key are included here.
This form does not import historical assessments.

## Open the review

1. Check out this private repository. Download the nine display ZIPs from the
   [display-data release](https://github.com/WeiFeng0726/CryoForge/releases/tag/blinded-reader-assets-v1)
   into one folder, for example `downloads`.
2. In `examples/blinded-reader-study`, run `python prepare_local.py downloads`,
   then `python server.py` (Python 3.9+; no third-party packages).
3. Open <http://127.0.0.1:8781/>. Inspect each model using the full or half-map
   display volumes and optional Q-score and geometry coloring. Blank scores stay
   blank when exported. Each case has a **Download case ZIP** link.

## Download the original-resolution density

[Nine private case ZIPs](https://github.com/WeiFeng0726/CryoForge/releases/tag/blinded-reader-downloads-v2).
Each contains `Model_A.cif`, `Model_B.cif`, `Model_C.cif`, `full.mrc`,
`half1.mrc` and `half2.mrc`. The three CIFs exactly match the web viewer's
anonymized protein heavy-atom coordinates; they are not complete archival
deposition files. The MRC files retain the original density voxels, grid and
spatial metadata; free-text labels are cleared. These are not the smaller
display volumes used for interactive viewing.

The GitHub page is the source and setup guide, not a hosted reviewer session.
Repository read access is required for all private downloads.
