"""Read the trusted station publisher's private handoff; never update a run."""
import csv
import hashlib
import io
import json
import os
import re
import stat
import zipfile
import zlib
from pathlib import Path


CASE = "CF-5046197C14"
ARCHIVE_URL = f"/api/jobs/{CASE}/archive"
SHA = re.compile(r"[0-9a-f]{64}")
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _().%-]{0,79}")
MAX_ARCHIVE = 128 << 20


def require(condition):
    if not condition:
        raise ValueError("Unverified continuation handoff")


def private_file(runs, *parts):
    # Callers supply fixed, server-owned names. Reject links/junctions throughout.
    path = Path(runs).absolute()
    for part in (None, *parts):
        if part is not None:
            path = path / part
        info = path.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    require(stat.S_ISREG(info.st_mode))
    return path


def read_bounded(path, limit):
    with path.open("rb") as f:
        require(0 < os.fstat(f.fileno()).st_size <= limit)
        data = f.read(limit + 1)
    require(0 < len(data) <= limit)
    return data


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def record(runs, name, sha):
    raw = read_bounded(private_file(runs, CASE, "continuation", name), 16 << 10)
    doc = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    require(isinstance(doc, dict) and type(doc.get("schema_version")) is int
            and doc["schema_version"] == 1 and doc.get("job_id") == CASE
            and doc.get("uploaded_model_sha256") == sha)
    return doc


def count(value):
    require(type(value) is int and 0 <= value <= 2**53 - 1)
    return value


def label(value):
    require(isinstance(value, str) and LABEL.fullmatch(value))
    return value


def progress(value):
    if value is None:
        return None
    require(isinstance(value, dict))
    done, total = value.get("completed"), value.get("total")
    if done is not None:
        count(done)
    if total is not None:
        count(total)
    require(done is None or total is None or done <= total)
    return dict(completed=done, total=total, unit=label(value.get("unit")))


def private_record(runs, *parts):
    raw = read_bounded(private_file(runs, CASE, "continuation", *parts), 128 << 10)
    doc = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    require(isinstance(doc, dict))
    return doc, hashlib.sha256(raw).hexdigest()


def evidence_record(runs, *parts):
    doc, sha = private_record(runs, *parts)
    require(doc.get("job") == CASE)
    return doc, sha


EVIDENCE_ERRORS = (OSError, KeyError, ValueError, TypeError, RecursionError, csv.Error)
SAMPLE = "EMD_65103__PDB_9vj4"
RUNTIME = ("runtime", "samples", SAMPLE, "cryoforge_v1_runtime")


def stage1_events(runs, release_sha, gate_sha):
    release, sha07 = evidence_record(runs, "supervision", "07.release.json")
    started, _ = private_record(runs, *RUNTIME, "local_stage_receipts", "07.started.json")
    require(release["sample"] == SAMPLE and release["stage"] == started["key"] == "07"
            and release["scope"] == "same_initial_local_replay"
            and release["primary_confirmed_gates_and_stage_budget"] is True
            and started["primary_release_sha256"] == sha07 and SHA.fullmatch(release["source_sha256"])
            and started["source_sha256"] == release["source_sha256"])
    routed, _ = evidence_record(runs, *RUNTIME, "local_phase06_complete.json")
    require(routed["phase06_finished"] is True and routed["primary_release_sha256"] == release["phase06_release_sha256"])
    # Phase06 filenames carry timestamps; only the exact receipt digest selects one.
    supervision = private_file(runs, CASE, "continuation", "supervision", "07.release.json").parent
    for candidate in supervision.glob("phase06-*.release.json"):
        if not re.fullmatch(r"phase06-[0-9]{8}T[0-9]{12}Z\.release\.json", candidate.name):
            continue
        try:
            phase06, sha06 = evidence_record(runs, "supervision", candidate.name)
        except EVIDENCE_ERRORS:
            continue
        if sha06 == release["phase06_release_sha256"]:
            require(phase06["sample"] == SAMPLE and phase06["scope"] == "local_phase06_only"
                    and phase06["verified_initial_inputs"] is True and phase06["preflight_sha256"] == gate_sha
                    and phase06["frozen_input_release_sha256"] == release_sha)
            break
    else:
        raise ValueError("No bound Phase06 release")

    directory = (*RUNTIME, "stage1_connectivity", "all_gap")
    snapshot, _ = private_record(runs, *directory, "all_gap_progress.json")
    require(snapshot["sample_id"] == SAMPLE and snapshot["init_mode"] == "with_sequence")
    totals = {key: count(snapshot[key + "_event_count"]) for key in ("attempted", "accepted", "rejected")}
    n = totals["attempted"]
    require(n == totals["accepted"] + totals["rejected"])
    try:
        ledger = read_bounded(private_file(runs, CASE, "continuation", *directory, "all_gap_events.tsv"), 4 << 20)
    except FileNotFoundError:
        require(n == 0)
        return totals
    # The writer replaces the decision TSV before publishing the JSON snapshot.
    # A newer ledger row is not part of the published snapshot yet.
    rows = csv.DictReader(io.StringIO(ledger.decode("utf-8-sig")), delimiter="\t", strict=True)
    require(rows.fieldnames and rows.fieldnames.count("accepted") == rows.fieldnames.count("step_index") == 1)
    accepted = 0
    for index in range(1, n + 1):
        row = next(rows, None)
        require(row and row["step_index"] == str(index) and row["accepted"] in ("True", "False"))
        accepted += row["accepted"] == "True"
    require(accepted == totals["accepted"])
    return totals


