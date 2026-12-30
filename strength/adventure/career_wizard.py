"""Join nine historical Wizard schools to coherent book/feat histories and test one open position."""
from __future__ import annotations
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
from math import fsum,isclose
from statistics import mean
import argparse
import json
import gzip
import subprocess
import sys

from . import career_replay as trial, field_origins, inputs, school_capacity, school_receipts
from .field_profiles import require
from .source_access import stamp
from ..resources.cold_cards import options
from ..physical_workers import Job,run_jobs
from ..storage import ROOT
from ..contracts import LEVELS
from ..function.core import FIELD_W,sampled_seat_batches

ARCHIVE=ROOT/'docs/work-notes/adventure-policy-evidence/school-books-20261213'


def validate_history(entries):
    """Push each terminal share back to its actual prefix. Never use the row count."""
    paths=defaultdict(dict)
    for r in entries:
        addr=r['identity'],r['sheet'],r['mode'],r['featAt']
        require(r['level'] not in paths[addr], 'ambiguous book selection')
        paths[addr][r['level']]=r
    stocks=Counter()
    result=[]
    for (identity,sheet,mode,at),progress in paths.items():
        final=progress[20]
        weight=final['share']
        require(weight>0, 'invalid share')
        for lv in range(1,21):
            branch=paths[identity,sheet,mode,0 if lv<at else at][lv]
            require(branch['journal']==final['journal'],'book changed')
            stocks[branch['index']]+=weight
            result.append(dict(identity=identity,sheet=sheet,mode=mode,paidAt=at,level=lv,
                               share=weight,opening=branch['id'],spare=branch['spare']))
    for r in entries:
        require(isclose(stocks[r['index']],r['share'],abs_tol=1e-9),'later choice changes early probability')
    return result


def assemble(parent,dest):
    records=json.loads((ARCHIVE/'report.json').read_bytes())
    books=json.loads((ARCHIVE/'books.json').read_bytes())
    known=list(map(json.loads,(ARCHIVE/'options.jsonl').read_bytes().splitlines()))
    require(stamp(known)==records['records'] and stamp(books)==records['journals'],'changed recorded spell history')
    journals={r['sha256']:r['path']for r in books['books']}
    rows=defaultdict(list)
    for a in known:rows[a['identity'],a['level']].append(a)
    paths=[];opening={};run=[]
    with inputs.full_vocabulary() as modules:
        for (identity,lv),entries in sorted(rows.items()):
            current=options(identity,lv,0,0)
            fresh=defaultdict(list)
            for weight,items in field_origins.branches(modules,identity,lv,False):
                require(len(items)==1,'a separate alternative needs its own action policy')
                c,_,p=items[0]
                fresh[stamp(p)].append((c,float(weight)))
            require(len(current)==len(entries) and len(fresh)==len(entries),'unbound wizard history')
            for entry,(mass,profiles) in zip(entries,current,strict=True):
                p,=profiles
                f=entry['family'];code=entry['profile']
                require(stamp(p)==code and not entry['unresolved'] and code in fresh,'current wizard profile changed')
                require(isclose(fsum(w for c,w in fresh[code]),mass,abs_tol=1e-10),'changed family mass')
                witness=dict(level=lv,key=identity,f=f,a=0,profile=p,digest=code,source=entry['input'])
                _,ready,can_add,can_swap=school_capacity.opportunities(entry,witness,journals)
                addr=len(opening)
                for h,(c,w) in zip(entry['histories'],fresh[code],strict=True):
                    require((c.sheet,c.mode,c.feat_at or 0,c.variant,c.branch,c.invest)==
                            (h['sheet'],h['mode'],h['featAt']or 0,h['variant'],h['branch'],h['investment']),
                            'history attached to wrong opening')
                    prepared=set(h['ordinary']+h['alwaysFromFeat']+h['fixedByClass'])
                    extra=set(p['known'])-prepared
                    require(prepared<=set(p['known']) and (not extra or
                        (identity=='Wizard/Diviner/XPHB' and lv>=10 and extra=={'See Invisibility'} and extra<=set(p['free']))),
                        'book, independent and ordinary entries are not reconciled')
                    paths.append(dict(identity=identity,sheet=c.sheet,mode=c.mode,featAt=c.feat_at or 0,
                        share=w,level=lv,index=len(paths),id=addr,spare=can_add,journal=h['journal']))
                origin=journals[entry['histories'][0]['journal']]
                listed={s for r in origin['journal'] if r['level']<=lv for s in r['class']+r['school']}
                p=deepcopy(p)
                # The Third Eye is a distinct action, not an extra ordinary preparation.
                # Keep the same unbound feature off both sides of this test.
                if extra:
                    for key in ('known','free'):p[key]=[s for s in p[key]if s not in extra]
                p.update(shortBook=[],longBook=[],flex=[],releasable=[],prepCapacity=0,
                         ritual=sorted(set(p.get('ritual',[])) & listed),wizardPanel=True)
                require(not can_add or 'Knock' in listed-set(p['known']),'no open prepared position')
                opening[addr]=dict(level=lv,identity=identity,family=f,share=mass,profile=p,source=code,
                    ready=ready,spare=can_add,swap=can_swap)
                run.append((addr,False))
                if can_add:run.append((addr,True))
    timeline=validate_history(paths)
    require(len(known)==1180 and len(timeline)==2000,'incomplete book set')
    trial.write(dest/'paths.csv',timeline)
    trial.write(dest/'histories.csv',paths)
    for idx,d in opening.items():(dest/f'in/{idx}.json').write_bytes(trial.encode(d))
    return run


