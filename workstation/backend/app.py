"""Local preview API. Accepts inputs but never dispatches a CryoForge repair."""
from contextlib import asynccontextmanager, closing
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import struct
import uuid
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from backend.reviews import attach_reviews
from backend.desktop_tools import attach_desktop_tools
from backend.continuation import CASE, private_file, read_continuation

ROOT=Path(__file__).resolve().parents[1]
EXAMPLES=ROOT/'public/cases'
ROLES={'model':('.pdb','.cif','.mmcif'),'map':('.map','.mrc','.ccp4','.map.gz','.mrc.gz','.ccp4.gz'),
       'half1':('.map','.mrc','.ccp4','.map.gz','.mrc.gz','.ccp4.gz'),
       'half2':('.map','.mrc','.ccp4','.map.gz','.mrc.gz','.ccp4.gz'),'sequence':('.fasta','.fa','.faa','.fas')}
LIMITS={'model':64<<20,'sequence':2<<20,'map':2<<30,'half1':2<<30,'half2':2<<30}


def now():return datetime.now(timezone.utc).isoformat()


def map_metadata(path):
    opener=gzip.open if str(path).endswith('.gz') else open
    with opener(path,'rb') as f:h=f.read(1024)
    if len(h)<1024:raise ValueError('Map header is incomplete (expected at least 1024 bytes).')
    endian='<'
    nx,ny,nz,mode=struct.unpack_from('<4i',h)
    if not all(0<n<=65536 for n in (nx,ny,nz)):
        endian='>';nx,ny,nz,mode=struct.unpack_from(endian+'4i',h)
    if not all(0<n<=65536 for n in (nx,ny,nz)) or mode not in (0,1,2,6,12):raise ValueError('Unsupported or invalid real-space MRC/CCP4 map.')
    if nx*ny*nz*{0:1,1:2,2:4,6:2,12:2}[mode]>8<<30:raise ValueError('Uncompressed map exceeds the local preview limit of 8 GiB.')
    sampling=struct.unpack_from(endian+'3i',h,28);cell=struct.unpack_from(endian+'3f',h,40)
    if any(x<=0 for x in sampling) or any(not 0<x<1e6 for x in cell):raise ValueError('Map has invalid grid sampling or cell dimensions.')
    origin=list(struct.unpack_from(endian+'3f',h,196));axes=list(struct.unpack_from(endian+'3i',h,64))
    if not all(math.isfinite(v) for v in origin) or sorted(axes)!=[1,2,3]:raise ValueError('Map origin or axis order is invalid.')
    return dict(grid=[nx,ny,nz],mode=mode,voxel=[c/n for c,n in zip(cell,sampling)],
                origin=origin,start=list(struct.unpack_from(endian+'3i',h,16)),axes=axes)


def inspect_file(role,path):
    if role in {'map','half1','half2'}:return map_metadata(path)
    if role=='model':
        import gemmi
        st=gemmi.read_structure(str(path))
        if len(st)!=1:raise ValueError('Provide one coordinate model, not a multi-model ensemble.')
        protein=[r for c in st[0] for r in c if gemmi.find_tabulated_residue(r.name).is_amino_acid()]
        n=sum(a.name=='CA' for r in protein for a in r)
        if not n:raise ValueError('No protein C-alpha atoms were found in the model.')
        if not all(math.isfinite(v) for r in protein for a in r for v in a.pos):raise ValueError('Model contains non-finite coordinates.')
        return dict(chains=len(st[0]),residues=n,models=len(st))
    text=path.read_text(encoding='utf-8-sig');parts=[]
    for line in text.splitlines():
        line=line.strip()
        if not line:continue
        if line.startswith('>'):parts.append([])
        elif not parts:raise ValueError('FASTA sequence must begin with a > header.')
        elif re.fullmatch('[A-Za-z*]+',line):parts[-1].append(line)
        else:raise ValueError('FASTA contains unsupported sequence characters.')
    seqs=[''.join(p) for p in parts]
    if not seqs or any(not s for s in seqs):raise ValueError('FASTA includes an empty sequence.')
    return dict(sequences=len(seqs),residues=sum(len(s.rstrip('*')) for s in seqs))