def mapped_chains(check):
    require(check["status"] == "passed" and isinstance(check["chains"], list) and check["chains"])
    rows = []
    seen = set()
    for row in check["chains"]:
        chain = label(row["runtime"])
        modeled, length = count(row["modeled"]), count(row["construct_length"])
        require(chain not in seen and 0 < length and modeled <= length
                and count(row["unmodeled"]) == length - modeled)
        seen.add(chain)
        rows.append(dict(chain=chain, modeled=modeled, construct_length=length))
    require(sum(r["modeled"] for r in rows) == count(check["residues"]))
    return rows


def zero_integer_shifts(checks):
    comparisons = {
        "full_half_registration": {"half1_to_map", "half2_to_map", "half_mean_to_map", "half2_to_half1"},
        "model_map_registration": {"model_to_map", "model_to_half1", "model_to_half2"},
    }
    for key, expected in comparisons.items():
        block = checks[key]
        require(block["measurement_status"] == "completed" and isinstance(block["measurements"], dict)
                and set(block["measurements"]) == expected)
        for row in block["measurements"].values():
            xyz = row["moving_to_reference_xyz_voxels"]
            require(isinstance(xyz, list) and len(xyz) == 3 and
                    all(type(v) is int and v == 0 for v in xyz) and count(row["equal_max_voxels"]) == 1)
    return "no_integer_shift"


def fscq_evidence(runs, release_sha):
    invocation, _ = evidence_record(runs, "fscq_invocation.json")
    require(invocation["preflight_sha256"] == release_sha and SHA.fullmatch(invocation["source_sha256"]))
    result = {"invocation_recorded": True}
    try:
        receipt, _ = evidence_record(runs, "fscq_receipt.json")
        require(receipt["local_execution"] is True and
                all(type(receipt[k]) is int for k in ("program_exit", "gate_exit")))
        for key in ("summary_sha256", "residues_sha256"):
            require(receipt[key] is None or SHA.fullmatch(receipt[key]))
        result["receipt"] = {k: receipt[k] for k in ("program_exit", "gate_exit", "summary_sha256", "residues_sha256")}
    except EVIDENCE_ERRORS:
        pass
    return result


