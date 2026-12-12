"""Local command entry point for the bundled 9W9H tutorial (stdlib only)."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZipFile

import deploy_9w9h as deploy
import local_9w9h
import view_qc


DEP = Path(__file__).resolve().parent
ROOT = DEP.parents[1]
CASE = deploy.helper
GUIDE = DEP / "site-setup/README.md"


@contextmanager
def exclusive(work):
    import fcntl

    with (work / ".workstation.lock").open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError(f"Another install or repair is active in {work}.") from None
        yield


def environment(work):
    py = work / "venv/bin/python"
    site = work / "site.json"
    if not py.is_file() or not site.is_file():
        raise ValueError(f"Run 'cryoforge install' first. Missing Python or site.json in {work}")
    if CASE.read(site).get("python") != str(py):
        raise ValueError(f"Set python in {site} to {py}; existing settings were not changed.")
    return py, site


def verify(work):
    py, site = environment(work)
    subprocess.run([py, "-I", "-m", "pip", "check"], check=True)
    subprocess.run([py, "-I", ROOT / "scripts/verify_installed_configs.py"], check=True)
    try:
        deploy.site(site)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        raise ValueError(
            f"Native setup incomplete: {error}\nCheck {site} against {GUIDE}. "
            "Run 'cryoforge install' again after correcting the paths."
        ) from None
    print("Verified native entry points and scientific Python imports.", flush=True)
    return py, site


def initial_config(env):
    """Populate only a new profile; do not guess which version to use from a directory scan."""
    config = CASE.read(DEP / "site.example.json")
    config["python"] = str(env / "bin/python")
    for key, binary in (("phenix", "phenix.validation_cryoem"), ("chimera", "chimera"),
                        ("ccpem", "coot-mini-rsr"), ("bsoft", "blocres")):
        found = shutil.which(binary)
        if found and Path(found).resolve().parent.name == "bin":
            config[key] = str(Path(found).resolve().parent.parent)
    mapq = Path(config["chimera"]) / "share/mapq/mapq_cmd.py"
    if mapq.is_file():
        config["mapq_cmd"] = str(mapq)
    for key, variable in (("scipion", "SCIPION_ENV"), ("xmipp_build", "XMIPP_BUILD")):
        value = os.environ.get(variable)
        if value and Path(value).is_absolute() and Path(value).is_dir():
            config[key] = value
    return config


def install(work):
    env = work / "venv"
    if not env.exists():
        if sys.version_info[:2] not in {(3, 10), (3, 12)}:
            raise ValueError("Use Python 3.10 or 3.12 as python3 in this shell.")
        subprocess.run(["bash", DEP / "install-local.sh", sys.executable, env], check=True)
    elif not (env / "bin/python").is_file():
        raise ValueError(f"Incomplete environment at {env}. Preserve it and use a new --work directory.")
    site = work / "site.json"
    if not site.exists():
        deploy.save(site, initial_config(env))
        print(f"Created {site}. Review detected paths and replace any remaining examples.", flush=True)
    verify(work)
    print("Installation checks passed. No repair was started.")


def launch(work, run):
    if run.exists() or run.is_symlink():
        raise ValueError(f"Not starting a second run in {run}. Use report or choose a fresh --run-name.")
    local_9w9h.check_workstation()
    py, site = verify(work)
    maps, priors = work / "maps", work / "priors"
    maps.mkdir(exist_ok=True)
    priors.mkdir(exist_ok=True)
    for name in ("initial.pdb", "runtime_chain_sequences.fasta"):
        source = deploy.EX / "inputs" / name
        target = maps / name
        if not target.exists():
            with source.open("rb") as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst)
    print("Checking the initial model and sequences; fetching missing full and half maps.", flush=True)
    CASE.inputs(maps, True)
    print("Checking sequence priors; fetching missing files.", flush=True)
    deploy.priors(priors, True)
    print(f"Starting 9W9H in {run}. Progress records: {run}/case_status/9W9H", flush=True)
    subprocess.run([py, "-B", DEP / "local_9w9h.py", site, run, maps, priors], check=True)
    report(run, False)


def report(run, show):
    archive = run / "9W9H-postQC.zip"
    result = run / "result"
    if not run.is_dir() or run.is_symlink() or result.is_symlink():
        raise ValueError(f"Expected a local run directory, not a link or missing path: {run}")
    if not archive.is_file():
        raise ValueError(f"No final QC archive for {run}. Check {run}/case_status/9W9H.")
    submission = CASE.read(run / "SUBMISSION.json")
    job = (run / ".tutorial-9W9H-job/job-id").read_text().strip()
    if (not re.fullmatch(r"local-[0-9a-f]{12}", job)
            or submission.get("case") != "9W9H" or submission.get("job") != job):
        raise ValueError("The submission and local run ID do not match.")

    # Re-collect from the native ledgers; never trust a previously exported page alone.
    with tempfile.TemporaryDirectory(dir=run, prefix=".check-") as temp:
        check = Path(temp) / "verified"
        rebuilt = Path(temp) / "verified.zip"
        CASE.collect(run, rebuilt)
        with ZipFile(archive) as existing, ZipFile(rebuilt) as expected:
            if existing.read("SHA256SUMS") != expected.read("SHA256SUMS"):
                raise ValueError("Archive contents do not match this run's QC records.")
        view_qc.report(archive, check, job, announce=False)
        if result.exists():
            for src in check.rglob("*"):
                if src.is_file():
                    dst = result / src.relative_to(check)
                    if dst.resolve() != dst or not dst.is_file() or CASE.sha(dst) != CASE.sha(src):
                        raise ValueError(f"Missing or modified result: {dst}. Original files preserved.")
        else:
            check.rename(result)
    page = result / "QC.html"
    print(f"Verified 9W9H standard run {job}\nQC: {page.as_uri()}\n"
          f"Coordinates: {result / 'final.cif'}\nArchive: {archive}")
    if show:
        if shutil.which("wslpath") and shutil.which("explorer.exe"):
            win = subprocess.check_output(["wslpath", "-w", page], text=True).strip()
            subprocess.Popen(["explorer.exe", win])
        else:
            import webbrowser
            if not webbrowser.open(page.as_uri()):
                print("No desktop browser detected. Open the QC link above.")


def main():
    parser = argparse.ArgumentParser(prog="cryoforge", description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action, text in (("install", "Install or check the workstation (no repair)"),
                         ("run", "Start a new standard 9W9H repair"),
                         ("report", "Verify a local run and locate its QC page")):
        cmd = commands.add_parser(action, help=text, description=text)
        cmd.add_argument("--work", type=Path, default=Path.home() / "cryoforge-9w9h",
                         help="work directory (default: ~/cryoforge-9w9h)")
        if action != "install":
            cmd.add_argument("--example" if action == "run" else "--case",
                             type=str.upper, choices=["9W9H"], required=True)
            cmd.add_argument("--run-name", default="run-01", help="a run folder name (default: run-01)")
        if action == "report":
            cmd.add_argument("--open", action="store_true", help="also open QC.html in a desktop browser")
    args = parser.parse_args()
    if sys.platform != "linux":
        parser.error("Use a Linux shell (native or WSL2).")
    os.umask(0o077)
    try:
        work = deploy.label(args.work.expanduser().resolve())
        if args.action != "install":
            if not re.fullmatch(r"run-[A-Za-z0-9_-]+", args.run_name):
                raise ValueError("Choose a name such as run-01 or run-02, not a path.")
            run = work / args.run_name
            if args.action == "report":
                report(run, args.open)
                return
        if args.action == "install":
            work.mkdir(parents=True, exist_ok=True)
        elif not work.is_dir():
            raise ValueError("Run 'cryoforge install' first.")
        with exclusive(work):
            if args.action == "install":
                install(work)
            else:
                launch(work, run)
    except (ValueError, TypeError, AttributeError, KeyError, OSError, RuntimeError,
            BadZipFile, subprocess.CalledProcessError) as error:
        parser.exit(1, f"cryoforge {args.action}: {error}\n")


if __name__ == "__main__":
    main()
