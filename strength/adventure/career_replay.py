"""Re-run the same fixed jobs for the named portfolio and legal Fighter controls.

This is a diagnostic using the legacy tasks, not a bridge into a public score.
Run from the repository root with an empty work path outside the checkout.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
import subprocess
import sys

from . import career_fighter as fighter, revision
from ..build_scope import admitted
from ..damage import named_cards
from ..function.cold_context import Cold
from ..function.core import FIELD_W, sampled_seat_batches
from ..function.named_profiles import raw
from ..function.named_scenes import request
from ..physical_workers import Job,run_jobs
from ..release import hydrate
from ..storage import ROOT

SEEDS=(61172147,70513931)
FIELDS=(74252281,89400169)
MAIN='hybrid/support'
SOURCE=fighter.SOURCE


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def sha(x):
    return sha256(encode(x)).hexdigest()


def profiles(folder,level,world,active):
    out={}
    for (key,variant),route in active.items():
        c=named_cards.card(folder,key,level,variant)
        if c['unfixed_subclasses'] or Counter(route.classes[:level])!=c['levels']:
            raise ValueError((key,level,'wrong source career'))
        if key!=SOURCE:
            out[route.key]=raw(c,world)
        else:
            manuscript=raw(c,world)
    for style in ['hybrid',*fighter.STYLES]:
        for kit in fighter.KITS:
            key=style+'/'+kit
            out[key]=fighter.profile(folder,level,style,kit,world)
            if level<=5 and style=='archer' and out[key]!=out['hybrid/'+kit]:
                raise ValueError('different cards before first multiclass')
            out[key+'/spare']=fighter.profile(folder,level,style,kit,world,arrows=40)
            if style=='hybrid' and level>5:
                out[key+'/reserve']=fighter.profile(folder,level,style,kit,world,reserve=True)
                out[key+'/spare/reserve']=fighter.profile(folder,level,style,kit,world,reserve=True,arrows=40)
        for label,n in [('stocked',60),('recover',20)]:
            p=fighter.profile(folder,level,style,'support',world,arrows=n)
            if label=='recover':p['named']['recoverArrows']=True
            out[style+'/support/'+label]=p
    # Buying another quiver is a separate choice. The unmodified version
    # must have the exact same combat and spell inputs as the manuscript.
    base=out[MAIN]
    matched={**base,'named':{k:v for k,v in base['named'].items() if k not in ('startingGear','coinsCP','gearLB')}}
    if matched!=manuscript:
        raise ValueError('manuscript changed when given a comparison label')
    # No information or completed preparation rest was established for the
    # opening. Keep rituals, but do not let the legacy selector choose a
    # counterspell by the job number or drop another class's paid spell.
    for record in out.values():
        record.update(shortBook=[],longBook=[],flex=[],releasable=[],prepCapacity=0)
    return out


def jobs(base,control):
    seats=['candidate','reference'] if control else ['candidate']
    days=[dict(j,seed=SEEDS[i%2],policies=[0],seats=seats) for i,j in enumerate(base['jobs'][:20])]
    if len(days)!=20 or [(r['task']%5,r['team'],r['seed']) for r in days]!=[
            (d,t,s) for d in range(5) for t in ('mixed','bard') for s in SEEDS]:
        raise ValueError('day layout drift')
    checks=[dict(kind='field',task=j,branch=b,locked=False,team='mixed',seed=seed,train=319857,
                 policies=[0],seats=seats+(['bard'] if control else []))
            for j in range(len(FIELD_W)) for b in (0,1) for seed in FIELDS]
    return days+checks


def prepare(work):
    rules=hydrate(patterns=('resource-manifest.json','resource-index.sqlite3','public-scope.csv'),
                  destination=work/'rules',deep=True)
    folder=work/'cards'
    folder.mkdir()
    active=admitted()
    named_cards.build_cards(folder,only=tuple(sorted({k for k,v in active})),source_dir=rules,original_inputs=True)
    todo=[]
    with Cold(work/'cold') as store:
        store.root=folder
        store.ensure_world(1)
        store.ensure_program('standard')
        engines={label:revision.materialize(store,label,work/'engines').name for label in ('named','named:steel')}
        for lv in range(1,21):
            _,base,_=request(store,SOURCE,'default',lv,32)
            if base['families']['candidate'][0][0][0][0]!=[len(base['profiles'])-1]:
                raise ValueError('unexpected candidate index')
            base['profiles'].pop()
            base.update(stock=0,screen=1,traceSamples=0)
            cards=profiles(folder,lv,base['world'],active)
            for j,name in enumerate(cards):
                todo.append([lv,j,name,sha(cards[name])])
            # Keep the construction order for addressing, never use row position as a weight.
            data=dict(base=base,cards=cards,order=list(cards),engines=engines)
            (work/f'{lv}.gz').write_bytes(gzip.compress(encode(data),compresslevel=1,mtime=0))
    (work/'plan.json').write_bytes(encode(dict(engines=engines,jobs=todo)))
    return todo


def play(work,l,j,n):
    data=json.loads(gzip.decompress((work/f'{l}.gz').read_bytes()))
    key=data['order'][j]
    p=data['cards'][key]
    base=data['base']
    label='named:steel' if p['named']['subclass'].get('Artificer')=='Battle Smith' else 'named'
    control=key==MAIN or label=='named:steel'
    base['profiles'].append(p)
    base['identities']['candidate']=key if key.startswith(('build:', '[')) else SOURCE if key.startswith('hybrid/') else fighter.PARENT
    base.update(samples=n,jobs=jobs(base,control))
    runner=work/'engines'/data['engines'][label]/'function_vector_driver.mjs'
    result=subprocess.run(['node','--v8-pool-size=1',str(runner)],input=encode(base),capture_output=True,timeout=180)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors='replace')[-1300:])
    observed=json.loads(result.stdout)
    costs=Counter()
    rows=[]
    for job,got in zip(base['jobs'],observed,strict=True):
        if got['seed']!=job['seed'] or got['samples']!=n or got['coverage_complete'] or got['adventure_edition']!=revision.EDITION:
            raise ValueError('wrong replay')
        row=[]
        for seat in job['seats']:
            value=got['seats'][seat]
            if value['policy']!=0 or not 0<=value['mean'][0]<=1+1e-9:
                raise ValueError('unbound outcome')
            row.append(value['mean'][0])
        rows.append(row)
        if job['kind']=='day':
            costs.update({k:v for k,v in got['seats']['candidate']['costs'].items()if k.startswith('career/')})
    (work/f'results/{l}-{j}.json').write_bytes(encode(
        dict(level=l,key=key,samples=n,profile=sha(p),engine=data['engines'][label],rows=rows,costs=costs)))


def summarize(work):
    plan=json.loads((work/'plan.json').read_bytes())
    results={}
    for lv,j,name,key in plan['jobs']:
        x=json.loads((work/f'results/{lv}-{j}.json').read_bytes())
        if (x['level'],x['key'],x['profile'])!=(lv,name,key) or x['engine']not in plan['engines'].values():
            raise ValueError('unmatched replay')
        results[lv,name]=x
    samples,={x['samples']for x in results.values()}
    rows=[]
    for (lv,name),x in results.items():
        v=x['rows']
        ref=results[lv,MAIN]['rows']
        if len(v)!=20+4*len(FIELD_W) or (len(v[0])>1 and [r[1:]for r in v]!=[r[1:]for r in ref]):
            raise ValueError(('different control',name,lv))
        if lv<=5 and name.startswith('archer/') and [r[0]for r in v]!=[r[0]for r in results[lv,'hybrid/'+name.split('/',1)[1]]['rows']]:
            raise ValueError(('identical prefix diverged',name,lv))
        for side,team in enumerate(['mixed','bard']):
            by_seat=[]
            for i in range(20,len(v),2):
                q=sampled_seat_batches([r[0]for r in v[i:i+2]],[r[1]for r in ref[i:i+2]],
                                       [r[2]for r in ref[i:i+2]],side)
                by_seat.append(q)
            for j in (0,1):
                idx=range(2*side+j,20,4)
                days=[(v[i][0]-ref[i][1])*100 for i in idx]
                field=sum(w*mean((by_seat[2*i][j],by_seat[2*i+1][j])) for i,w in enumerate(FIELD_W))
                rows.append(dict(name=name,level=lv,team=team,batch=j+1,day=mean(days),field=field,
                                 value=mean(days)*.5+field,**dict(zip('ABCDE',days))))
    write(work/'paired.csv',rows)
    tags=sorted({z for o in results.values()for z in o['costs']})
    write(work/'costs.csv',[dict(name=k,level=l,n=20*samples,**{s:r['costs'].get(s,0)for s in tags})
                            for (l,k),r in results.items()])
    return rows


def write(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as out:
        w=csv.DictWriter(out,fieldnames=rows[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def run(work,n,workers):
    work.mkdir(parents=True,exist_ok=False)
    (work/'results').mkdir()
    todo=prepare(work)
    commands=[Job(f'{lv}/{name}',(sys.executable,'-B','-m','strength.adventure.career_replay',
        str(work),'--one',str(lv),str(i),'--samples',str(n)),timeout=240) for lv,i,name,_ in reversed(todo)]
    for j,r in enumerate(run_jobs(commands,workers)):
        if r.error or r.timed_out or r.exitcode:
            raise ValueError((r.key,r.error,r.stderr.decode(errors='replace')[-1200:]))
        if j%50==0:print(j+1,len(commands),flush=True)
    print('rows',len(summarize(work)))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('--samples',type=int,default=256)
    parser.add_argument('--workers',type=int,default=1)
    parser.add_argument('--one',type=int,nargs=2)
    args=parser.parse_args()
    folder=args.work.resolve()
    if folder.is_relative_to(ROOT) or args.samples<1:
        parser.error('external work directory and positive sample count required')
    if args.one:
        play(folder,*args.one,args.samples)
    else:
        run(folder,args.samples,args.workers)
