"""Render site-specific source files only. This does not provision or release a job."""
import argparse
import hashlib
import json
import re
from pathlib import Path

TOKENS = {"RUN_ROOT", "TOOLS_HOME", "PROJECT_DATA", "SITE_STORAGE", "SITE_USER", "SLURM_ACCOUNT"}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("settings", type=Path, help="JSON object with all six site settings")
    args = p.parse_args()
    settings = json.loads(args.settings.read_text())
    if set(settings) != TOKENS:
        p.error("Provide exactly these settings: " + ", ".join(sorted(TOKENS)))
    for k,v in settings.items():
        pattern = r"[A-Za-z0-9_.-]+" if k in {"SITE_USER","SLURM_ACCOUNT"} else r"/[A-Za-z0-9_/.-]+"
        if not isinstance(v,str) or not re.fullmatch(pattern,v) or ".." in Path(v).parts:
            p.error("Invalid site setting: " + k)
    root = Path(settings["RUN_ROOT"])
    if not root.is_absolute() or root.resolve() != root:
        p.error("Use an absolute physical path on the Linux compute site")
    src = Path(__file__).resolve().parent/"templates"
    plan = {}
    for file in sorted(src.rglob("*.in")):
        text = file.read_bytes().decode("utf-8")
        for k,v in settings.items():
            text = text.replace("@"+k+"@",v)
        if re.search(r"@[A-Z_]{3,}@",text):
            p.error("Unresolved setting in " + str(file))
        plan[file.relative_to(src).with_suffix("")] = text.encode()
    root.mkdir(exist_ok=False)
    hashes = {}
    for name,data in plan.items():
        dest = root/name
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(data)
        hashes[name.as_posix()] = hashlib.sha256(data).hexdigest()
    (root/"rendered-source-hashes.json").write_text(json.dumps(hashes,indent=2)+"\n")
    print("Rendered",len(plan),"source files. No readiness receipts or deployment locks were generated.")

if __name__ == "__main__":
    main()
