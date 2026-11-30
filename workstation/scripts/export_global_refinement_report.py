"""Package evaluated paired coordinates in the standard offline CryoForge workbench."""
import argparse
import base64
import csv
import hashlib
import io
import json
import mimetypes
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import gemmi
import mrcfile
import numpy as np
from scipy.ndimage import gaussian_filter


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jsonb(obj):
    return json.dumps(obj, allow_nan=False, separators=(",", ":")).encode()


def read_json(path):
    return json.loads(path.read_bytes())


def tsv(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file, delimiter="\t"))


def key(chain, seq, icode=""):
    return f"{chain.strip()}:{int(seq)}{(icode or '').strip()}"


def viewer_cif(model):
    # Some grafted residues have author IDs but no label IDs. Normalize
    # metadata for Mol* without modifying any coordinates or download bytes.
    doc = gemmi.cif.read(str(model))
    block = doc.sole_block()
    table = block.find("_atom_site.", ["auth_asym_id", "label_asym_id", "label_entity_id"])
    by_chain = {}
    for row in table:
        if row[1] not in (".", "?") and row[2] not in (".", "?"):
            by_chain.setdefault(row[0], set()).add((row[1], row[2]))
    for row in table:
        if row[1] in (".", "?") or row[2] in (".", "?"):
            matches = [pair for pair in by_chain.get(row[0], ())
                       if all(row[i] in (".", "?", pair[i - 1]) for i in (1, 2))]
            if len(matches) != 1:
                raise ValueError(f"Cannot resolve display label IDs for author chain {row[0]}")
            row[1], row[2] = matches[0]
    return doc.as_string().encode()


def records(model, qc, expected):
    # The native normalization is independently bound to the exact export endpoint.
    if digest(model) != expected:
        raise ValueError("Coordinate hash mismatch")
    proof = read_json(qc / "validation_input.input.json")
    if proof["source_sha256"] != expected or digest(qc / "validation_input.cif") != proof["output_sha256"]:
        raise ValueError("Native validation not bound to this endpoint")
    if (qc / "native_qc/model.sha256").read_text().split()[0] != proof["output_sha256"]:
        raise ValueError("Native validation copy mismatch")
    summary = read_json(qc / "qscore/qscore_summary.json")
    if summary["status"] != "completed" or summary["return_code"]:
        raise ValueError("Incomplete Q-score")
    scores = {key(s["chain_id"], s["residue_index"]): float(s["q_score"])
              for s in tsv(qc / "qscore/qscore_residue_scores.tsv")}
    structure = gemmi.read_structure(str(model))
    if len(structure) != 1:
        raise ValueError("Expected one model")
    residues, locations = [], {}
    for chain in structure[0]:
        for residue in chain:
            rid = key(chain.name, residue.seqid.num, residue.seqid.icode)
            ca = residue.find_atom("CA", "*")
            aa = gemmi.find_tabulated_residue(residue.name)
            if not ca or not aa.is_amino_acid():
                continue
            residues.append(dict(key=rid, chain=chain.name, seq=residue.seqid.num,
                                 icode=residue.seqid.icode.strip(), name=residue.name,
                                 code=aa.one_letter_code.upper(), xyz=list(ca.pos), q=scores.get(rid)))
            atomset = {}
            for atom in residue:
                name = (atom.name, atom.altloc, atom.element.name)
                if name in atomset:
                    raise ValueError(f"Ambiguous atom identity: {rid} {name}")
                atomset[name] = atom.pos
            locations[rid] = atomset
    by_key = {r["key"]: r for r in residues}
    if len(residues) != len(by_key) or not set(scores) <= set(by_key):
        raise ValueError("Ambiguous residue mapping or mismatched Q-score table")
    validation = {}
    for name in ("ramalyze", "rotalyze", "clashscore"):
        path = qc / "native_qc" / (name + ".json")
        item = read_json(path)
        part = dict(source_sha256=digest(path), source_file=path.name, analyzed_at=item.get("time_analyzed"),
                    summary=item.get("summary_results"), source_record_count=len(item["flat_results"]), records=[])
        for x in item["flat_results"]:
            rid = key(x["chain_id"], x["resseq"], x.get("icode", ""))
            if rid not in by_key:
                continue
            row = dict(key=rid, altloc=x.get("altloc", "").strip(), outlier=bool(x["outlier"]))
            if name == "clashscore":
                row.update(target=key(x["target_chain_id"], x["target_resseq"], x.get("target_icode", "")),
                           atom=x["name"].strip(), target_atom=x["target_name"].strip(), overlap_A=abs(x["overlap"]))
            elif name == "ramalyze":
                row.update(phi=x["phi"], psi=x["psi"], score=x["score"], classification=x["rama_type"],
                           residue_type=x["res_type"])
            else:
                row.update(score=x["score"], classification=x["evaluation"], chi=x["chi_angles"])
            part["records"].append(row)
        validation[name] = part
    for residue in residues:
        rid = residue["key"]
        residue["rama"] = [v for v in validation["ramalyze"]["records"] if v["key"] == rid and v["outlier"]]
        residue["rotamer"] = [v for v in validation["rotalyze"]["records"] if v["key"] == rid and v["outlier"]]
        residue["clashes"] = [v for v in validation["clashscore"]["records"] if rid in (v["key"], v["target"])]
        residue["max_overlap_A"] = max((v["overlap_A"] for v in residue["clashes"]), default=None)
    return dict(residues=residues, validation=validation), locations, scores