def input_evidence(runs, job):
    gate, gate_sha = evidence_record(runs, "preflight", "gate.json")
    checks = gate["checks"]
    provenance = checks["upload_provenance"]
    roles = {"model", "map", "half1", "half2", "sequence"}
    uploads = {role: job["inputs"][role]["sha256"] for role in roles}
    require(provenance["status"] == "passed" and set(provenance["uploads"]) == roles)
    for role, sha in uploads.items():
        attested = provenance["uploads"][role]
        require(SHA.fullmatch(sha) and attested["id"] == job["inputs"][role]["id"])
        for key in ("upload", "local_frozen", "frozen_receipt", "upload_record", "run_receipt"):
            require(attested["hashes"][key] == sha)

    result = {}
    try:
        release, release_sha = evidence_record(runs, "phase05_input_release.json")
    except FileNotFoundError:
        release = None
    if release is not None:
        # A conflicting handoff must not be combined with an otherwise plausible gate.
        require(release["uploaded_sha256"] == uploads and release["local_fft_diagnostic_sha256"] == gate_sha)
        original = release["original_preflight"]
        require(isinstance(provenance["frozen_member_sha256"], dict))
        preparations = [v for k,v in provenance["frozen_member_sha256"].items() if k.endswith("/PREPARATION.json")]
        if (release["status"] == "passed" and release["final_qc"] is False and
                original["phase"] == "preflight" and original["status"] == "completed" and
                type(original["exit_code"]) is int and original["exit_code"] == 0 and
                preparations == [release["frozen_preparation_sha256"]] and SHA.fullmatch(preparations[0])):
            result["original_gate_verified"] = True
            try:
                result["fscq"] = fscq_evidence(runs, release_sha)
            except EVIDENCE_ERRORS:
                pass
            try:
                result["stage1_events"] = stage1_events(runs, release_sha, gate_sha)
            except EVIDENCE_ERRORS:
                pass
    for name, read in (("chains", lambda: mapped_chains(checks["chain_mapping"])),
                       ("spatial_diagnostic", lambda: zero_integer_shifts(checks))):
        try:
            result[name] = read()
        except EVIDENCE_ERRORS:
            pass
    return result


def verified_bundle(runs, sha):
    proof = record(runs, "final-proof.json", sha)
    require(proof.get("frozen_qc_passed") is True)
    retained = count(proof.get("final_retained_count"))
    for key in ("archive_sha256", "final_model_sha256"):
        require(isinstance(proof.get(key), str) and SHA.fullmatch(proof[key]))
    blob = read_bounded(private_file(runs, CASE, "continuation", "final.zip"), MAX_ARCHIVE)
    require(hashlib.sha256(blob).hexdigest() == proof["archive_sha256"])
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        names = archive.namelist()
        models = set(names) & {"final.pdb", "final.cif"}
        require(len(models) == 1 and len(names) == len(set(names))
                and set(names) <= models | {"qc.json", "provenance.json", "retained.tsv", "counts.tsv"})
        require(sum(item.file_size for item in archive.infolist()) <= MAX_ARCHIVE)
        for item in archive.infolist():
            require(item.orig_filename == item.filename and not item.flag_bits & 1
                    and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG)
                    and item.compress_type in (zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED))
        name = models.pop()
        require(0 < archive.getinfo(name).file_size <= 64 << 20 and archive.testzip() is None)
        with archive.open(name) as model:
            require(hashlib.file_digest(model, "sha256").hexdigest() == proof["final_model_sha256"])
    return retained, blob


def read_continuation(station, job):
    """Return only verified display fields and, when proved, the exact checked bytes."""
    if station is None or job["id"] != CASE:
        return None, None
    try:
        sha = job["inputs"]["model"]["sha256"]
        require(isinstance(sha, str) and SHA.fullmatch(sha))
        doc = record(station.runs, "status.json", sha)
        state = doc.get("state")
        require(state in ("queued", "running", "held", "failed", "completed"))
        result = dict(state=state, stage=label(doc.get("stage")), progress=progress(doc.get("progress")),
                      final_retained_count=None, final_download_url=None)
    except (OSError, KeyError, TypeError, ValueError, RecursionError):
        return None, None
    reason = doc.get("reason")
    if isinstance(reason, str) and 0 < len(reason) <= 512 and reason.strip() and reason.isprintable():
        result["reason"] = reason
    try:
        evidence = input_evidence(station.runs, job)
        if evidence:
            result["evidence"] = evidence
    except EVIDENCE_ERRORS:
        pass
    if state == "completed":
        try:
            retained, blob = verified_bundle(station.runs, sha)
        except (OSError, ValueError, RuntimeError, zipfile.BadZipFile, EOFError, zlib.error):
            result["state"] = "awaiting_proof"
        else:
            result.update(final_retained_count=retained, final_download_url=ARCHIVE_URL)
            return result, blob
    return result, None