def driver(parent):
    data=json.loads((parent/'plan.json').read_bytes())
    root=parent/'engines'/data['engines']['named']
    src=(root/'function_vector_driver.mjs').read_text()
    mark='const value=old.apply(this,args);'
    require(src.count(mark)==1,'changed payment hook')
    src=src.replace(mark,mark+"""
    if(method==='pay'&&value&&this.p.wizardPanel&&args[0]==='Knock'){
      if(!this.prepared.has('Knock')||args[1][0]!=='slot'||args[1][1]<2)throw Error('unpaid Knock');
      world.sceneCount?.('paid/Knock');
    }""")
    return root,src


def play(parent,n,use):
    folder=parent/'schools'
    row=json.loads((folder/f'in/{n}.json').read_bytes())
    lv=row['level']
    context=json.loads(gzip.decompress((parent/f'{lv}.gz').read_bytes()))
    base=context['base']
    p=row.pop('profile')
    if use:
        require(row['spare'] and 'Knock' not in p['known'],'unverified spare slot')
        p['known']=sorted(p['known']+['Knock'])
    missing=set(p['known'])-set(base['world']['spells'])
    if missing:
        source=json.loads((folder/'spells.json').read_bytes())
        for spell in missing:base['world']['spells'][spell]=source[spell]
    ref=json.loads((parent/f'results/{lv}-{context["order"].index(trial.MAIN)}.json').read_bytes())
    base['profiles'].append(p)
    base['identities']['candidate']=row['identity']
    base.update(samples=ref['samples'],jobs=trial.jobs(base,False))
    proc=subprocess.run(['node','--v8-pool-size=1',str(folder/'runner/inspect.mjs')],input=trial.encode(base),
                        capture_output=True,timeout=240)
    if proc.returncode:raise ValueError(proc.stderr.decode(errors='replace')[-1200:])
    vals=[];counts=[]
    for j,o in zip(base['jobs'],json.loads(proc.stdout),strict=True):
        require(o['seed']==j['seed'] and o['samples']==base['samples'] and not o['coverage_complete'],'wrong sample')
        x=o['seats']['candidate']
        vals.append(x['mean'][0])
        counts.append(x['costs'].get('paid/Knock',0))
    if not row['ready'] and not use:require(not any(counts),'borrowed preparation')
    result=dict(**row,index=n,added=use,values=vals,counts=counts,profile=trial.sha(p),samples=ref['samples'])
    (folder/f'out/{n}-{int(use)}.json').write_bytes(trial.encode(result))


def build(parent,workers):
    import shutil
    s=parent/'schools'
    s.mkdir()
    for sub in ('in','out'):(s/sub).mkdir()
    jobs=assemble(parent,s)
    example=inputs.produce('Wizard/Abjurer/XPHB',10)
    (s/'spells.json').write_bytes(trial.encode(example['world']['spells']))
    root,src=driver(parent)
    shutil.copytree(root,s/'runner')
    (s/'runner/inspect.mjs').write_text(src)
    queue=[Job(f'{k}/{a}',(sys.executable,'-B','-m','strength.adventure.career_wizard',str(parent),
        '--one',str(k),str(int(a))),timeout=280) for k,a in jobs]
    for j,r in enumerate(run_jobs(queue,workers)):
        if r.error or r.exitcode or r.timed_out:raise ValueError((r.key,r.error,r.stderr.decode(errors='replace')[-1000:]))
        if j%100==0:print(j+1,len(queue),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent',type=Path)
    parser.add_argument('--workers',type=int,default=1)
    parser.add_argument('--one',nargs=2,type=int)
    args=parser.parse_args()
    p=args.parent.resolve()
    if p.is_relative_to(ROOT):parser.error('use the isolated career comparison folder')
    if args.one:play(p,*args.one)
    else:build(p,args.workers)
