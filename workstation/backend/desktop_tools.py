"""Portable desktop handoff files; no coordinate conversion or repair."""
import csv
import hashlib
import io
import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
import zipfile

NATIVE_MAPS = {
    '37IB': Path(str(Path(__file__).resolve().parents[1]/'native-maps'/'emd_78199.map')),
    '9LL0': Path(str(Path(__file__).resolve().parents[1]/'native-maps'/'emd_63190.map')),
    '9V3V': Path(str(Path(__file__).resolve().parents[1]/'native-maps'/'emd_64757.map')),
    '9VJ4': Path(str(Path(__file__).resolve().parents[1]/'native-maps'/'emd_65103.map')),
    '9W9H': Path(str(Path(__file__).resolve().parents[1]/'native-maps'/'emd_65777.map')),
}

CHIMERAX_SCRIPT = '''from pathlib import Path
import json
import hashlib
from chimerax.core.commands import run, StringArg

def verify_file(path, expected):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError('File hash mismatch: ' + path.name + '. Use the matching export; edited coordinates require revalidation.')

root = Path(__file__).resolve().parent
manifest = json.loads((root / 'desktop_manifest.json').read_text())
models = []
for role, filename in manifest['models'].items():
    verify_file(root / filename, manifest['model_sha256'][role])
    opened = run(session, 'open ' + StringArg.unparse(str(root / filename)))
    model = next(m for m in opened if hasattr(m, 'residues'))
    models.append(model)
    run(session, 'hide #' + model.id_string + ' atoms')
    run(session, 'cartoon #' + model.id_string)
    run(session, 'color #' + model.id_string + ' #aab7bc')
    run(session, 'open ' + StringArg.unparse(str(root / (role + '_qscore.defattr'))) + ' models #' + model.id_string)
    run(session, 'color byattribute cryoforge_qscore #' + model.id_string + ' palette #3d78ac:#f4f5f3:#b8314f range 0.2,0.8')
    if role == 'final':
        targets = set(manifest['highlight_keys'])
        for r in model.residues:
            if r is not None and str(r.chain_id) + ':' + str(r.number) + r.insertion_code in targets:
                r.ribbon_color = (230, 182, 77, 255)
                r.atoms.colors = (230, 182, 77, 255)
    elif role == 'initial':
        run(session, 'hide #' + model.id_string + ' models')
native = root / 'full_map.map'
map_path = native if native.is_file() else root / 'density_preview.map'
if map_path.is_file():
    verify_file(map_path, manifest['source_full_map_sha256'] if native.is_file() else manifest['preview_map_sha256'])
    opened = run(session, 'open ' + StringArg.unparse(str(map_path)))
    volume = opened[0]
    level = manifest['native_contour'] if native.is_file() else manifest['preview_contour']
    run(session, 'volume #' + volume.id_string + ' style surface color #b6bfba transparency 70 level ' + str(level))
run(session, 'set bgColor white')
run(session, 'lighting soft')
run(session, 'view')
session.logger.info('CryoForge handoff: source coordinates unchanged; yellow residues are review targets or gap anchors. Preview density is display-only. No repair/QC is run by this script.')
'''

COOT_SCRIPT = '''from pathlib import Path
import json
import hashlib
import coot

def verify_file(path, expected):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError('File hash mismatch: ' + path.name + '. Use the matching export; edited coordinates require revalidation.')

root = Path(__file__).resolve().parent
manifest = json.loads((root / 'desktop_manifest.json').read_text())
verify_file(root / manifest['models']['final'], manifest['model_sha256']['final'])
imol = coot.handle_read_draw_molecule_with_recentre(str(root / manifest['models']['final']), 0)
map_path = root / 'full_map.map'
native = map_path.is_file()
if not native:
    map_path = root / 'density_preview.map'
if map_path.is_file():
    verify_file(map_path, manifest['source_full_map_sha256'] if native else manifest['preview_map_sha256'])
    imap = coot.handle_read_ccp4_map(str(map_path), 0)
    coot.set_contour_level_absolute(imap, manifest['native_contour'] if native else manifest['preview_contour'])
if manifest['focus_xyz']:
    coot.set_rotation_centre(*manifest['focus_xyz'])
coot.add_status_bar_text('CryoForge: source model loaded. See unresolved_regions.csv and residue_validation.csv. Preview map is display-only; use full_map.map for expert fitting.')
'''


