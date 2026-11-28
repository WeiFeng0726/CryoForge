"""Human review inbox. Requests are not approved budgets or executable jobs."""
from contextlib import closing
from datetime import datetime, timezone
import csv
import hashlib
import io
import json
from pathlib import Path
import sqlite3
from typing import Literal
import uuid
import zipfile

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StrictBool
from backend.desktop_tools import write_desktop_files


class Camera(BaseModel):
    model_config = ConfigDict(extra='forbid')
    position: list[FiniteFloat] = Field(min_length=3, max_length=3)
    target: list[FiniteFloat] = Field(min_length=3, max_length=3)
    up: list[FiniteFloat] = Field(min_length=3, max_length=3)


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    case: Literal['37IB', '9LL0', '9V3V', '9VJ4', '9W9H']
    source_model_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    residue_keys: list[str] = Field(default_factory=list, max_length=2000)
    unresolved_issue_ids: list[str] = Field(default_factory=list, max_length=100)
    unresolved_catalog_id: str | None = Field(default=None, pattern=r'^[a-f0-9]{64}$')
    unresolved_confirmation: StrictBool = False
    note: str = Field(default='', max_length=5000)
    requested_attempts: int = Field(default=8, ge=1, le=20, strict=True)
    client_key: str = Field(pattern=r'^[a-f0-9-]{36}$')
    camera: Camera | None = None


