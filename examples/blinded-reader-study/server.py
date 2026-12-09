"""Loopback-only aggregate reader. Model names and scoring keys are anonymous."""
import argparse
import hashlib
import json
import re
import shutil
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATIC = {"/":("index.html","text/html; charset=utf-8"), "/app.js":("app.js","text/javascript"), "/view.js":("view.js.gz","text/javascript"), "/metric-styles.js":("metric-styles.js","text/javascript"), "/style.css":("style.css","text/css"), "/preview.css":("preview.css","text/css")}

def serve(root,port,workspace=None):
    order_file=ROOT/"viewer-order.json"
    cases=json.loads(order_file.read_text())
    inventory=json.loads((ROOT/"assets.json").read_text())
    assert len(cases)==len(inventory)==len(set(e["case"] for e in cases))==9
    for i,(c,e) in enumerate(zip(cases,inventory),1):
        assert c["case"]==e["case"] and re.fullmatch(r"[0-9a-f]{16}",c["case"]) and sorted(c["order"])==list("xyz")
        assert c["url"]==f"https://github.com/WeiFeng0726/CryoForge/releases/download/blinded-reader-downloads-v2/Case-{i:02}.zip"
        folder=root/c["case"]
        assert (folder/"scene.json").is_file() and all((folder/(s+".cif.gz")).is_file() and (ROOT/"metrics"/c["case"]/(s+".json.gz")).is_file() for s in c["order"]), "Missing display assets: run prepare_local.py first"
    session=hashlib.sha256(b"aggregate-v2:"+order_file.read_bytes()).hexdigest()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def send(self,data,mime="application/json",coded=False,policy=None):
            if not isinstance(data,(bytes,Path)):
                data=json.dumps(data,allow_nan=False).encode()
            elif isinstance(data,Path) and not data.is_file():
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(data.stat().st_size if isinstance(data,Path) else len(data)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy",policy or "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' blob:; worker-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'")
            if coded:self.send_header("Content-Encoding","gzip")
            self.end_headers()
            if isinstance(data,Path):
                with data.open("rb") as f:shutil.copyfileobj(f,self.wfile)
            else:self.wfile.write(data)
        def do_GET(self):
            if self.headers.get("Host") not in {f"127.0.0.1:{port}",f"localhost:{port}"}:return self.send_error(403)
            if self.path.startswith("/workspace/"):
                item=self.path[len("/workspace/"):]
                if not workspace:
                    if item:return self.send_error(404)
                    self.send_response(302)
                    self.send_header("Location","https://github.com/WeiFeng0726/CryoForge/releases/tag/expert-review-workspace-v1")
                    self.end_headers()
                    return
                if item in ("","index.html"):
                    html=(workspace/"index.html").read_bytes().replace(b"blind/index.html#",b"/#")
                    return self.send(html,"text/html; charset=utf-8")
                if item=="workspace.css":return self.send(workspace/item,"text/css")
                ids="(?:9VJ4|9W9H|9LL0|9V3V|37IB)"
                if re.fullmatch(r"thumbs/"+ids+r"\.png",item):return self.send(workspace/item,"image/png")
                if item=="report.html" or re.fullmatch(r"cases/"+ids+"-expert.html",item):
                    policy="default-src 'self' blob: data:; script-src 'self' 'unsafe-inline' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'self'; base-uri 'none'; object-src 'none'"
                    return self.send(workspace/item,"text/html; charset=utf-8",policy=policy)
                return self.send_error(404)
            if self.path in STATIC:
                filename,mime=STATIC[self.path]
                return self.send(ROOT/filename,mime,filename.endswith(".gz"))
            if self.path=="/api/me":
                return self.send({"session":session,"aggregateAssignment":True,"completed":[0]*len(cases)})
            m=re.fullmatch(r"/api/case/([1-9])(?:/(?:(model|metrics)/([ABC])|map/(full|half1|half2)/([0-9]{1,4})))?",self.path)
            if not m:return self.send_error(404)
            c=cases[int(m[1])-1]; folder=root/c["case"]
            if m[2]:
                s=c["order"]["ABC".index(m[3])]
                if m[2]=="model":return self.send(folder/(s+".cif.gz"),"chemical/x-mmcif",True)
                return self.send(ROOT/"metrics"/c["case"]/(s+".json.gz"),"application/json",True)
            if m[4]:return self.send(folder/(m[4]+"-"+str(int(m[5]))+".gz"),"application/octet-stream",True)
            scene=json.loads((folder/"scene.json").read_text())
            for w in scene["windows"]:
                w["spans"]={a:w["spans"][s] for a,s in zip("ABC",c["order"])}
            scene["download"]=c["url"]
            return self.send(scene)
    with ThreadingHTTPServer(("127.0.0.1",port),Handler) as s:
        print(f"http://127.0.0.1:{port}/",flush=True)
        s.serve_forever()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--port",type=int,default=8781)
    p.add_argument("--data-dir",type=Path,default=ROOT/"data")
    p.add_argument("--workspace-dir",type=Path,help="Extracted expert review workspace (optional)")
    args=p.parse_args()
    serve(args.data_dir,args.port,args.workspace_dir)