def write_desktop_files(out, folder, highlight_keys=None, postqc_name='postQC.cif', include_initial=True):
    case = json.loads((folder/'case.json').read_text())
    review = json.loads((folder/'review.json').read_text())
    catalog = json.loads((folder/'unresolved.json').read_text())
    models = {'final': postqc_name}
    if include_initial:
        models = {'initial': 'initial.pdb', **models}
    for role, name in models.items():
        path = folder/Path(case['models'][role]).name
        if hashlib.sha256(path.read_bytes()).hexdigest() != case['source']['model_sha256'][role]:
            raise ValueError('Source coordinate hash mismatch')
        out.write(path, name)
        attrs = ['attribute: cryoforge_qscore', 'recipient: residues', 'match mode: 1-to-1']
        for r in review['roles'][role]['residues']:
            if r['q'] is not None:
                attrs.append(f"\t/{r['chain']}:{r['seq']}{r['icode']}\t{r['q']:.12g}")
        out.writestr(role+'_qscore.defattr', '\n'.join(attrs)+'\n')
    if highlight_keys is None:
        highlight_keys = sorted({key for issue in catalog['issues'] for key in issue['present_keys']})
    selected = [r for r in review['roles']['final']['residues'] if r['key'] in highlight_keys]
    focus = [sum(r['xyz'][i] for r in selected)/len(selected) for i in range(3)] if selected else None
    density = case.get('density')
    manifest = dict(case=case['id'], model_sha256=case['source']['model_sha256'], models=models,
                    highlight_keys=highlight_keys, focus_xyz=focus,
                    density_mode='display_preview', preview_downsample=density['downsample'] if density else None,
                    preview_contour=density['isovalue'] if density else None,
                    native_contour=.25 if case['id']=='37IB' else density['isovalue'] if density else None,
                    native_contour_status='37IB source contour; otherwise display-derived starting contour, adjust for native map',
                    half_maps_packaged=False, source_full_map_sha256=density['source_sha256'] if density else None,
                    preview_map_sha256=density['preview_sha256'] if density else None,
                    coordinates_renumbered=False, coordinates_repaired=False, bidirectional_sync=False)
    sequence = Path(__file__).resolve().parents[1]/'case-sequences'/case['id']/'runtime_chain_sequences.fasta'
    if sequence.is_file():
        out.write(sequence,'runtime_chain_sequences.fasta')
        manifest['runtime_sequence_sha256'] = hashlib.sha256(sequence.read_bytes()).hexdigest()
    if density:
        out.write(folder/'density.map', 'density_preview.map')
    out.writestr('desktop_manifest.json', json.dumps(manifest, indent=2))
    out.writestr('open_in_chimerax.py', CHIMERAX_SCRIPT)
    out.writestr('open_in_chimerax.cxc', 'open open_in_chimerax.py\n')
    out.writestr('open_in_coot.py', COOT_SCRIPT)
    out.writestr('unresolved_regions.json', json.dumps(catalog, indent=2))
    for filename in ('metrics.json','provenance.json','molprobity_summary.json'):
        path=folder/filename
        if path.is_file():out.write(path,filename)
    table = io.StringIO(newline='')
    writer = csv.writer(table)
    writer.writerow(['issue_id','stage','chain','start','end','problem','recommendation','local_search_eligible','missing_residues','current_evidence','historical_rejection_reasons','history_status'])
    for r in catalog['issues']:
        writer.writerow([r['id'],r['stage'],r['chain'],r['start'],r['end'],r['kind'],r['recommendation'],r['local_search_eligible'],
                         ';'.join(r['missing_keys']),r['evidence_label'],';'.join(r['failure_reasons']),r.get('history_status','not_imported')])
    out.writestr('unresolved_regions.csv', table.getvalue())
    table = io.StringIO(newline=''); writer = csv.writer(table)
    writer.writerow(['role','residue','resname','Q-score','Rama_outlier_records','rotamer_outlier_records','max_Probe_overlap_A'])
    for role in models:
        for r in review['roles'][role]['residues']:
            writer.writerow([role,r['key'],r['name'],r['q'],len(r['rama']),len(r['rotamer']),r['max_overlap_A']])
    out.writestr('residue_validation.csv', table.getvalue())
    out.writestr('DESKTOP_README.txt',
        'Open open_in_chimerax.py in ChimeraX; open_in_chimerax.cxc is an alternative launcher.\n'
        'In Python-enabled Coot, run open_in_coot.py via its script interface. Coot version/API compatibility must be checked locally.\n'
        'Source mmCIF/PDB coordinates and native chain/residue numbering are preserved byte-for-byte.\n'
        'Q-score is a residue attribute, NOT a B-factor replacement. Validation tables retain N/A.\n'
        'runtime_chain_sequences.fasta is the archived runtime construct sequence; it is not a renumbered full-UniProt sequence.\n'
        'The original final CIF has incomplete polymer-sequence metadata; ChimeraX may warn and infer connectivity. Coordinates are not altered to suppress it.\n'
        'density_preview.map is a smoothed/downsampled display crop, NOT a refinement map.\n'
        'Download the separate original full map as full_map.map into this folder to have loaders prefer it.\n'
        'Both original half maps are NOT included; they are required for independent map-based repair QC.\n'
        'These scripts do not repair or refine coordinates, change registration or approve extra attempts.\n'
        'This is a file handoff, NOT live browser/desktop synchronization. Edited models need separate import and revalidation.\n')


def attach_desktop_tools(app, examples):
    router = APIRouter(prefix='/api/examples', tags=['Desktop tools'])
    @lru_cache(maxsize=6)
    def verified_digest(path, modified_ns, size):
        with Path(path).open('rb') as handle:
            return hashlib.file_digest(handle, 'sha256').hexdigest()
    @router.get('/{case}/desktop-tools')
    def export(case: str):
        if case not in NATIVE_MAPS:
            raise HTTPException(404, 'Example not found.')
        data = io.BytesIO()
        with zipfile.ZipFile(data,'w',zipfile.ZIP_DEFLATED) as out:
            write_desktop_files(out, examples/case)
        data.seek(0)
        return StreamingResponse(data, media_type='application/zip', headers={
            'Content-Disposition':f'attachment; filename="CryoForge_{case}_desktop_preview.zip"'})

    @router.get('/{case}/native-map')
    def native(case: str):
        if case not in NATIVE_MAPS or not NATIVE_MAPS[case].is_file():
            raise HTTPException(404, 'Original full map not available locally.')
        path = NATIVE_MAPS[case]
        expected = json.loads((examples/case/'case.json').read_text())['density']['source_sha256']
        stat = path.stat()
        if verified_digest(str(path),stat.st_mtime_ns,stat.st_size) != expected:
            raise HTTPException(409, 'Original full-map hash differs from the pinned display source.')
        return FileResponse(NATIVE_MAPS[case],media_type='application/octet-stream',filename='full_map.map')
    app.include_router(router)
