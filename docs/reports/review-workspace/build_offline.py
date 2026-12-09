"""Package the approved reports with the blinded viewer, without organizer inputs."""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import shutil
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
VIEW = HERE.parents[2] / "examples" / "blinded-reader-study"
IDS = ("9VJ4", "9W9H", "9LL0", "9V3V", "37IB")

def build(reports, data, thumbs, out):
    out.mkdir(parents=True,exist_ok=False)
    for d in ("cases","thumbs","blind","blind/assets"): (out/d).mkdir()
    for n in ("index.html","workspace.css","report.html"): shutil.copyfile(HERE/n,out/n)
    for pdb in IDS:
        shutil.copyfile(reports/f"{pdb}-expert.html",out/"cases"/f"{pdb}-expert.html")
        shutil.copyfile(thumbs/f"{pdb}.png",out/"thumbs"/f"{pdb}.png")
    dest=out/"blind"
    for n in ("style.css","preview.css","metric-styles.js","app.js","MOLSTAR-LICENSE"):
        shutil.copyfile(VIEW/n,dest/n)
    (dest/"view.js").write_bytes(gzip.decompress((VIEW/"view.js.gz").read_bytes()))
    shutil.copyfile(HERE/"offline-data.js",dest/"offline-data.js")
    html=(VIEW/"index.html").read_text(encoding="utf8")
    assert html.count('<nav class="review-nav"')==1 and html.count('<script src="/metric-styles.js">')==1
    assert html.count('href="/workspace/"')==1
    html=html.replace('href="/workspace/"','href="../index.html"')
    html=html.replace('<script src="/metric-styles.js">','<script src="review-index.js"></script><script src="offline-data.js"></script><script src="/metric-styles.js">')
    (dest/"index.html").write_text(html.replace('href="/','href="').replace('src="/','src="'),encoding="utf8")
    manifest=VIEW/"viewer-order.json"
    entries=json.loads(manifest.read_bytes())
    assert len(entries)==9
    session=hashlib.sha256(b"aggregate-v2:"+manifest.read_bytes()).hexdigest()
    index={"session":{"completed":[0]*9,"aggregateAssignment":True,"session":session},"cases":[]}
    for i,item in enumerate(entries,1):
        folder=data/item["case"]
        scene=json.loads((folder/"scene.json").read_bytes())
        assert sorted(item["order"])==list("xyz")
        for w in scene["windows"]:
            w["spans"]={k:w["spans"][s] for k,s in zip("ABC",item["order"])}
        scene["download"]=item["url"]
        index["cases"].append(scene)
        sub=f"case{i}"
        (dest/"assets"/sub).mkdir()
        def emit(name, source):
            key=sub+"/"+name
            with (dest/"assets"/(key+".js")).open("wb") as f:
                f.write(b'window.cfReviewPart("'+key.encode()+b'","')
                f.write(base64.b64encode(source.read_bytes()))
                f.write(b'");')
        for label,slot in zip("ABC",item["order"]):
            emit("model-"+label,folder/(slot+".cif.gz"))
            emit("metrics-"+label,VIEW/"metrics"/item["case"]/(slot+".json.gz"))
        for j in range(len(scene["windows"])+1):
            for m in ("full","half1","half2"): emit(f"{m}-{j}",folder/f"{m}-{j}.gz")
    (dest/"review-index.js").write_text("window.cfReviewIndex="+json.dumps(index,separators=(",",":"),allow_nan=False)+";",encoding="utf8")
    with ZipFile(out.with_suffix(".zip"),"x",ZIP_DEFLATED,compresslevel=5) as z:
        for p in sorted(out.rglob("*")):
            if p.is_file(): z.write(p,p.relative_to(out))

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for arg in ("reports","data","thumbs","out"): ap.add_argument(arg,type=Path)
    build(**vars(ap.parse_args()))
