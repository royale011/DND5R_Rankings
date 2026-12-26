"""Isolate a role assignment and one extra six-second opportunity in the old lock tasks.

These comparisons are not a ruling on any particular guard's hearing or the
second lock. Keep the original's noise consequence and no-Knock clauses.
"""
from __future__ import annotations
import argparse
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import sys

from . import career_replay as trial
from .field_profiles import require
from ..storage import ROOT
from ..physical_workers import Job,run_jobs


def edit(path,old,new):
    text=path.read_text()
    require(text.count(old)==1,'unreviewed lock rule')
    path.write_text(text.replace(old,new))


CONFIRM=(114608327,187229411)
FINAL=(216014863,308446627)


def label(confirm):
    return 'final' if confirm=='final' else 'confirmation' if confirm else 'roles'


def prepare(parent,confirm=False,*,by_role=False):
    target=parent/'schools'/label(confirm)
    shutil.copytree(parent/'schools/runner',target)
    (target/'results').mkdir()
    edit(target/'inspect.mjs','  world.routes=spec.routes!==false;',
         '  world.routes=spec.routes!==false;world.swapPair=spec.swapPair;world.extraTime=spec.extraTime;')
    base=target/'tier-adventure-days/trial'
    shutil.copyfile(Path(__file__).with_name('lock_followup.mjs'),base/'lock-followup.mjs')
    action=base/'actions.mjs'
    action.write_text("import {tryAfterTools} from './lock-followup.mjs';\n"+action.read_text())
    if by_role:
        # Assign complete bodies at departure. Keep intra-pair order and
        # role streams fixed. Two identical control bodies must be exchangeable.
        edit(target/'inspect.mjs','const bodies=[own,...helpers,rear];',
             'const bodies=world.swapPair?[rear,...helpers,own]:[own,...helpers,rear];')
        edit(target/'inspect.mjs',"""a.vectorActor=[seat,'guard','guide',spec.team==='bard'?'fixed bard rear':'ordinary rear'][j]""",
             """a.vectorActor=[seat,'guard','guide',spec.team==='bard'?'fixed bard rear':'ordinary rear'][
             world.swapPair&&(j===0||j===3)?3-j:j]""")
    else:
        edit(base/'scenes.mjs','return d.policy===2||d.policy===3?[[1,3],[0,2]]:',
             'return d.w.swapPair||d.policy===2||d.policy===3?[[1,3],[0,2]]:')
    edit(base/'actions.mjs',"    const worker=this.best(ids,'Tools',dc,quiet);",
         """    const worker=this.best(ids,'Tools',dc,quiet);
    if(!quiet&&ids.some(i=>this.party[i].p.wizardPanel))this.w.sceneCount?.('present');""")
    edit(base/'actions.mjs',"""    if(!quiet&&this.cast(ids.filter(i=>i!==worker),'Knock',{job})){this.alarm++;return true;}""",
         """    if(!quiet&&this.cast(ids.filter(i=>i!==worker),'Knock',{job})){this.alarm++;return true;}
    if(!quiet && worker>=0){
      const actor=this.party[worker];
      if(actor.hp>0&&!actor.dead&&!actor.away&&actor.prepared.has('Knock')&&
          actor.slots.slice(1).some(n=>n>0)){
        this.w.sceneCount?.('sameWorker');
        if(this.w.extraTime){
          const door={id:'local-lock',visible:true,noisePermitted:true,mundane:true,
                      knownFailure:true,distance:5,locked:true};
          const host={
            inspect:()=>({...door}),
            nextAction:()=>{this.tick(true);actor.round();return true;},
            unlockOne:(id,event)=>{
              if(id!==door.id||event.feet!==300||!door.locked)throw Error('wrong lock or noise');
              door.locked=false;this.alarm++;return true;
            },
          };
          if(tryAfterTools(this,worker,job,host))return true;
        }
      }
    }""")
    return target


