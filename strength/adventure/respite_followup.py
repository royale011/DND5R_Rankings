"""Paired terminal and usage observations for the ten-minute sensitivity."""
from __future__ import annotations
import argparse
from collections import Counter
import gzip
import json
from math import isclose
from pathlib import Path
import subprocess
import sys

from ..physical_workers import Job,run_jobs
from ..storage import ROOT
from . import career_bard as bard, career_replay as trial


def instrument(parent):
    driver=(parent/'bard/instrumented.mjs').read_text()
    edits=[
        ('    const start=trace?',"""    const spent=d.party.map(()=>0);
    for(const [member,a] of d.party.entries()){
      let amount=a.inspire;
      Object.defineProperty(a,'inspire',{configurable:true,enumerable:true,
        get(){return amount;},
        set(n){if(n<amount)spent[member]+=amount-n;amount=n;}});
    }
    const start=trace?"""),
        ('    appendDay(values,metrics,di);previous=d;',"""    appendDay(values,metrics,di);previous=d;
    const party=d.party;
    values.balance={hp:party.reduce((s,a)=>s+Math.max(0,a.hp),0),alive:party.filter(a=>!a.dead).length,
      active:party.filter(a=>!a.dead&&a.hp>0).length,used:spent.reduce((s,n)=>s+n,0),
      inspiration:party.reduce((s,a)=>s+a.inspire,0),slot2:party[0].slots[1]??0,
      dice:party.reduce((s,a)=>s+a.hd,0),long:d.long};"""),
        ('      const row=run(policy,seat,i,spec.seed);',"""      const before=costs['respite/casts']??0;
      const row=run(policy,seat,i,spec.seed);
      paths.push({...row.balance,delivery:row[0],casts:(costs['respite/casts']??0)-before});""")]
    for src,new in edits:
        if driver.count(src)!=1:raise ValueError('changed accounting hook')
        driver=driver.replace(src,new)
    (parent/'bard/follow.mjs').write_text(driver)


def arm(parent,level):
    src=json.loads(gzip.decompress((parent/f'{level}.gz').read_bytes()))
    reference=json.loads((parent/f'bard/{level}.json').read_bytes())['low_coverage']
    fresh,world=bard.funded(level)
    p,_,receipt=fresh['low_coverage']
    if trial.sha(p)!=reference['profile'] or receipt!=reference['proof']:
        raise ValueError('changed character')
    spec=src['base']
    for q,_,_ in fresh.values():
        for spell in q['known']:
            if spell not in spec['world']['spells']:spec['world']['spells'][spell]=world['spells'][spell]
    spec['identities']['candidate']='Bard'
    spec['profiles'].append(p)
    sample=json.loads((parent/f'results/{level}-0.json').read_bytes())['samples']
    spec.update(samples=sample,jobs=trial.jobs(spec,False)[:20])
    arms={}
    for name in ('noCast','ten','wait','cost','hurt'):
        spec['respite']=name
        p=subprocess.run(['node','--v8-pool-size=1',str(parent/'bard/follow.mjs')],input=trial.encode(spec),capture_output=True,timeout=240)
        if p.returncode:raise ValueError(p.stderr.decode(errors='replace')[-650:])
        result=json.loads(p.stdout)
        arms[name]=[]
        for i,(job,res) in enumerate(zip(spec['jobs'],result,strict=True)):
            v=res['seats']['candidate']
            if name in reference and (len(v['traces'])!=sample or job['seed']!=res['seed'] or
                not isclose(v['mean'][0],reference[name]['rows'][i][0],abs_tol=1e-10) or
                sum(x['casts']for x in v['traces'])!=reference[name]['payments'][i].get('respite/casts',0)):
                raise ValueError(('instrumentation affected outcome',level,name,i))
            arms[name].append(v['traces'])
    rows=[]
    for i,job in enumerate(spec['jobs']):
        counts=Counter()
        for x,y,delay,cost,hurt in zip(*(arms[a][i]for a in ('noCast','ten','wait','cost','hurt')),strict=True):
            if x['casts'] or (not y['casts'] and x!=y):
                raise ValueError('unpaid intervention or unrelated divergence')
            if y['casts']!=cost['casts']:
                raise ValueError('different payment opportunity')
            for name,u,v in [('delay',x,delay),('price',delay,cost),('effect',cost,y),('hurt',x,hurt),('liberal',hurt,y)]:
                for field in ('hp','alive','active','used','inspiration','slot2','delivery'):
                    diff=v[field]-u[field]
                    counts[name+field+'Up']+=int(diff>1e-10)
                    counts[name+field+'Down']+=int(diff< -1e-10)
                    counts[name+field+'Sum']+=diff
            counts['hurtCasts']+=hurt['casts']
            counts['castDays']+=bool(y['casts'])
            counts['casts']+=y['casts']
            for field in ('hp','alive','active','used','inspiration','slot2','dice','delivery'):
                d=y[field]-x[field]
                counts[field+'Up']+=int(d>1e-10)
                counts[field+'Down']+=int(d< -1e-10)
                counts[field+'Sum']+=d
        rows.append(dict(level=level,day=job['task'],team=job['team'],seed=job['seed'],samples=sample,**counts))
    (parent/f'bard/balance-{level}.json').write_bytes(trial.encode(rows))


def run(folder,workers):
    instrument(folder)
    jobs=[Job(str(l),(sys.executable,'-B','-m','strength.adventure.respite_followup',str(folder),'--level',str(l)),
              timeout=600) for l in range(10,21)]
    for r in run_jobs(jobs,workers):
        if r.error or r.timed_out or r.exitcode:
            raise ValueError((r.key,r.error,r.stderr.decode(errors='replace')[-1350:]))
        print(r.key,flush=True)
    rows=[r for l in range(10,21) for r in json.loads((folder/f'bard/balance-{l}.json').read_bytes())]
    trial.write(folder/'respite.csv',rows)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('parent',type=Path)
    ap.add_argument('--level',type=int,choices=range(10,21))
    ap.add_argument('--workers',type=int,default=1)
    args=ap.parse_args()
    parent=args.parent.resolve()
    if parent.is_relative_to(ROOT):ap.error('run outside project')
    if args.level is None:run(parent,args.workers)
    else:arm(parent,args.level)
