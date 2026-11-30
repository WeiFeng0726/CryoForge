"""Install a single immutable-input tutorial job; never submit an array or use old results."""
import argparse
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

HERE = Path(__file__).resolve().parent
EX = HERE.parents[1]/'examples/9W9H'
SAMPLE = 'EMD_65777__PDB_9w9h'
INIT = 'b7d03c48ceb7bbe52f2d53e62d6ed6d4534f1b199bcfb73a197a1d3ebb8735d8'
AF = {'P28741':'d7e0a7dfeba7072f1fe96005433e2dd217cdc2ac296cc774cef95bfd9b1ac9f2',
      'P70188':'b5a79befa77a947821c760d5cf6a300f89e9fc0410496bf85025881b2285f922',
      'Q61771':'103b75753306a30819a5bde03affc3750dc452fe5f2ad70b20eb1ed14826898d'}
def load(name,p):
    spec=importlib.util.spec_from_file_location(name,p)
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod
helper=load('tutorial_case',EX/'tools/case9w9h.py')
sha=helper.sha
def label(path):
    if not path.is_absolute() or not re.fullmatch(r'/[A-Za-z0-9_./+:-]+',str(path)) or '..' in path.parts:
        raise ValueError('Use simple absolute Linux paths without spaces or shell metacharacters: '+str(path))
    return path