def run_one(parent,index,confirm=False):
    source=parent/'schools';work=source/label(confirm)
    samples=1024 if confirm else 256
    row=json.loads((source/f'in/{index}.json').read_bytes())
    lv=row['level']
    require(row['spare'] and 5<=lv<=16 and not row['ready'],'ineligible lock comparison')
    base=json.loads(gzip.decompress((parent/f'{lv}.gz').read_bytes()))['base']
    prepared=dict(row['profile'],known=sorted(row['profile']['known']+['Knock']))
    if missing:=set(prepared['known'])-set(base['world']['spells']):
        spells=json.loads((source/'spells.json').read_bytes())
        for n in missing:base['world']['spells'][n]=spells[n]
    slot=len(base['profiles'])
    base['profiles'].extend([prepared,row['profile']])
    base['families']['initial']=[[[[[slot+1],1.0]]for _ in range(4)]for _ in range(4)]
    base['identities'].update(candidate=row['identity'],initial=row['identity'])
    jobs=[]
    for i,j in enumerate(trial.jobs(base,False)[:20]):
        if j['task']not in (8,9,14):continue
        if confirm:j=dict(j,seed=(FINAL if confirm=='final' else CONFIRM)[i%2])
        for swap in (False,True):
            for extra in (False,True):
                jobs.append(dict(j,seats=['initial','candidate','reference'],swapPair=swap,extraTime=extra,sourceJob=i))
    base.update(jobs=jobs,samples=samples)
    p=subprocess.run(['node','--v8-pool-size=1',str(work/'inspect.mjs')],input=trial.encode(base),
                      capture_output=True,timeout=180)
    if p.returncode:raise ValueError(p.stderr.decode(errors='replace')[-1200:])
    rows=[]
    for j,t in zip(jobs,json.loads(p.stdout),strict=True):
        a,b,ref=[t['seats'][k] for k in j['seats']]
        require(t['seed']==j['seed'] and t['samples']==samples,'wrong batch')
        require(a['costs'].get('paid/Knock',0)==0,'unselected spell spent')
        rows.append(dict(identity=row['identity'],index=index,level=lv,team=j['team'],seed=j['seed'],task=j['task'],
                         swap=int(j['swapPair']),extra=int(j['extraTime']),job=j['sourceJob'],mass=row['share'],
                         before=a['mean'][0],after=b['mean'][0],reference=ref['mean'][0],
                         present=b['costs'].get('present',0),self=b['costs'].get('sameWorker',0),
                         casts=b['costs'].get('paid/Knock',0),samples=samples))
    (work/f'results/{index}.json').write_bytes(trial.encode(rows))


def run(parent,workers,confirm=False,*,by_role=False):
    if confirm and not (parent/'schools/roles/paired.csv').is_file():raise ValueError('missing prior observations')
    root=prepare(parent,confirm,by_role=by_role)
    indices=[int(f.stem)for f in sorted((parent/'schools/in').glob('*.json'))
             if (q:=json.loads(f.read_bytes()))['spare'] and 5<=q['level']<=16]
    jobs=[Job(str(i),(sys.executable,'-B','-m','strength.adventure.knock_roles',str(parent),
                         '--index',str(i),*(['--final'] if confirm=='final' else ['--confirm'] if confirm else [])),timeout=400) for i in indices]
    for i,r in enumerate(run_jobs(jobs,workers)):
        if r.error or r.exitcode or r.timed_out:raise ValueError((r.key,r.error,r.stderr.decode(errors='replace')[-770:]))
        if i%40==0:print(i+1,len(jobs),flush=True)
    rows=[x for i in indices for x in json.loads((root/f'results/{i}.json').read_bytes())]
    if by_role:
        refs={}
        for row in rows:
            if row['team']!='mixed':continue
            key=(row['level'],row['task'],row['seed'])
            require(refs.setdefault(key,row['reference'])==row['reference'],'identical controls diverged')
    trial.write(root/'paired.csv',rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent',type=Path)
    parser.add_argument('--workers',type=int,default=1)
    parser.add_argument('--index',type=int)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--confirm',action='store_true')
    group.add_argument('--final',action='store_true')
    parser.add_argument('--by-role',action='store_true')
    args=parser.parse_args()
    root=args.parent.resolve()
    if root.is_relative_to(ROOT):parser.error('run outside project')
    mode='final' if args.final else args.confirm
    if args.index is None:run(root,args.workers,mode,by_role=args.by_role)
    else:run_one(root,args.index,mode)
