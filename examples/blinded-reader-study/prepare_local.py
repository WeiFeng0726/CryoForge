import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sys
import zipfile

root = Path(__file__).resolve().parent
if len(sys.argv) != 2:
    raise SystemExit("Usage: python prepare_local.py <download-directory>")
inventory = json.loads((root / "assets.json").read_text())
target = root / "config.json"
if target.exists():
    raise SystemExit("Existing config.json: keep the current invitation.")
cases = []
for item in inventory:
    case = item["case"]
    assert re.fullmatch("[0-9a-f]{16}", case)
    path = Path(sys.argv[1]) / item["filename"]
    with path.open("rb") as fh:
        digest = hashlib.sha256()
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != item["sha256"]:
        raise SystemExit("Checksum mismatch: " + path.name)
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if not re.fullmatch(case + r"/(scene\.json|[xyz]\.cif\.gz|(full|half1|half2)-[0-9]+\.gz)", name):
                raise ValueError("Unexpected asset path")
        archive.extractall(root / "data")
    slots = list("xyz")
    secrets.SystemRandom().shuffle(slots)
    cases.append([case, slots])
secrets.SystemRandom().shuffle(cases)
code = secrets.token_urlsafe(28)
config = {hashlib.sha256(code.encode()).hexdigest(): {"id": "local", "order": cases}}
with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as out:
    json.dump(config, out)
print("Local private invitation: http://127.0.0.1:8781/#review=" + code)
