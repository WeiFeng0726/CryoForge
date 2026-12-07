import collections
import hashlib
import json
import math
import mimetypes
import os
import re
import secrets
import shutil
import sqlite3
import threading
import time
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get("CF_REVIEW_DB", ROOT.parent/"responses.sqlite"))
READERS = json.loads((ROOT/"config.json").read_text())
SESSIONS = {}
LIMIT = collections.deque()
LOCK = threading.Lock()
STATIC = {"app.js","view.js","style.css"}
os.umask(0o077)
with sqlite3.connect(DB) as db:
    db.execute("CREATE TABLE IF NOT EXISTS scores(reader TEXT, target INTEGER, model TEXT, density INTEGER, geometry INTEGER, connectivity INTEGER, readiness INTEGER, minutes REAL, note TEXT, updated TEXT, PRIMARY KEY(reader,target,model))")

class Handler(BaseHTTPRequestHandler):
    server_version = "Review"
    def log_message(self, fmt, *args): pass
    def out(self, status, data=b"", mime="application/json", cookie=None, gz=False):
        file = isinstance(data,Path)
        if not file and not isinstance(data,bytes): data=json.dumps(data,allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(data.stat().st_size if file else len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' blob:; worker-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if cookie: self.send_header("Set-Cookie",cookie)
        if gz: self.send_header("Content-Encoding","gzip")
        self.end_headers()
        if file:
            with data.open("rb") as f: shutil.copyfileobj(f,self.wfile)
        else: self.wfile.write(data)
    def session(self):
        ck=SimpleCookie()
        try: ck.load(self.headers.get("Cookie",""))
        except Exception: return None
        v=ck.get("review"); self.sid=v.value if v else ""
        with LOCK:
            row=SESSIONS.get(self.sid)
            if row and row[1]>time.monotonic(): return row[0]
    def scores(self,r,n):
        with sqlite3.connect(DB) as db:
            db.row_factory=sqlite3.Row
            return {v["model"]:dict(v) for v in db.execute("SELECT model,density,geometry,connectivity,readiness,minutes,note FROM scores WHERE reader=? AND target=?",(r,n))}
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=="/": return self.out(200,ROOT/"index.html","text/html; charset=utf-8")
        if path[1:] in STATIC:
            p=path[1:]
            return self.out(200,ROOT/(p+(".gz" if p=="view.js" else "")),"text/css" if p.endswith("css") else "text/javascript",gz=p=="view.js")
        r=self.session()
        if not r: return self.out(401,{"error":"Invitation required"})
        if path=="/api/me":
            with sqlite3.connect(DB) as db:
                counts=dict(db.execute("SELECT target, COUNT(*) FROM scores WHERE reader=? GROUP BY target",(r["id"],)))
            return self.out(200,{"completed":[counts.get(i,0) for i in range(1,10)],"session":self.tab_tag()})
        match=re.fullmatch(r"/api/case/([1-9])(?:/(model/[ABC]|map/(?:full|half1|half2)/[0-9]{1,4}))?",path)
        if not match: return self.out(404)
        n=int(match[1]); case,order=r["order"][n-1]; base=ROOT/"data"/case
        what=match[2]
        if not what:
            scene=json.loads((base/"scene.json").read_text())
            for w in scene["windows"]:
                spans=w["spans"];w["spans"]={l:spans[s] for l,s in zip("ABC",order)}
            scene["scores"]=self.scores(r["id"],n)
            return self.out(200,scene)
        if what.startswith("model"):
            return self.out(200,base/(order["ABC".index(what[-1])]+".cif.gz"),"chemical/x-mmcif",gz=True)
        _,kind,num=what.split("/")
        p=base/(kind+"-"+str(int(num))+".gz")
        return self.out(200,p,"application/octet-stream",gz=True) if p.is_file() else self.out(404)
    def tab_tag(self):
        return hashlib.sha256(("rating-tab:"+self.sid).encode()).hexdigest()
    def do_POST(self):
        origin=self.headers.get("Origin")
        if origin and (urlsplit(origin).netloc!=self.headers.get("Host") or urlsplit(origin).scheme not in ("http","https")): return self.out(403)
        if self.headers.get("Content-Type","").split(";")[0]!="application/json": return self.out(415)
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 2<=size<=8192: return self.out(413)
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict): return self.out(400)
        except (ValueError,UnicodeError): return self.out(400)
        cookie="; Path=/; HttpOnly; SameSite=Strict"+("; Secure" if os.environ.get("CF_REVIEW_HTTPS")=="1" else "")
        if self.path=="/api/login":
            now=time.monotonic()
            with LOCK:
                while LIMIT and LIMIT[0]<now-60: LIMIT.popleft()
                if len(LIMIT)>=24:return self.out(429)
                key=hashlib.sha256(str(data.get("code","")).encode()).hexdigest()
                if key not in READERS:
                    LIMIT.append(now)
                    return self.out(401)
                for sid,(_,until) in list(SESSIONS.items()):
                    if until<=now: SESSIONS.pop(sid)
                token=secrets.token_urlsafe(32); SESSIONS[token]=(READERS[key],now+12*3600)
            return self.out(200,{},cookie="review="+token+cookie)
        r=self.session()
        if not r:return self.out(401)
        if self.path=="/api/logout":
            with LOCK: SESSIONS.pop(self.sid,None)
            return self.out(200,{},cookie="review=; Max-Age=0"+cookie)
        if self.path!="/api/score":return self.out(404)
        if self.headers.get("X-Review-Session")!=self.tab_tag():return self.out(409)
        n=data.get("case");m=data.get("model")
        vals=[data.get(k) for k in ("density","geometry","connectivity","readiness")]
        minute=data.get("minutes");note=data.get("note","")
        if type(n)!=int or not 1<=n<=9 or m not in ("A","B","C") or not all(type(v)==int and 1<=v<=5 for v in vals):return self.out(400)
        if minute is not None and (type(minute) not in (int,float) or not math.isfinite(minute) or not 0<=minute<=10000):return self.out(400)
        if not isinstance(note,str) or len(note)>1500:return self.out(400)
        with sqlite3.connect(DB) as db:
            db.execute("INSERT OR REPLACE INTO scores VALUES(?,?,?,?,?,?,?,?,?,datetime('now'))",(r["id"],n,m,*vals,minute,note))
        return self.out(200,{"saved":True})

if __name__=="__main__":
    ThreadingHTTPServer(("127.0.0.1",int(os.environ.get("CF_REVIEW_PORT","8781"))),Handler).serve_forever()
