"""Opt-in single-process localhost worker. Diagnostics cannot promote a repair."""
import gzip
import hashlib
import json
import logging
import sqlite3
import subprocess
import sys
import threading
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


LOCK_HASH = "4febffd6b404491cc94823fce71f0acfe48dd89006964462f4aa6e9a5032bc20"
PROXY = "scripts/compute_residue_halfmap_proxy.py"
FILES = {"residues": "residue_halfmap_density_proxy.tsv", "receipt": "receipt.json",
         "phenix":"phenix.txt", "qscore":"qscore/qscore_residue_scores.tsv"}
MAP_LIMIT = 512 << 20  # Local test envelope, not a scientific acceptance threshold.


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def linux_path(path):
    path = Path(path).resolve()
    if len(path.drive) != 2 or path.drive[1] != ":":
        raise ValueError("The local worker expects a mounted workstation drive.")
    return "/mnt/" + path.drive[0].lower() + "/" + "/".join(path.parts[1:])


def validate_input(role, runtime, paths, resolution, dest):
    script = Path(__file__).resolve().parents[1] / "scripts/local_validation.sh"
    cmd = ["wsl.exe","-d","Ubuntu","--exec","timeout","-k","10","1800","bash",
           linux_path(script),role,linux_path(runtime),linux_path(paths["model"]),
           linux_path(paths["map"]),str(resolution),linux_path(dest)]
    with (dest/(role+"-runner.log")).open("wb") as log:
        subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1900)
    if role == "phenix":
        def score(name):
            vals=json.loads((dest/(name+".json")).read_text())["summary_results"]
            if len(vals)!=1:raise ValueError(f"Ambiguous {name} summary")
            return next(iter(vals.values()))
        return dict(version=(dest/"phenix.version.txt").read_text().strip(),
                    clashscore=score("clashscore")["clashscore"],
                    rama_outlier_pct=score("ramalyze")["outlier_percentage"],
                    rotamer_outlier_pct=score("rotalyze")["outlier_percentage"])
    info=json.loads((dest/"qscore/qscore_summary.json").read_text())
    if info.get("status")!="completed" or not (dest/FILES["qscore"]).is_file():
        raise ValueError("No verified MapQ residue table.")
    return info["metrics"]


