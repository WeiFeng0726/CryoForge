# Blinded model and density review

This is the HTML viewer for the nine-case CryoForge reader study. Reviewers
can switch between anonymized models A/B/C, full-map and half-map views,
and the whole structure or a local window. Map assets are display volumes,
not substitutes for original full-resolution experimental data.

The historical invitations, reader identities, model assignments and submitted
ratings are deliberately excluded. The score fields in the archived interface
are not the six-item aggregate results reported in the manuscript.

## Run locally

1. Download the case ZIPs listed in `assets.json` from the
   [private data release](https://github.com/WeiFeng0726/CryoForge/releases/tag/blinded-reader-assets-v1).
   Put them in a directory, for example `downloads`.
2. From this directory run `python prepare_local.py downloads`. This verifies
   each ZIP, installs the display data and creates one fresh local invitation.
3. Run `python server.py`, then open the private localhost URL printed in
   step 2. Python 3.9+ is sufficient; no web hosting is required. Opening
   the HTML directly does not start the API.

The local server listens on loopback. Do not commit the invitation,
configuration or local response database. Retain this directory layout
when moving the archive.
