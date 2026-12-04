"""Build resources in an empty destination, recording and enforcing the cold input boundary."""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys
import time

def main(output,*,identity_file=None,pairs_file=None,approved_file=None,workers=1):
    output=Path(output).resolve();root=Path(__file__).resolve().parents[2]
    if output.exists() and any(output.iterdir()):raise ValueError('Use an empty output directory. A signed release is never a scratch location.')
    output.mkdir(parents=True,exist_ok=True)
    declared={Path(x).resolve() for x in (identity_file,pairs_file,approved_file) if x}
    if any(p.suffix.casefold()!='.csv' or p.is_relative_to(root/'homebrews') for p in declared):
        raise ValueError('Only explicitly supplied public, reviewed CSV decisions may be included as source inputs.')
    from .input_record import watch,modules,hash_files
    inputs,enforced=watch(root,output,declared);old=os.environ.get('DND5R_RESOURCE_TRACE_OUTPUT')
    os.environ['DND5R_RESOURCE_TRACE_OUTPUT']=str(output)
    try:
        from . import build
        start=time.perf_counter();r=build(output,input_source='rules',identity_file=identity_file,pairs_file=pairs_file,approved_file=approved_file,workers=workers)
        modules(root,inputs);assert not enforced
    finally:
        inputs.active=False
        if old:os.environ['DND5R_RESOURCE_TRACE_OUTPUT']=old
        else:os.environ.pop('DND5R_RESOURCE_TRACE_OUTPUT',None)
    worker=output/'resource-worker-inputs.json'
    extra=json.loads(worker.read_bytes()) if worker.exists() else {}
    inputs.update(root/rel for rel in extra);files=hash_files(root,inputs)
    from .upstream import check_files as upstream_check
    upstream=upstream_check(root,files,r['sources'])
    if not all(not h or files.get(k)==h for k,h in extra.items()):raise ValueError('A worker used a different source programme')
    classes=Counter()
    for f in files:
        classes['licenced_rules' if f.startswith(('5etools','DND')) else 'computed_observation_sources' if f.endswith(('arcane-order-surge-payments.csv','nova-impact.csv','barbs-ambuscade-unified-effect.csv')) else 'source_or_selection_program' if f.endswith('.py') else 'scope_and_declared_scenario_inputs']+=1
    record=dict(complete=True,profile_input_source='rules',workers=workers,read_editorial_checklist=False,read_archived_identity_or_pair_csv=False,read_old_signed_sheets=False,read_old_score_or_private_files=False,
        empirical_metadata=['arcane-order-surge-payments.csv','nova-impact.csv','barbs-ambuscade-unified-effect.csv'],
        empirical_metadata_use='observed_users evidence only; never used to select a character or create a score',
        reviewed_scope_inputs=[{'name':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(declared)],
        source_revisions=r['sources'],upstream=upstream,input_types=dict(classes),input_sha256s=files,output_files=r['files'],seconds=time.perf_counter()-start)
    (output/'cold-input-receipt.json').write_text(json.dumps(record,ensure_ascii=False,sort_keys=True,indent=2)+'\n','utf8')
    print('cold generation complete',len(files),'source files,',len(r['files']),'verified resource shards')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('empty_directory',type=Path);p.add_argument('--identities',type=Path);p.add_argument('--pairs',type=Path);p.add_argument('--approved',type=Path);p.add_argument('--workers',type=int,default=1);a=p.parse_args()
    main(a.empty_directory,identity_file=a.identities,pairs_file=a.pairs,approved_file=a.approved,workers=a.workers)