class Workstation:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.runtime = self.root / "runtime"
        self.data = self.root / "data"
        self.runs = self.root / "runs"
        self.runs.mkdir(exist_ok=True)
        lock = self.runtime / "ARCHIVED_SOURCE_LOCK.json"
        if digest(lock) != LOCK_HASH:
            raise ValueError("Unexpected historical runtime manifest.")
        self.sources = json.loads(lock.read_text())["branch"]
        for rel, expected in self.sources.items():
            if digest(self.runtime / rel) != expected:
                raise ValueError(f"Runtime file differs from frozen source: {rel}")
        self.stop = threading.Event()
        self.thread = None

    def connect(self):
        return sqlite3.connect(self.data / "jobs.sqlite3", timeout=15)

    def start(self):
        with closing(self.connect()) as c, c:
            for id_, raw in c.execute("SELECT id,payload FROM jobs").fetchall():
                job = json.loads(raw)
                if job["status"] == "local_running":
                    note = "Interrupted local run; no automatic retry or model promotion."
                    self.finish(job, note)
                    c.execute("UPDATE jobs SET payload=? WHERE id=?", (json.dumps(job), id_))
        self.stop.clear()
        self.thread = threading.Thread(target=self.loop, daemon=True, name="local-preflight")
        self.thread.start()

    @property
    def alive(self):
        return bool(self.thread and self.thread.is_alive())

    def close(self):
        self.stop.set()
        if self.thread:
            self.thread.join(timeout=15)

    def save(self, job, message=None):
        job["updated_at"] = now()
        if message:
            job["events"].append({"time":job["updated_at"], "message":message})
        with closing(self.connect()) as c, c:
            c.execute("UPDATE jobs SET payload=? WHERE id=?", (json.dumps(job),job["id"]))

    def claim(self):
        with closing(self.connect()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT payload FROM jobs WHERE json_extract(payload,'$.status')='local_queued' ORDER BY created LIMIT 1").fetchone()
            if row:
                job = json.loads(row[0])
                job.update(status="local_running", worker_connected=True, updated_at=now())
                job["events"].append({"time":job["updated_at"], "message":"Local worker claimed this task."})
                c.execute("UPDATE jobs SET payload=? WHERE id=?", (json.dumps(job),job["id"]))
                return job

    @staticmethod
    def finish(job, reason):
        job.update(status="technical_hold", hold_reason=reason, updated_at=now())
        for s in job["stages"]:
            if s["status"] == "running":
                s["status"] = "held"
        job["events"].append({"time":job["updated_at"],"message":reason})

    def loop(self):
        while not self.stop.is_set():
            job = None
            try:
                job = self.claim()
                if job:
                    self.execute(job)
            except Exception as exc:
                logging.exception("Local worker exception")
                if job:
                    self.finish(job, f"Local execution stopped: {exc}")
                    self.save(job)
            self.stop.wait(.5)

    def inputs(self, job, dest):
        paths = {}
        with closing(self.connect()) as c:
            for role, meta in job["inputs"].items():
                raw, = c.execute("SELECT payload FROM uploads WHERE id=? AND role=?", (meta["id"], role)).fetchone()
                upload = self.data / "uploads" / json.loads(raw)["stored_name"]
                if digest(upload) != meta["sha256"]:
                    raise ValueError(f"Stored {role} failed hash verification.")
                if role in ("map","half1","half2"):
                    md = meta["metadata"]
                    size = 1
                    for n in md["grid"]:
                        size *= n
                    if size * 4 > MAP_LIMIT or md["axes"] != [1,2,3]:
                        raise ValueError("Map exceeds local diagnostic envelope or uses a non-XYZ axis order; no resampling.")
                    if upload.suffix == ".gz":
                        unpacked = dest / (role + ".map")
                        with gzip.open(upload,"rb") as f, unpacked.open("xb") as out:
                            total = 0
                            while block := f.read(1<<20):
                                total += len(block)
                                if total > MAP_LIMIT + (16<<20):
                                    raise ValueError("Decompressed map exceeds local staging limit.")
                                out.write(block)
                        upload = unpacked
                paths[role] = upload
        return paths

    def execute(self, job):
        d = self.runs / job["id"]
        d.mkdir(exist_ok=False)
        stages = {s["id"]:s for s in job["stages"]}
        stages["local_diagnostics"]["status"] = "running"
        self.save(job, "Verifying uploaded inputs before local execution.")
        paths = self.inputs(job,d)
        receipt = dict(pipeline=job["pipeline"], job=job["id"], source_manifest_sha256=LOCK_HASH,
                       inputs={k:v["sha256"] for k,v in job["inputs"].items()},
                       coordinate_actions=0, post_qc=False)
        if job["model_build_required"]:
            reason = "ModelAngelo is not deployed in this local worker. No initial model was generated."
        else:
            if digest(self.runtime / PROXY) != self.sources[PROXY]:
                raise ValueError("Frozen density diagnostic source failed verification.")
            args = [sys.executable, str(self.runtime/PROXY),"--model",paths["model"],
                    "--full-map",paths["map"],"--half-map-1",paths["half1"],"--half-map-2",paths["half2"],"--output-dir",d]
            with (d/"density.log").open("wb") as out:
                subprocess.run(args, stdout=out,stderr=subprocess.STDOUT,check=True,timeout=900,cwd=d)
            summary=json.loads((d/"residue_halfmap_density_proxy.summary.json").read_text())
            if summary.get("status") != "completed" or not (d/FILES["residues"]).is_file():
                raise ValueError("Incomplete density diagnostic.")
            job["density_diagnostic"]={k:summary[k] for k in ("residue_count","atom_total","atom_in_grid","support_class_counts")}
            receipt["density_diagnostic"]=job["density_diagnostic"]
            receipt["proxy_sha256"]=self.sources[PROXY]
            stages["local_diagnostics"]["status"]="completed"
            self.save(job, f"Half-map density diagnostic completed for {summary['residue_count']} residues; not formal initial QC.")
            stages["runtime"]["status"]="running"
            errors=[]
            for role, label in (("phenix","Phenix"),("mapq","MapQ")):
                self.save(job,"Running "+label+" on the uploaded initial model.")
                try:
                    result=validate_input(role,self.runtime,paths,job["resolution"],d)
                    job.setdefault("initial_validation",{})[role]=receipt[role]=result
                    job[role+"_complete"]=True
                    self.save(job,label+" input-model results verified.")
                except (OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
                    errors.append(label)
                    receipt[role+"_failure"]=str(exc)
                    self.save(job,label+" validation failed; see the local runner log.")
            if errors:
                reason="Input validation incomplete: "+", ".join(errors)+". No repair was started."
            else:
                stages["runtime"]["status"]="completed"
                reason="Uploaded-model scores are available. The frozen repair runner, including registration, FSC-Q, rescue and final QC, is not yet connected on this workstation."
            receipt["registration"]="not_checked"
        self.finish(job, reason)
        receipt["technical_hold"]=reason
        (d/FILES["receipt"]).write_text(json.dumps(receipt,indent=2),encoding="utf-8")
        job["receipt_available"]=True
        self.save(job)

    def retry_failed_validation(self, job_id, role):
        """Explicit operator retry of a failed input validator, not a repair resume."""
        if role not in ("phenix","mapq"):
            raise ValueError("Unknown validator")
        with closing(self.connect()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            (payload,)=c.execute("SELECT payload FROM jobs WHERE id=?", (job_id,)).fetchone()
            job=json.loads(payload)
            d=self.runs/job["id"]
            receipt=json.loads((d/FILES["receipt"]).read_text())
            if (job["status"]!="technical_hold" or job.get(role+"_complete")
                    or role+"_failure" not in receipt or receipt["post_qc"]
                    or job["coordinate_actions"] or job["model_build_required"]):
                raise ValueError("Not an eligible failed input validator")
            attempt=d/("retry-"+role+"-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
            attempt.mkdir()
            (attempt/"receipt-before.json").write_text(json.dumps(receipt,indent=2))
            job.update(status="local_running",hold_reason=None)
            stage=next(s for s in job["stages"] if s["id"]=="runtime")
            stage["status"]="running"
            job["events"].append({"time":now(),"message":"Retrying only "+role+" input validation after environment setup."})
            c.execute("UPDATE jobs SET payload=? WHERE id=?", (json.dumps(job),job_id))
        try:
            paths=self.inputs(job,attempt)
            result=validate_input(role,self.runtime,paths,job["resolution"],attempt)
            receipt[role]=job.setdefault("initial_validation",{})[role]=result
            job[role+"_complete"]=True
            # Retain the old log before publishing the newly verified result.
            import shutil
            artifact=Path(FILES["phenix" if role=="phenix" else "qscore"])
            if (d/artifact).exists():
                shutil.copy2(d/artifact,attempt/("previous-"+artifact.name))
            (d/artifact.parent).mkdir(exist_ok=True)
            shutil.copy2(attempt/artifact,d/artifact)
            del receipt[role+"_failure"]
            receipt.setdefault("validation_retries",[]).append({"role":role,"directory":attempt.name})
            job["events"].append({"time":now(),"message":role+" input-model results verified."})
            reason="Input validation incomplete; no repair was started."
            if all(job.get(r+"_complete") for r in ("mapq","phenix")):
                stage["status"]="completed"
                reason="Uploaded-model scores are available. The frozen repair runner, including registration, FSC-Q, rescue and final QC, is not yet connected on this workstation."
        except Exception as exc:
            receipt[role+"_failure"]=str(exc)
            reason="Input validation retry failed ("+role+"); no repair was started."
            raise
        finally:
            self.finish(job,reason)
            receipt["technical_hold"]=reason
            tmp=d/"receipt.retry.tmp"
            tmp.write_text(json.dumps(receipt,indent=2))
            tmp.replace(d/FILES["receipt"])
            self.save(job)
