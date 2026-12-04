"""Validate the measured change against the actual release and make a small reproducible handoff."""
from pathlib import Path
from collections import Counter
import gzip,hashlib,json,shutil
from ..function.store import FunctionStore
from ..storage import atomic_bytes,write_json
from .harvest_trial import KEY,WIND,verified_release,sha
def read(p):return json.loads(gzip.decompress(Path(p).read_bytes()))
def flattened(v):
    for a in v:
        if isinstance(a,list):yield from flattened(a)
        else:yield a
def close(x,y):return abs(x-y)<=2e-9
def package(directory,inputs,out,control_inputs=None):
    directory,inputs,out=map(Path,(directory,inputs,out));out.mkdir(parents=True,exist_ok=True)
    control_inputs=Path(control_inputs) if control_inputs is not None else inputs
    original=verified_release(directory);table={};counts=Counter();changes=Counter();maxgap=0.;cases=[];outputs={}
    with FunctionStore(directory) as f:
        for lv in range(5,21):
            pf=inputs/f'L{lv:02}.json.gz';r=read(pf);assert r['identity']==KEY and r['release']==original['version'] and not r['mismatches'] and len(r['days'])==20 and len(r['fields'])==92
            assert all(abs(t['book']-1/3)<1e-9 and abs(t['prepared']-1/6)<1e-9 and abs(sum(t['paid'].values())-1/6)<1e-9 for t in r['spending'])
            entry=r['actual_scc_entry']
            for mode in ('on','off'):
                assert len(entry[mode])==16 and all(abs(p[k]-1/6)<1e-10 for p in entry[mode] for k in ('known','releasable','cold_prepared','can_pay_slot'))
            assert all(abs(p['has_book']-1/3)<1e-10 and not p['scc'] for p in entry['off'])
            before,after=[read(control_inputs/w/'legacy'/f'level-{lv}.json.gz')for w in ('sealed','named')]
            assert 'Ref' in before and 'Bard' in before and all(before[key]==after[key] for key in ('Ref','Bard'))
            b,a=before[KEY],after[KEY];c=f._data(1,KEY,lv,'standard',2)[2]
            assert f._region(KEY,lv)==('wickermoor',0.0)
            for k in ('panel','ward','alarm','civil','joint'):
                x,y,z=map(lambda v:list(flattened(v)),(b[k],a[k],c[k]))
                gap=max(abs(old-endpoint) for old,endpoint in zip(x,z,strict=True));maxgap=max(maxgap,gap)
                if gap>2e-9:raise ValueError(('wrong independent comparator',lv,k,gap))
                detail=[i for i,(old,new) in enumerate(zip(x,y,strict=True)) if not close(old,new)]
                changes[k]+=len(detail);counts[k]+=len(x)
                if detail:cases.append((lv,k,detail))
            counts['day']+=len(r['days']);counts['field']+=len(r['fields'])
            changes['day']+=sum(v[3]!=v[4] or not all(close(x,y) for x,y in zip(v[5],v[6],strict=True)) for v in r['days'])
            changes['field']+=sum(v[4]!=v[5] or not close(v[-2],v[-3]) for v in r['fields'])
            ctrl=dict(identity=KEY,level=lv,before=b['panel'],after=a['panel'],
                      transport_before=b['civil'][2:],transport_after=a['civil'][2:],mismatch=[],
                      before_all={k:b[k] for k in ('ward','civil','alarm','joint')},after_all={k:a[k] for k in ('ward','civil','alarm','joint')},
                      source='Four printed preparations, four stock bins and the original ordinary/fixed seats. The sealed independent tasks already paid Summer Winds. An unlicensed separate Wish route has been withdrawn and measured again.',
                      independent_source_sha256=sha(control_inputs/'sealed'/'legacy'/f'level-{lv}.json.gz'),after_sha256=sha(control_inputs/'named'/'legacy'/f'level-{lv}.json.gz'))
            atomic_bytes(out/pf.name,pf.read_bytes())
            op=out/f'L{lv:02}.control.gz';atomic_bytes(op,gzip.compress(json.dumps(ctrl,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode(),mtime=0))
            for p in (op,out/pf.name):outputs[p.name]=sha(p)
            table[lv]=dict(input_preparations=r['spending'][0],release_body_sha=original['files'][f'function-l{lv:02}.sqlite3']['sha256'],
                           old_action_request=r['before_after_inputs']['before'],corrected_action_request=r['before_after_inputs']['after'],
                           actual_on_and_off_entry={m:entry[m][0] for m in ('on','off')})
    assert all(v==0 for k,v in changes.items() if k not in ('day','field'))
    rc=dict(complete=True,identity=KEY,first_effective_level=5,last=20,earlier_levels='No Growing spell acquisition through level 4; the original cards remain unchanged.',
            settings='Printed local environment share 0 at all levels; standard and local projections use the same corrected term.',
            dpr='Already selects the Summer Winds preparation in one sixth of all eligible careers; no damage-ticket change.',
            edition=original['version'],release_sha256=sha(directory/'release.json'),levels=table,totals=dict(counts),changed=dict(changes),
            max_abs_independent_baseline_error=maxgap,changes_beyond_day_and_field=cases,
            programs_used_by_controls='The 2,272 independent central values are reverified from the earlier printed, correctly paid controlled cards; each original SHA is identified per level.',
            actual_entry_checks=16*16*2,files=outputs,programs={p.name:sha(p) for p in map(lambda n:Path(__file__).with_name(n),['harvest_receipt.py','harvest_trial.py','harvest_controls.py','harvest_entry.py','harvest_entry.mjs','cold_cards.py'])})
    write_json(out/'harvest-current-ready.json',rc);return rc
if __name__=='__main__':
    import sys
    record=package(*sys.argv[1:]);print(record['totals'],record['changed'],record['max_abs_independent_baseline_error'])