def density(raw, roles, out):
    ca = np.array([v["xyz"] for role in roles.values() for v in role["residues"]])
    with mrcfile.mmap(raw, mode="r", permissive=False) as m:
        h = m.header
        if tuple(map(int, (h.mapc, h.mapr, h.maps))) != (1, 2, 3):
            raise ValueError("Expected XYZ display map")
        pitch = np.array(m.voxel_size.tolist())
        start, origin = np.array([h.nxstart, h.nystart, h.nzstart]), np.array(h.origin.tolist())
        if np.any(start) and np.any(origin):
            raise ValueError("Resolve dual grid origins before export")
        off = origin + start * pitch
        low = np.maximum(np.floor((ca.min(0)-8-off)/pitch).astype(int), 0)
        high = np.minimum(np.ceil((ca.max(0)+8-off)/pitch).astype(int)+1, np.array(m.data.shape[::-1]))
        cropped = np.array(m.data[low[2]:high[2],low[1]:high[1],low[0]:high[0]], dtype=np.float32)
        reduced = gaussian_filter(cropped,.65)[::2,::2,::2]
        with mrcfile.new(out) as x:
            x.set_data(np.ascontiguousarray(reduced))
            x.voxel_size = tuple(pitch*2)
            x.header.origin = tuple(off+low*pitch)
            x.update_header_stats()
    return dict(source_sha256=digest(raw), preview_sha256=digest(out), downsample=2, display_only=True,
                isovalue=float(reduced.mean()+1.2*reduced.std()), voxel_A=(pitch*2).tolist())


OFFLINE = r"""
const config = JSON.parse(document.getElementById('case-package').textContent);
const caseRoot = '/cases/' + config.id + '/';
const apiRoot = '/api/examples/' + config.id;
const blob = (type, value) => new Blob([Uint8Array.from(atob(value), c => c.charCodeAt(0))], {type});
const blobs = new Map(Object.entries(config.resources).map(([path,[type,value]]) => [path,blob(type,value)]));
const caseFile = blobs.get(caseRoot+'case.json');
blobs.set(apiRoot,caseFile);
blobs.set(apiRoot+'/archive',blobs.get(caseRoot+'results.zip'));
blobs.set('/api/examples',new Blob(['[',caseFile,']'],{type:'application/json'}));
blobs.set('/api/jobs',new Blob(['[]'],{type:'application/json'}));
blobs.set('/api/health',new Blob(['{"mode":"offline-report","worker_connected":false}'],{type:'application/json'}));
window.cryoViewerModule=URL.createObjectURL(blob('text/javascript',config.viewer));
function localPath(input) {
  const url=new URL(typeof input==='string' ? input : (input?.url ?? String(input)),location.href);
  return (url.origin===location.origin || (url.protocol==='file:' && location.protocol==='file:'))
    ? url.pathname.match(/\/(cases|api)\/.*$/)?.[0] : undefined;
}
const rawFetch=window.fetch.bind(window);
window.fetch=(input,init) => {
  const key=localPath(input);
  if(!key) return rawFetch(input,init);
  const method=init?.method ?? input?.method ?? 'GET';
  return Promise.resolve(blobs.has(key) && method.toUpperCase()==='GET'
    ? new Response(blobs.get(key),{status:200})
    : Response.json({detail:'This is a read-only offline CryoForge result.'},{status:503}));
};
const urls = new Map();
function resource(key) {
  if(!urls.has(key)) urls.set(key,URL.createObjectURL(blobs.get(key)));
  return urls.get(key);
}
const xhr=XMLHttpRequest.prototype.open;
XMLHttpRequest.prototype.open=function(method,url,...args) {
  const key=localPath(url);
  return xhr.call(this,method,method.toUpperCase()==='GET' && blobs.has(key) ? resource(key) : url,...args);
};
document.addEventListener('click', e => {
  const a=e.target.closest?.('a[href]');
  if(!a) return;
  const key=localPath(a.href);
  if(!key) return;
  e.preventDefault();
  if(blobs.has(key)) {
    const download=document.createElement('a');
    download.href=resource(key);
    download.download=key.endsWith('/archive') ? 'CryoForge_'+config.id+'_review.zip' : key.split('/').pop();
    download.click();
  }
},true);
if(!location.hash) history.replaceState(null,'','#/examples/'+config.id);
"""


