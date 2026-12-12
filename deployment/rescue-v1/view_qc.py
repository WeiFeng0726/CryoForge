"""Verify a freshly collected tutorial ZIP and build an offline QC report."""
import argparse
from hashlib import sha256
from html import escape
import json
from pathlib import Path, PurePosixPath
import re
from zipfile import ZipFile


def report(archive, dest, expected_job, *, announce=True):
    with ZipFile(archive) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or 'SHA256SUMS' not in names:raise ValueError('Invalid package manifest')
        ledger={p:h for h,p in (line.split('  ',1) for line in z.read('SHA256SUMS').decode().splitlines())}
        if set(ledger)!=set(names)-{'SHA256SUMS'} or 'final.cif' not in ledger:raise ValueError('Incomplete package')
        blobs={}
        for name,h in ledger.items():
            path=PurePosixPath(name)
            if path.is_absolute() or '..' in path.parts or not re.fullmatch(r'[A-Za-z0-9_./-]+',name):raise ValueError(name)
            data=z.read(name)
            if sha256(data).hexdigest()!=h:raise ValueError('Checksum mismatch: '+name)
            blobs[name]=data
        stages=('initial_qc','stage1','connectivity_rescue','stage23','rescue_final')
        rows=[]
        for stage in stages:
            rec=json.loads(blobs['receipts/'+stage+'.json'])
            if str(rec['job'])!=str(expected_job) or rec['status']!='completed' or not rec['phases'] or not all(p['exit_code']==0 and p['status']=='completed' for p in rec['phases']):
                raise ValueError('Wrong job or incomplete stage: '+stage)
            rows.append(f'<tr><td>{stage}</td><td>{len(rec["phases"])}</td><td>{escape(rec["utc"])}</td></tr>')
        if rec['phases'][-1]['phase']!='phase20_rescue_final_qc.sbatch':raise ValueError('Missing final validation')
        q=json.loads(blobs['qc/qscore/qscore_summary.json'])
        clash=json.loads(blobs['qc/residue_geometry/clashscore.json'])
        qv=q['metrics'].get('overall_average_q')
        if qv is None:qv=q['metrics'].get('average_q_score')
        cs=[v['clashscore'] for v in clash['summary_results'].values()]
        if len(cs)!=1 or q['status']!='completed' or q['return_code']!=0:raise ValueError('Ambiguous final metrics')
        dest.mkdir(exist_ok=False)
        for name,data in blobs.items():
            p=dest/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        (dest/'SHA256SUMS').write_bytes(z.read('SHA256SUMS'))
    links=''.join(f'<li><a href="{escape(n)}">{escape(n)}</a></li>' for n in sorted(blobs) if n.startswith('qc/'))
    html=f'''<!doctype html><html lang="en"><meta charset="utf-8"><title>9W9H | Final QC</title>
<style>body{{max-width:54rem;margin:3rem auto;font:16px/1.55 system-ui;color:#20313b;padding:0 1rem}}td,th{{padding:.3rem 1rem .3rem 0;text-align:left}}code{{overflow-wrap:anywhere}}a{{color:#125c83}}</style>
<h1>9W9H | Final model and QC</h1><p>{'Local run' if str(expected_job).startswith('local-') else 'Slurm job'} {escape(str(expected_job))}. Five phase groups completed.</p>
<p><a download href="final.cif">Download final coordinates (mmCIF)</a> &middot; <a href="SHA256SUMS">Checksums</a></p>
<p>Final model SHA-256: <code>{ledger["final.cif"]}</code></p>
<h2>Final validation</h2><p>Q-score: {escape(str(qv))} &nbsp; Clashscore: {escape(str(cs[0]))}</p>
<h2>Execution</h2><table><tr><th>Stage group</th><th>Phase records</th><th>Started (UTC)</th></tr>{''.join(rows)}</table>
<h2>Evidence files</h2><ul>{links}</ul></html>'''
    (dest/'QC.html').write_text(html,encoding='utf-8')
    if announce:
        print('Verified job',expected_job,'model SHA-256',ledger['final.cif'],'Q-score',qv,'clashscore',cs[0])
        print(dest/'QC.html')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('new_directory',type=Path)
    p.add_argument('--job',required=True);a=p.parse_args()
    if not re.fullmatch(r'[0-9]+|local-[0-9a-f]{12}',a.job):p.error('Expected a Slurm job number or a local run ID.')
    report(a.archive,a.new_directory,a.job)
