"""Install verified blinded display volumes; assignments are fixed, not re-randomized."""
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

root=Path(__file__).resolve().parent
if len(sys.argv)!=2:raise SystemExit("Usage: python prepare_local.py <display-zip-directory>")
for item in json.loads((root/"assets.json").read_text()):
    case=item["case"]
    assert re.fullmatch("[0-9a-f]{16}",case)
    src=Path(sys.argv[1])/item["filename"]
    h=hashlib.sha256()
    with src.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    if h.hexdigest()!=item["sha256"]:raise SystemExit("Checksum mismatch: "+src.name)
    names={case+"/scene.json",*(case+"/"+s+".cif.gz" for s in "xyz"),*(case+"/"+m+"-"+str(i)+".gz" for m in ("full","half1","half2") for i in range(1+item["windows"]))}
    with zipfile.ZipFile(src) as z:
        if set(z.namelist())!=names or len(z.namelist())!=len(names):raise ValueError("Unexpected display archive contents")
        z.extractall(root/"data")
print("Display assets ready. Run python server.py and open http://127.0.0.1:8781/")