def bundle_html(dist, package, target):
    index = (dist/"index.html").read_text(encoding="utf-8")
    scripts = re.findall(r'<script type="module"[^>]* src="(/assets/[^"]+)"></script>', index)
    css = re.findall(r'<link rel="stylesheet"[^>]* href="(/assets/[^"]+)"\s*/?>', index)
    view, = sorted((dist/"assets").glob("molecular-viewer-*.js"))
    script, = scripts
    stylesheet, = css
    app = (dist/script.lstrip("/")).read_text(encoding="utf-8")
    if "cryoViewerModule" not in app:
        raise ValueError("Build the workstation with offline viewer support")
    package["viewer"] = base64.b64encode(view.read_bytes()).decode()
    payload = jsonb(package).decode().replace("<", r"\u003c")
    app = app.replace("</script", r"<\/script").replace("</SCRIPT", r"<\/SCRIPT")
    index = re.sub(r'<link rel="icon"[^>]+>\s*','',index)
    index = re.sub(r'<link rel="stylesheet"[^>]* href="/assets/[^"]+"\s*/?>',
                   lambda _: "<style>"+(dist/stylesheet.lstrip("/")).read_text(encoding="utf-8")+"</style>", index)
    inject = f'<script type="application/json" id="case-package">{payload}</script><script>{OFFLINE}</script>'
    html = re.sub(r'<script type="module"[^>]* src="/assets/[^"]+"></script>',
                  lambda _: inject+'<script type="module">'+app+'</script>',index)
    target.write_text(html,encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("baseline", "run", "full-map", "dist", "output"):
        p.add_argument("--"+k, type=Path, required=True)
    p.add_argument("--case", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--emd", required=True)
    a = p.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", a.case):
        raise ValueError("Invalid case id")
    if a.output.exists() or a.output.suffix != ".html":
        raise ValueError("Choose a new .html output path")
    run = a.run
    result, fit, maps = (read_json(run/name) for name in ("result.json","input-lock.json","map-qc.json"))
    if not (result["candidate_sha256"] == maps["candidate_sha256"] and
            result["baseline_sha256"] == fit["baseline_sha256"] and
            digest(a.full_map) == fit["observed_files"]["map"] and
            result["gold_used"] is False and maps["halfmap2_used_for_fitting"] is False):
        raise ValueError("Model, map, or held-out-half evidence mismatch")
    src = {"initial": a.baseline, "final": run/"global_candidate.cif"}
    sha = {"initial":result["baseline_sha256"], "final":result["candidate_sha256"]}
    roles, coords, scores = {}, {}, {}
    for role, native in (("initial", "parent"),("final", "candidate")):
        qc = run/"native"/native
        roles[role], coords[role], scores[role] = records(src[role], qc, sha[role])
    if coords["initial"].keys()!=coords["final"].keys():
        raise ValueError("Expected coordinate-only refinement")
    changed = []
    for v in roles["initial"]["residues"]:
        rid = v["key"]
        m, n = coords["initial"][rid],coords["final"][rid]
        if m.keys()!=n.keys():
            raise ValueError(f"Changed atom inventory: {rid}")
        if any(m[k].dist(n[k])>0.1 for k in m):
            changed.append(v)
    regions = []
    for v in sorted(changed,key=lambda x:(x["chain"],x["seq"],x["icode"])):
        if regions and v["chain"]==regions[-1]["chain"] and v["seq"]==regions[-1]["end"]+1 and not v["icode"]:
            row=regions[-1]
            row["end"]=v["seq"];row["keys"].append(v["key"]);row["edited"].append(v["seq"])
        else:
            regions.append(dict(id=f"{a.case}-motion-{len(regions)+1}", chain=v["chain"],start=v["seq"],end=v["seq"],
                                keys=[v["key"]],edited=[v["seq"]],added=0,kind="backbone"))
    for row in regions:
        sample = [k for k in row.pop("keys") if all(k in scores[v] for v in src)]
        row.update(count=len(row["edited"]),paired_n=len(sample),final_n=len(sample),q_scope="paired",
                   q_initial=sum(scores["initial"][k] for k in sample)/len(sample) if sample else None,
                   q_final=sum(scores["final"][k] for k in sample)/len(sample) if sample else None)
    b,c=result["native_parent"],result["native_candidate"]
    metrics=[dict(key=k,initial=x,final=y,scope=scope,unit=unit,higher_better=better,n=None)
             for k,x,y,scope,unit,better in [
        ("clash", b["clashscore"]["clashscore"],c["clashscore"]["clashscore"],"whole model","score",False),
        ("qscore",b["qscore"],c["qscore"],"whole model","score",True),
        ("rama",b["ramalyze"]["outlier_percentage"],c["ramalyze"]["outlier_percentage"],"whole model","%",False),
        ("map_cc_mask",b["cc"]["CC_mask"],c["cc"]["CC_mask"],"whole model","CC",True),
        ("half2_fixed_cc",maps["whole_fixed_parent_mask"]["before_half2"],maps["whole_fixed_parent_mask"]["after_half2"],
         "Fixed CryoForge mask; half-map 2 not fitted","CC",True),
    ]]
    disp = a.output.with_suffix(".density.map")
    density_meta=density(a.full_map,roles,disp)
    root=f"/cases/{a.case}/"
    density_meta["url"]=root+"density.map"
    display = {role: viewer_cif(model) for role, model in src.items()}
    proof=dict(model_sha256=sha,viewer_model_sha256={k:hashlib.sha256(v).hexdigest() for k,v in display.items()},
               runtime_gold_used=False,metric_source="Paired native validation generated for this refinement",
               region_numbering="Author residue IDs",edited_definition="At least one matched atom moved more than 0.1 A")
    note=(f"{maps['all_residues']['down_both_by_0p02']} of {maps['all_residues']['n']} residues lose at least 0.02 local CC "
          "on both half maps. The original CryoForge post-QC model remains the released result.")
    case=dict(id=a.case,name=a.title,description="CryoForge post-QC baseline compared with one map-restrained whole-model proposal.",
              emd=a.emd,resolution=fit["resolution_A"],pipeline="Local whole-model refinement review",status="completed",example=True,
              comparison=dict(baseline_label="CryoForge post-QC",candidate_label="Refinement candidate",review_note=note),
              models={k:root+v for k,v in (("initial","baseline-view.cif"),("final","candidate-view.cif"))},
              downloads={k:root+v for k,v in (("initial","baseline.cif"),("final","candidate.cif"))},
              model_residues={k:len(v["residues"]) for k,v in roles.items()},
              edited_residues=len(changed),added_residues=0,regions=regions,metrics=metrics,qscores=scores,
              density=density_meta,artifact_url=f"/api/examples/{a.case}/archive",source=proof)
    out=io.StringIO(newline="")
    writer=csv.DictWriter(out,fieldnames=["chain","start","end","count","q_initial","q_final","paired_n"],extrasaction="ignore")
    writer.writeheader();writer.writerows(regions)
    files={"case.json":jsonb(case),"baseline.cif":a.baseline.read_bytes(),"candidate.cif":src["final"].read_bytes(),
           "review.json":jsonb(dict(case=a.case,model_sha256=sha,source=proof["metric_source"],records_scope="native_validation",roles=roles)),
           "unresolved.json":jsonb(dict(case=a.case,source_model_sha256=sha["final"],import_status="not_imported",issues=[],coverage_note="No staged action ledger applies to this evaluated whole-model proposal. Use the paired local density, peptide and native validation tables.")),
           "provenance.json":jsonb(proof),"metrics.json":jsonb(metrics),"repair_regions.csv":out.getvalue().encode(),"density.map":disp.read_bytes()}
    bfr=io.BytesIO()
    with ZipFile(bfr,"w",ZIP_DEFLATED) as z:
        for filename,value in files.items():
            if filename!="density.map": z.writestr(filename,value)
        for leaf in ("input-lock.json","coordinate-audit.json","map-qc.json","result.json","paired_local_density.tsv","peptide_distances.tsv"):
            z.write(run/leaf,leaf)
    files["results.zip"]=bfr.getvalue()
    files.update({"baseline-view.cif":display["initial"],"candidate-view.cif":display["final"]})
    def mime(name):
        return "text/plain" if name.endswith(".cif") else mimetypes.guess_type(name)[0] or "application/octet-stream"
    config=dict(id=a.case,resources={root+name:[mime(name),base64.b64encode(value).decode()] for name,value in files.items()})
    bundle_html(a.dist,config,a.output)
    print(a.output)


if __name__ == "__main__":
    main()