def save(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x') as f: json.dump(obj,f,indent=2);f.write('\n')
def put(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(data)
def site(config):
    c={k:label(Path(v)) for k,v in json.loads(config.read_text()).items()}
    if set(c)!=set(json.loads((HERE/'site.example.json').read_text())):raise ValueError('Unexpected site configuration keys')
    xb=c['xmipp_build']/'src/xmipp/applications/programs'
    programs=[c['python'],c['chimera']/'bin/chimera',c['ccpem']/'bin/coot-mini-rsr',c['bsoft']/'bin/blocres',c['scipion']/'bin/python']
    programs += [c['phenix']/'bin'/('phenix.'+x) for x in ('validation_cryoem','ramalyze','rotalyze','cbetadev','clashscore')]
    programs += [xb/('xmipp_'+x) for x in ('volume_from_pdb','volume_align','image_convert','image_operate','transform_threshold','transform_morphology','pdb_label_from_volume')]
    bad=[str(x) for x in programs if not x.is_file() or not os.access(x,os.X_OK)]
    for x in [c['phenix']/'phenix_env.sh',c['mapq_cmd'],c['chimera']/'share/mapq/qscores.py']:
        if not x.is_file():bad.append(str(x))
    if bad:raise ValueError('Missing or non-executable native tools:\n'+'\n'.join(bad))
    subprocess.run([str(c['python']),'-I','-c','import Bio,gemmi,torch,torch_geometric,numpy,pandas,scipy,sklearn,mrcfile,requests; from cryoforge_agent.stage_policy import REPAIR_ACTIONS; assert REPAIR_ACTIONS'],check=True)
    return c,programs
def priors(cache,fetch):
    result={}
    for key,digest in AF.items():
        name=f'AF-{key}-F1-model_v6.pdb';p=cache/name
        if fetch and not p.exists():
            cache.mkdir(parents=True,exist_ok=True)
            with tempfile.TemporaryDirectory(dir=cache) as td:
                tmp=Path(td)/name
                with urllib.request.urlopen('https://alphafold.ebi.ac.uk/files/'+name,timeout=120) as src,tmp.open('xb') as dst:
                    shutil.copyfileobj(src,dst)
                if sha(tmp)!=digest:raise ValueError('Prior version differs: '+name)
                os.link(tmp,p)
        if sha(p)!=digest:raise ValueError('Wrong sequence prior: '+name)
        result[str(p)]=digest
    return result

def adapt_template(name, contents, root, python):
    if name=='cpu_batch18.py':
        contents=contents.replace(b'from preflight18 import run',b'from tutorial_preflight import run')
        contents=contents.replace(b"job=os.environ['SLURM_JOB_ID']",b"job=__import__('allocate_check').worker_id()")
    contents=contents.replace(b"not os.getenv('SLURM_JOB_ID') or not socket.gethostname().startswith('cnode')",
                              b"not __import__('allocate_check').tutorial_worker()")
    if name=='common_case.sh':
        contents=contents.split(b'require_cnode() {')[0]+f'require_cnode() {{ "{python}" "{root}/allocate_check.py" >/dev/null; }}\n'.encode()
    return contents

def deploy(root,c,programs,maps,afcache):
    job=load('allocation',HERE/'allocate_check.py').worker_id()
    if root.exists() or root.parent.resolve()!=root.parent:raise ValueError('Run root must be new and have an existing physical parent')
    for p in (HERE,EX,maps,afcache):
        if root==p or root in p.parents or p in root.parents:raise ValueError('Keep installation, inputs and run root separate')
    af=priors(afcache,False)
    for p,h in [(EX/'inputs/initial.pdb',helper.MODEL),(EX/'inputs/initializer.cif',INIT),(EX/'inputs/runtime_chain_sequences.fasta',helper.FASTA)]:
        if sha(p)!=h:raise ValueError('Wrong input: '+str(p))
    hashes={str(maps/n):h for n,h in helper.MAPS.items()}
    if not all(sha(Path(p))==h for p,h in hashes.items()):raise ValueError('Experimental map hash mismatch')
    root.mkdir(mode=0o700)
    home=root/'site'; data=root/'project-data'
    keys={'RUN_ROOT':root,'TOOLS_HOME':home,'PROJECT_DATA':data,'SITE_STORAGE':root/'storage',
          'SITE_USER':'reader','SLURM_ACCOUNT':'site','CCPEM':c['ccpem'],'BSOFT':c['bsoft']}
    def render(b):
        t=b.decode('utf-8-sig').replace('/opt/ccpem-1.6.0',str(c['ccpem'])).replace('/opt/bsoft',str(c['bsoft']))
        for k,v in keys.items():t=t.replace('@'+k+'@',str(v))
        t=t.replace(str(home/'apps/phenix-2.0-5936-cuda12'),str(c['phenix']))
        t=t.replace(str(home/'.conda/envs/mapagent/bin/python'),str(c['python']))
        if re.search(r'@[A-Z_]{3,}@',t):raise ValueError('Unresolved deployment setting')
        return t.encode()
    index=json.loads((HERE/'runtime-sources.sha256.json').read_bytes())
    seen=set()
    with tarfile.open(HERE/'runtime-sources.tar.gz','r:gz') as ar:
        for m in ar:
            if not m.isfile() or m.name in seen or m.name not in index or Path(m.name).parts[0]!='site' or '..' in Path(m.name).parts:raise ValueError('Unexpected source member')
            b=ar.extractfile(m).read()
            if hashlib.sha256(b).hexdigest()!=index[m.name]:raise ValueError(m.name)
            put(root/m.name,render(b));seen.add(m.name)
    if seen!=set(index):raise ValueError('Incomplete support archive')
    provenance={r['file']:r['export_sha256'] for r in json.loads((HERE.parent/'SYNC_PROVENANCE.json').read_bytes())}
    def original(p):
        if provenance[p.relative_to(HERE.parents[1]).as_posix()]!=sha(p):raise ValueError('Distribution file changed: '+str(p))
        return p.read_bytes()
    for p in sorted((HERE/'templates').rglob('*.in')):
        rel=p.relative_to(HERE/'templates').with_suffix('');b=render(original(p))
        put(root/rel,adapt_template(rel.name,b,root,c['python']))
    for n in ('tutorial_preflight.py','allocate_check.py'):put(root/n,(HERE/n).read_bytes())
    for s in (0,2,3):
        if s==0:dest=data/'models/stage0_safety_weighted_q_20260607'
        else:
            text=(root/'slurm/phase06_route_gnnrl.sbatch').read_text()
            dest=Path(re.search(rf'^STAGE{s}_RUN=(.+)$',text,flags=re.M)[1])
        if data not in dest.parents:raise ValueError('Invalid model installation destination')
        for p in sorted((HERE/'models'/f'stage{s}').iterdir()):
            b=original(p); put(dest/(p.stem if p.suffix=='.in' else p.name),render(b) if p.suffix=='.in' else b)
    suite=home/'map_agent_suite'; nr=home/'map_agent_next_round_current'
    def alias(source,dest):
        dest.parent.mkdir(parents=True,exist_ok=True);dest.symlink_to(source,target_is_directory=source.is_dir())
    alias(c['xmipp_build'],suite/'tools/scipion/software/em/xmipp3-v5/build_phenix')
    alias(c['scipion'],home/'.conda/envs/scipion3')
    q=suite/'tools/bin/qscore_mapq'
    put(q,f'#!/bin/bash\nexec "{c["python"]}" "{c["mapq_cmd"]}" "$@" "{c["chimera"]}"\n'.encode());q.chmod(0o755)
    alias(c['chimera']/'bin/chimera',suite/'tools/bin/chimera')
    env=f'''export MAP_AGENT_SUITE_HOME={suite} MAP_AGENT_CODE_ROOT={nr} MAP_AGENT_SUITE_ROOT={nr}/map_agent_suite
export MAP_AGENT_PYTHON={c["python"]} PYTHON_BIN={c["python"]} PHENIX={c["phenix"]} PHENIX_PREFIX={c["phenix"]}
export PATH={c["python"].parent}:{c["phenix"]}/bin:{suite}/tools/bin:{c["bsoft"]}/bin:$PATH
export PYTHONNOUSERSITE=1
unset PYTHONHOME
'''
    put(suite/'use_map_agent_suite.sh',env.encode())
    put(nr/'env_next_round.sh',(env+'export MAP_AGENT_QC_POLICY_VERSION=${MAP_AGENT_QC_POLICY_VERSION:-v2}\nexport MAP_AGENT_QC_EVIDENCE_MODE=${MAP_AGENT_QC_EVIDENCE_MODE:-benchmark}\nexport MAP_AGENT_PRIOR_REPLACE_MODE=${MAP_AGENT_PRIOR_REPLACE_MODE:-local}\n').encode())
    sys.path.insert(0,str(root))
    from intake import header
    from intake18 import payload
    grids=[header(Path(p)) for p in hashes]
    if not all(g==grids[0] for g in grids):raise ValueError('Grid mismatch')
    vox={p:payload(Path(p),grids[0]) for p in hashes}
    if len(set(vox.values()))!=3:raise ValueError('Duplicate volume')
    fasta=EX/'inputs/runtime_chain_sequences.fasta'
    ready=root/'inputs/9W9H/READY.json'
    save(ready,dict(status='ready',runtime_gold_used=False,fasta=str(fasta),hashes={**hashes,str(fasta):helper.FASTA},grid=grids[0],voxel_sha256=vox,
         canonical_sha256=helper.MODEL,priors=af,maps=dict(zip(('full','half1','half2'),hashes))))
    save(root/'initializers/9W9H/READY.json',dict(status='ready',model=str(EX/'inputs/initializer.cif'),model_sha256=INIT,input_receipt_sha256=sha(ready)))
    save(root/'cohort.json',[dict(pdb='9W9H',emd='65777',resolution=2.83)])
    names='case_id priority pdb_id emd_id resolution_A sample_id scientific_focus expected_chain_count expected_modeled_residues chain_roles important_interfaces'.split()
    with (root/'case_manifest.tsv').open('x',newline='') as f:
        w=csv.writer(f,delimiter='\t',lineterminator='\n');w.writerow(names);w.writerow(['9W9H',1,'9W9H','65777',2.83,SAMPLE,'Kinesin-2',3,1199,'NONE','NONE'])
    (root/'samples'/SAMPLE).mkdir(parents=True);(root/'logs').mkdir()
    branch={p.relative_to(root).as_posix():sha(p) for folder in ('scripts','slurm') for p in (root/folder).iterdir() if p.is_file()}
    ext={str(p):sha(p) for folder in (home,data) for p in folder.rglob('*') if p.is_file() and not p.is_symlink()}
    ext.update({str(p):sha(p) for p in [*programs,c['mapq_cmd'],c['phenix']/'phenix_env.sh']})
    resources={p.name:[line.split(None,1)[1] for line in p.read_text().splitlines() if line.startswith(('#SBATCH --cpus-per-task=','#SBATCH --mem=','#SBATCH --time='))] for p in (root/'slurm').glob('*.sbatch')}
    for p in (root/'slurm').iterdir():subprocess.run(['bash','-n',str(p)],check=True)
    inputs={n:sha(root/n) for n in ('cohort.json','case_manifest.tsv')}
    save(root/'ARCHIVED_SOURCE_LOCK.json',dict(branch=branch,external=ext,resources=resources,input_files=inputs))
    save(root/'ADAPTER_SOURCE_LOCK.json',{p.name:sha(p) for p in root.glob('*.py')})
    save(root/'RESCUE_SOURCE_LOCK.json',{**ext,**{str(root/k):h for k,h in {**branch,**inputs}.items()}})
    save(root/'SUBMISSION.json',dict(case='9W9H',job=job,source_sha256=sha(root/'ARCHIVED_SOURCE_LOCK.json'),adapter_sha256=sha(root/'ADAPTER_SOURCE_LOCK.json')))
    print('Prepared one new 9W9H run:',root,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
    s.add_parser('doctor').add_argument('site',type=Path)
    s.add_parser('priors').add_argument('cache',type=Path)
    a=s.add_parser('prepare')
    for k in ('site','root','maps','afcache'):a.add_argument(k,type=Path)
    a=p.parse_args()
    if a.command=='priors':priors(a.cache.resolve(),True)
    else:
        c,exe=site(a.site)
        if a.command=='prepare':deploy(label(a.root.absolute()),c,exe,a.maps.resolve(),a.afcache.resolve())
        else:print('Verified native entry points and scientific Python imports.')