def attach_reviews(app, db, examples):
    router = APIRouter(prefix='/api/review-requests', tags=['Expert review'])
    with closing(sqlite3.connect(db)) as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS reviews (id TEXT PRIMARY KEY, created TEXT, client_key TEXT UNIQUE, payload TEXT)')
        conn.commit()

    def load(ident):
        with closing(sqlite3.connect(db)) as conn:
            row = conn.execute('SELECT payload FROM reviews WHERE id=?', (ident,)).fetchone()
        if not row:
            raise HTTPException(404, 'Review request not found.')
        return json.loads(row[0])

    @router.get('')
    def list_requests():
        with closing(sqlite3.connect(db)) as conn:
            rows = conn.execute('SELECT payload FROM reviews ORDER BY created DESC').fetchall()
        return [json.loads(row[0]) for row in rows]

    @router.post('', status_code=201)
    def submit(request: ReviewRequest, response: Response):
        folder = examples/request.case
        case = json.loads((folder/'case.json').read_text())
        review = json.loads((folder/'review.json').read_text())
        expected = case['source']['model_sha256']['final']
        actual = hashlib.sha256((folder/Path(case['models']['final']).name).read_bytes()).hexdigest()
        if request.source_model_sha256 != expected or actual != expected or review['model_sha256']['final'] != expected:
            raise HTTPException(409, 'Source model changed. Reload the result before submitting.')
        by_key = {r['key']: r for r in review['roles']['final']['residues']}
        keys = set(request.residue_keys)
        if not keys.issubset(by_key):
            raise HTTPException(400, 'Selection includes residues absent from the selected Post-QC model.')
        issue_ids = sorted(set(request.unresolved_issue_ids))
        missing, anchors, selected_issues = {}, set(), []
        if issue_ids:
            if not request.unresolved_confirmation:
                raise HTTPException(400, 'Explicit expert confirmation is required for unresolved issues.')
            catalog = json.loads((folder/'unresolved.json').read_text())
            if request.unresolved_catalog_id != catalog['catalog_id'] or catalog['source_model_sha256'] != expected:
                raise HTTPException(409, 'Unresolved issue catalog changed. Reload and reconfirm.')
            known = {r['id']: r for r in catalog['issues']}
            for ident in issue_ids:
                issue = known.get(ident)
                if not issue or issue['stage'] not in (1,2):
                    raise HTTPException(400, 'Unknown Stage1/2 issue identifier.')
                if not issue['local_search_eligible']:
                    raise HTTPException(409, 'This issue is outside the original local-repair scope and needs a separate scope decision.')
                selected_issues.append(issue)
                if issue['kind'] == 'NUMBERING_GAP':
                    anchors.update(issue['present_keys'])
                    for key in issue['missing_keys']:
                        missing[key] = dict(key=key, chain=issue['chain'], seq=int(key[len(issue['chain'])+1:]),
                                            icode='', name='UNMODELED', q=None, rama=[], rotamer=[], clashes=[],
                                            max_overlap_A=None, modeled=False)
                else:
                    keys.update(issue['present_keys'])
        if not keys and not missing:
            raise HTTPException(422, 'Select at least one residue or confirmed unresolved issue.')
        selected = sorted([dict(r, modeled=True) for key,r in by_key.items() if key in keys]+list(missing.values()),
                          key=lambda r:(r['chain'],r['seq'],r['icode']))
        normalized = request.model_dump()
        normalized['residue_keys'] = sorted(set(request.residue_keys))
        normalized['unresolved_issue_ids'] = issue_ids
        fingerprint = hashlib.sha256(json.dumps(normalized, sort_keys=True).encode()).hexdigest()
        regions = []
        for residue in selected:
            if (regions and regions[-1]['chain'] == residue['chain'] and not residue['icode']
                    and regions[-1]['end_icode'] == '' and residue['seq'] == regions[-1]['end']+1):
                regions[-1]['end'] = residue['seq']
                regions[-1]['residue_keys'].append(residue['key'])
            else:
                regions.append(dict(chain=residue['chain'], start=residue['seq'], end=residue['seq'],
                                    end_icode=residue['icode'], residue_keys=[residue['key']]))
        created = datetime.now(timezone.utc).isoformat()
        result = dict(id='CR-'+uuid.uuid4().hex[:10].upper(), created_at=created,
                      status='awaiting_review', case=request.case, name=case['name'],
                      source_model_sha256=expected, source_pipeline=case['pipeline'],
                      residue_keys=[r['key'] for r in selected if r['modeled']],
                      missing_residue_keys=sorted(missing), anchor_residue_keys=sorted(anchors),
                      unresolved_issue_ids=issue_ids, unresolved_confirmation=request.unresolved_confirmation,
                      unresolved_catalog_id=request.unresolved_catalog_id, unresolved_issues=selected_issues,
                      regions=regions, residue_count=len(selected),
                      note=request.note.strip(), camera=normalized['camera'], intent='targeted_saturation',
                      requested_attempts=request.requested_attempts, requested_attempts_scope='request_total', budget_authorized=False,
                      inherited_budget_required=True, qc_profile='inherit_source_run',
                      qc_relaxation_allowed=False, protected_context_residues=10,
                      worker_connected=False, coordinate_actions=0,
                      scientific_preflight='not_started',
                      selected_evidence=selected,
                      anchor_evidence=[by_key[k] for k in sorted(anchors)],
                      map_source_sha256=(case.get('density') or {}).get('source_sha256'),
                      validation_sources={k:v['source_sha256'] for k,v in review['roles']['final']['validation'].items()},
                      dispatch_blockers=['Compute worker not connected', 'Cumulative attempt budget needs approval',
                                         'Original attempt ledger and frozen QC configuration must be resolved',
                                         'Original full map, both half maps and chain mapping require runtime preflight'],
                      submission_fingerprint=fingerprint)
        with closing(sqlite3.connect(db, timeout=15)) as conn:
            conn.execute('BEGIN IMMEDIATE')
            previous = conn.execute('SELECT payload FROM reviews WHERE client_key=?', (request.client_key,)).fetchone()
            if previous:
                saved = json.loads(previous[0])
                if saved['submission_fingerprint'] != fingerprint:
                    raise HTTPException(409, 'This submission key already belongs to a different request.')
                response.status_code = 200
                return saved
            conn.execute('INSERT INTO reviews VALUES (?,?,?,?)', (result['id'], created, request.client_key, json.dumps(result)))
            conn.commit()
        return result

    @router.get('/{ident}')
    def detail(ident: str):
        return load(ident)

    @router.get('/{ident}/archive')
    def archive(ident: str):
        request = load(ident)
        data = io.BytesIO()
        table = io.StringIO(newline='')
        writer = csv.writer(table)
        writer.writerow(['residue', 'resname', 'Q-score', 'Ramachandran_outlier_records', 'rotamer_outlier_records', 'max_Probe_overlap_A', 'coordinate_status'])
        for residue in request['selected_evidence']:
            present = residue.get('modeled', True)
            writer.writerow([residue['key'], residue['name'], residue['q'], len(residue['rama']) if present else 'N/A',
                             len(residue['rotamer']) if present else 'N/A', residue['max_overlap_A'], 'present' if present else 'missing'])
        folder = examples/request['case']
        case = json.loads((folder/'case.json').read_text())
        model = folder/Path(case['models']['final']).name
        if hashlib.sha256(model.read_bytes()).hexdigest() != request['source_model_sha256']:
            raise HTTPException(409, 'Pinned source model is no longer available.')
        with zipfile.ZipFile(data, 'w', zipfile.ZIP_DEFLATED) as out:
            out.writestr('review_request.json', json.dumps(request, indent=2))
            out.writestr('selected_residues.csv', table.getvalue())
            out.writestr('README.txt', 'Expert region request only. No new repair or QC was run.\n'
                         'Use exact residue_keys and source_model_sha256; do not execute this as a shell command.\n'
                         'Attempt budget is requested, not approved. Preserve inherited attempts and original QC.\n'
                         'Missing outlier records do not establish validation eligibility or a passing residue.\n'
                         'Original full/half maps must be obtained and independently checked before compute.\n')
            highlight = request['residue_keys'] + request.get('anchor_residue_keys', [])
            write_desktop_files(out, folder, highlight, postqc_name='source_postQC'+model.suffix, include_initial=False)
        data.seek(0)
        return StreamingResponse(data, media_type='application/zip', headers={
            'Content-Disposition': f'attachment; filename="CryoForge_{ident}_review.zip"'})

    app.include_router(router)
