"""Prepare the 9W9H coordinates and place sequence priors on the initial model only."""
import json
import sys
from pathlib import Path

import gemmi
from prepare_historical import ROOT, checked, read, save, sha, stage_link
import copy_map_input
from preflight18 import numbered_groups


def run(case, sample):
    if case['pdb'] != '9W9H' or case['emd'] != '65777':
        raise ValueError('This input protocol is for 9W9H only')
    init = read(ROOT/'initializers/9W9H/READY.json')
    ready = read(checked(ROOT/'inputs/9W9H/READY.json', init['input_receipt_sha256']))
    if init['status'] != 'ready' or ready['status'] != 'ready' or ready['runtime_gold_used']:
        raise ValueError('Unverified inputs')
    raw = gemmi.read_structure(str(checked(init['model'], init['model_sha256'])))
    fasta = checked(ready['fasta'], ready['hashes'][ready['fasta']]).read_text()
    entities = []
    for record in fasta.split('>')[1:]:
        title,*seq = record.splitlines()
        chain = title.split('|')[1].removeprefix('chain_')
        entities.append((chain, str(len(entities)+1), ''.join(seq)))
    groups = numbered_groups(raw, entities)
    copy_map_input.PLAN['9W9H'] = {a:[x[0] for x in groups[s]] for a,_,s in entities}
    folder = sample/'runtime_inputs'
    folder.mkdir()
    model, seq, report = copy_map_input.write_model('9W9H',raw,entities,groups,folder)
    checked(model,ready['canonical_sha256'])
    checked(seq,ready['hashes'][ready['fasta']])
    for path in ready['maps'].values():
        p = checked(path, ready['hashes'][path])
        stage_link(p,folder/p.name)
    for path,h in ready['priors'].items():
        p = checked(path,h)
        target = sample/'afdb'/p.name.split('-')[1]/p.name
        stage_link(p,target)
    sys.path.insert(0,str(ROOT/'scripts'))
    from prepare_runtime_assets import place_af_priors
    af, ali = folder/'af_composite_init_placed.pdb',folder/'af_composite_residue_alignment.tsv'
    result = place_af_priors(sample/'afdb',model,entities,af,ali)
    if result['placed_chain_count'] != 2:
        raise ValueError('Unexpected sequence-prior placement; do not proceed')
    save(sample/'PREPARATION.json',dict(status='ready',pdb='9W9H',chain_mapping=report,af_prior=result,
         input_receipt_sha256=init['input_receipt_sha256'],runtime_sha256={
         str(p):sha(p) for p in (model,seq,af,ali,folder/'modelangelo_chain_mapping.tsv')},
         runtime_gold_used=False,coordinate_actions=0))
