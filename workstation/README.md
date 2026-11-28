# CryoForge workstation source

This directory contains the local web client, FastAPI server and diagnostic worker entry point. No original databases, uploads, native map files or result archives are distributed. The example catalog starts empty. Install frontend dependencies from the pnpm lockfile and run pnpm run build here. The Python server can serve the built frontend on loopback:

    python -m pip install -r backend/requirements.txt gemmi
    python -m uvicorn backend.app:app --host 127.0.0.1 --port 8026

This starts a preview. It can save a submitted task; it does not run the full scientific repair. The separate diagnostic configuration launched by scripts/serve-workstation.py needs a matched runtime with the original source manifest. Native maps and case-specific sequence files for optional desktop exports must be installed separately in native-maps/ and case-sequences/. The special historical continuation publisher must not be treated as a general 9W9H job backend.