class JobRequest(BaseModel):
    name:str=Field(min_length=1,max_length=100)
    resolution:float=Field(gt=0,le=100)
    input_mode:Literal['existing_model','build_from_map']='existing_model'
    uploads:dict[str,str]


def create_app(data_dir=None, station=None, frontend_dir=None):
    data=Path(data_dir) if data_dir else ROOT/'data'
    data.mkdir(parents=True,exist_ok=True);(data/'uploads').mkdir(exist_ok=True)
    db=data/'jobs.sqlite3'
    with closing(sqlite3.connect(db)) as conn:
        conn.execute('PRAGMA journal_mode=WAL')
        conn.execute('CREATE TABLE IF NOT EXISTS uploads (id TEXT PRIMARY KEY, role TEXT, payload TEXT)')
        conn.execute('CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, created TEXT, payload TEXT)');conn.commit()
    @asynccontextmanager
    async def lifespan(_app):
        if station:station.start()
        try:yield
        finally:
            if station:station.close()
    app=FastAPI(title='CryoForge Local Workspace',version='0.1.0',docs_url='/api/docs',openapi_url='/api/openapi.json',lifespan=lifespan)
    if station:
        app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost","127.0.0.1"])
        @app.middleware("http")
        async def check_origin(request,call_next):
            if request.method not in ("GET","HEAD","OPTIONS"):
                origin=request.headers.get("origin")
                if origin and origin!=f"http://{request.headers.get('host','')}":
                    return JSONResponse({"detail":"Local same-origin requests only."},status_code=403)
            return await call_next(request)
    app.add_middleware(CORSMiddleware,allow_origins=['http://127.0.0.1:5178','http://localhost:5178'],allow_credentials=False,
                       allow_methods=['GET','POST'],allow_headers=['Content-Type'])

    def connect():return closing(sqlite3.connect(db,timeout=15))

    def load_job(job_id):
        with connect() as conn:row=conn.execute('SELECT payload FROM jobs WHERE id=?',(job_id,)).fetchone()
        if not row:raise HTTPException(404,'Task not found.')
        return json.loads(row[0])

    @app.get('/api/health')
    def health():return dict(status='ok',mode='local-workstation' if station else 'local-preview',worker_connected=bool(station and station.alive),pipeline='historical-rescue-v1',version='0.1.0')

    @app.get('/api/examples')
    def examples():return json.loads((EXAMPLES/'index.json').read_text())

    @app.get('/api/examples/{case}')
    def example(case:str):
        if case not in {'37IB','9LL0','9V3V','9VJ4','9W9H'}:raise HTTPException(404,'Example not found.')
        return json.loads((EXAMPLES/case/'case.json').read_text())

    @app.get('/api/examples/{case}/archive')
    def archive(case:str):
        if case not in {'37IB','9LL0','9V3V','9VJ4','9W9H'}:raise HTTPException(404,'Example not found.')
        return FileResponse(EXAMPLES/case/'results.zip',media_type='application/zip',filename=f'CryoForge_{case}_results.zip')

    @app.post('/api/uploads/{role}')
    async def upload(role:str,file:UploadFile=File(...)):
        if role not in ROLES:raise HTTPException(400,'Unknown file role.')
        name=Path((file.filename or '').replace('\\','/')).name[:240]
        suffix=next((s for s in sorted(ROLES[role],key=len,reverse=True) if name.lower().endswith(s)),None)
        if not suffix:raise HTTPException(400,f'Unsupported {role} file. Accepted: '+', '.join(ROLES[role]))
        ident=uuid.uuid4().hex;path=data/'uploads'/(ident+suffix);size=0;digest=hashlib.sha256()
        try:
            with path.open('xb') as dest:
                while block:=await file.read(1<<20):
                    size+=len(block)
                    if size>LIMITS[role]:raise ValueError(f'{role} file exceeds the upload limit.')
                    dest.write(block);digest.update(block)
            if not size:raise ValueError('The uploaded file is empty.')
            metadata=inspect_file(role,path)
            result=dict(id=ident,role=role,name=name,size=size,sha256=digest.hexdigest(),metadata=metadata,
                        stored_name=path.name,uploaded_at=now())
            with connect() as conn:
                conn.execute('INSERT INTO uploads VALUES (?,?,?)',(ident,role,json.dumps(result)));conn.commit()
            return {k:v for k,v in result.items() if k!='stored_name'}
        except Exception as error:
            path.unlink(missing_ok=True)
            raise HTTPException(400,str(error)) from error
        finally:await file.close()

    @app.post('/api/jobs',status_code=201)
    def submit(request:JobRequest):
        if not request.name.strip():raise HTTPException(400,'Task name cannot be blank.')
        build=request.input_mode=='build_from_map'
        required=set(ROLES)-({'model'} if build else set())
        if set(request.uploads)!=required:
            detail=('Full map, two independent half maps and FASTA are required. Do not include a model in build-from-map mode.'
                    if build else 'Model, full map, two half maps and FASTA are required.')
            raise HTTPException(400,detail)
        inputs={}
        with connect() as conn:
            for role,ident in request.uploads.items():
                if not re.fullmatch('[a-f0-9]{32}',ident):raise HTTPException(400,'Invalid upload identifier.')
                row=conn.execute('SELECT role,payload FROM uploads WHERE id=?',(ident,)).fetchone()
                if not row or row[0]!=role:raise HTTPException(400,'Upload is missing or belongs to a different file role.')
                inputs[role]=json.loads(row[1])
        if inputs['half1']['sha256']==inputs['half2']['sha256']:raise HTTPException(400,'Half maps are identical. Supply the two independent half-map files.')
        ref=inputs['map']['metadata']
        for role in ('half1','half2'):
            meta=inputs[role]['metadata']
            for field in ('grid','voxel','origin','start','axes'):
                if len(meta[field])!=len(ref[field]) or any(abs(a-b)>1e-4 for a,b in zip(meta[field],ref[field])):
                    raise HTTPException(400,f'{role} and full map have different {field}. Registration review is required.')
        ident='CF-'+uuid.uuid4().hex[:10].upper()
        stages=[dict(id='upload',label='Files received',status='completed'),
                dict(id='format',label='Format and grid checks',status='completed')]
        if build:
            stages.extend([dict(id='map_registration',label='Full/half-map registration',status='not_started'),
                           dict(id='model_build',label='ModelAngelo initial modeling',status='not_started')])
        stages.extend([dict(id='registration',label='Model-map registration and chain mapping',status='not_started'),
                       dict(id='initial_qc',label='Initial QC',status='not_started'),
                       dict(id='repair',label='CryoForge repair',status='not_started'),
                       dict(id='qc',label='Final QC',status='not_started')])
        result=dict(id=ident,name=request.name.strip(),resolution=request.resolution,created_at=now(),updated_at=now(),
            status='awaiting_worker',example=False,pipeline='historical-rescue-v1',
            input_mode=request.input_mode,model_build_required=build,
            initial_model_source='modelangelo_pending' if build else 'uploaded',
            inputs={role:{k:v for k,v in item.items() if k!='stored_name'} for role,item in inputs.items()},
            stages=stages,
            checks=dict(format='passed',map_grid='passed',spatial_registration='not_checked',chain_mapping='not_checked',initial_qc='not_checked'),
            worker_connected=False,coordinate_actions=0,
            events=[dict(time=now(),message='Input files saved.'),dict(time=now(),message='Format and map-grid checks completed.'),
                    dict(time=now(),message='ModelAngelo requested; initial modeling has not started.' if build else 'Uploaded model is the repair starting point. No initial modeling requested.'),
                    dict(time=now(),message='Awaiting compute worker connection. No repair has been submitted.')])
        if station:
            result.update(status='local_queued',worker_connected=station.alive)
            stages[2:2]=[dict(id='local_diagnostics',label='Input density diagnostic',status='not_started'),
                         dict(id='runtime',label='Local validation tools',status='not_started')]
            result['events'][-1]['message']='Queued for the local workstation.'
        with connect() as conn:
            conn.execute('INSERT INTO jobs VALUES (?,?,?)',(ident,result['created_at'],json.dumps(result)));conn.commit()
        return result

    @app.get('/api/jobs')
    def jobs():
        with connect() as conn:rows=conn.execute('SELECT payload FROM jobs ORDER BY created DESC').fetchall()
        return [with_continuation(json.loads(r[0])) for r in rows]

    def with_continuation(job):
        if not station or job['id'] != CASE:
            return job
        # Only the private publisher can provide this overlay, never an old DB field.
        job.pop('continuation', None)
        overlay, _ = read_continuation(station, job)
        return {**job, 'continuation': overlay} if overlay else job

    @app.get('/api/jobs/{job_id}')
    def job(job_id:str):return with_continuation(load_job(job_id))

    @app.post('/api/jobs/{job_id}/cancel')
    def cancel(job_id:str):
        with connect() as conn:
            conn.execute('BEGIN IMMEDIATE')
            row=conn.execute('SELECT payload FROM jobs WHERE id=?',(job_id,)).fetchone()
            if not row:raise HTTPException(404,'Task not found.')
            result=json.loads(row[0])
            if result['status'] not in ('awaiting_worker','local_queued'):raise HTTPException(409,'Only a queued task can be cancelled.')
            result.update(status='cancelled',updated_at=now())
            result['events'].append(dict(time=now(),message='Task cancelled before compute submission.'))
            conn.execute('UPDATE jobs SET payload=? WHERE id=?',(json.dumps(result),job_id));conn.commit()
        return result

    @app.get('/api/jobs/{job_id}/archive')
    def job_archive(job_id:str, request:Request):
        job = load_job(job_id)
        if station and job_id == CASE:
            origin = request.headers.get('origin')
            site = request.headers.get('sec-fetch-site')
            if ((origin and origin != str(request.base_url).rstrip('/'))
                    or (site and site not in ('none','same-origin'))):
                raise HTTPException(403, 'Local same-origin download only.')
            _, blob = read_continuation(station, job)
            if blob is not None:
                # Serve the verified snapshot, not a path reopened after the check.
                return Response(blob, media_type='application/zip', headers={
                    'Content-Disposition': f'attachment; filename="{CASE}_final.zip"',
                    'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff',
                    'Cross-Origin-Resource-Policy': 'same-origin'})
        raise HTTPException(409,'No verified Post-QC repair result exists for this task.')

    if station:
        @app.get('/api/jobs/{job_id}/diagnostics/{artifact}')
        def diagnostic(job_id:str,artifact:str):
            from backend.workstation import FILES
            job=load_job(job_id)
            name=FILES.get(artifact)
            if not name:raise HTTPException(404,'Diagnostic unavailable.')
            if job_id == CASE:
                flag = {'receipt':'receipt_available', 'residues':'density_diagnostic',
                        'phenix':'phenix_complete', 'qscore':'mapq_complete'}[artifact]
                if not job.get(flag):raise HTTPException(404,'Diagnostic unavailable.')
                try:path = private_file(station.runs, CASE, *Path(name).parts)
                except (OSError, ValueError):raise HTTPException(404,'Diagnostic unavailable.')
            else:
                if job['status']!='technical_hold':raise HTTPException(404,'Diagnostic unavailable.')
                path=station.runs/job['id']/name
                if not path.is_file():raise HTTPException(404,'Diagnostic unavailable.')
            return FileResponse(path,filename=job['id']+'_'+path.name)

    attach_reviews(app, db, EXAMPLES)
    attach_desktop_tools(app, EXAMPLES)
    frontend = Path(frontend_dir) if frontend_dir is not None else ROOT/'dist'
    if frontend.is_dir():app.mount('/',StaticFiles(directory=frontend,html=True),name='frontend')
    return app


app=create_app()
