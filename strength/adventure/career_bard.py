"""Replay pre-declared Bard selections on the same jobs. No extra grants for presumed allies."""
from __future__ import annotations
import argparse
from copy import deepcopy
import gzip
import json
from pathlib import Path
import subprocess
import shutil
import sys

from . import bard_selection as selection, inputs, career_replay as run, preparation_study
from ..physical_workers import Job, run_jobs
from ..storage import ROOT


def funded(level):
    # Certify both the pick and the entire prefix through this level.
    packet=inputs.produce('Bard',level)
    seen={}
    for opt in selection.catalogue()['candidates']:
        key=opt['id']
        row=selection.certify(key,level,allowed_books=opt['requiredBooks'])
        source=row['result']['sourcePacket']
        p=deepcopy(source['profile'])
        if source['ordinaryPrepared']!=selection.request(key,level)['prepared']:
            raise ValueError('unpaid Bard selection')
        if set(source['ordinaryPrepared'])-set(p['known']):
            raise ValueError('lost ordinary spell')
        # A different preparation window in a job cannot replace level-up choices.
        p.update(trackBard=True,shortBook=[],longBook=[],flex=[],releasable=[],prepCapacity=0)
        seen[key]=(p,source['ordinaryPrepared'],row['result']['sourcePacketSha256'])
    if level<=9 and seen['low_coverage'][0]!=seen['control_shared_support'][0]:
        raise ValueError('different Bard before career fork')
    return seen,packet['world']


def measured(driver,spec):
    out=subprocess.run(['node','--v8-pool-size=1',str(driver)],input=run.encode(spec),capture_output=True,timeout=180)
    if out.returncode:
        raise ValueError(out.stderr.decode(errors='replace')[-1200:])
    costs=[]
    rows=[]
    for job,r in zip(spec['jobs'],json.loads(out.stdout),strict=True):
        if r['seed']!=job['seed'] or r['samples']!=spec['samples'] or r['coverage_complete']:
            raise ValueError('unpaired Bard trial')
        values=[r['seats'][s]['mean'][0]for s in job['seats']]
        if any(not 0<=x<=1+1e-9 for x in values):
            raise ValueError('invalid endpoint')
        rows.append(values)
        costs.append({k:v for k,v in r['seats']['candidate']['costs'].items() if k.startswith(('paid/','respite/'))})
    return rows,costs


def level(parent,folder,l):
    data=json.loads(gzip.decompress((parent/f'{l}.gz').read_bytes()))
    base=data['base']
    p0=json.loads((parent/f'results/{l}-{data["order"].index(run.MAIN)}.json').read_bytes())
    base.update(samples=p0['samples'],jobs=run.jobs(base,True))
    base['identities']['candidate']='Bard'
    cards,world=funded(l)
    # Add spell definitions, never new positions, paid choices, targets or effects.
    for key,(p,_,_) in cards.items():
        for n in p['known']:
            if n not in base['world']['spells']:
                base['world']['spells'][n]=world['spells'][n]
    base['profiles'].append(None)
    results={}
    for key,(p,prepared,stamp) in cards.items():
        base['profiles'][-1]=p
        rows,used=measured(folder/'instrumented.mjs',base)
        if any(x[1:]!=y[1:] for x,y in zip(rows,p0['rows'],strict=True)):
            raise ValueError('changed comparison actor')
        result=results[key]=dict(rows=rows,payments=used,prepared=prepared,proof=stamp,profile=run.sha(p))
        for mode in ('ten','noCast'):
            condition=dict(base,jobs=base['jobs'][:20],respite=mode)
            values,log=measured(folder/'instrumented.mjs',condition)
            result[mode]=dict(rows=values,payments=log)
        if 'Prayer of Healing' not in prepared and result['ten']!=result['noCast']:
            raise ValueError('unselected prayer changed the result')
        for job in result['ten']['payments']:
            cast=job.get('respite/casts',0)
            if (cast!=job.get('paid/Prayer of Healing/slot',0) or
                    job.get('respite/magicActions',0)!=100*cast or job.get('respite/recipients',0)>4*cast):
                raise ValueError('clock or payment drift')
    if l<=9 and results['low_coverage']['rows']!=results['control_shared_support']['rows']:
        raise ValueError('failed identical opening')
    (folder/f'{l}.json').write_bytes(run.encode(results))


def build(parent,folder,workers):
    plan=json.loads((parent/'plan.json').read_bytes())
    if not (parent/'paired.csv').is_file() or not all((parent/f'results/{l}-{j}.json').is_file()for l,j,_,_ in plan['jobs']):
        raise ValueError('finish and verify the parent replays before using the same reference seats')
    root=parent/'engines'/plan['engines']['named']
    folder.mkdir(exist_ok=False)
    # The dedicated copy keeps the sealed parent intact.
    preparation_study.rules()
    shutil.copytree(root,folder,dirs_exist_ok=True)
    for script in ('preparation_services.mjs','bard_respite.mjs'):
        shutil.copyfile(Path(__file__).with_name(script),folder/script)
    driver=(root/'function_vector_driver.mjs').read_text()
    anchor='const value=old.apply(this,args);'
    if driver.count(anchor)!=1:raise ValueError('unrecognized actor trace')
    driver=driver.replace(anchor,anchor+"""
    if(method==='pay'&&value&&this.p.cls==='Bard'&&this.p.trackBard)
      world.sceneCount?.('paid/'+args[0]+'/'+args[1][0]);""")
    driver="""import {shortWindow} from './bard_respite.mjs';
import {Dice} from './tier-adventure-days/trial/actors.mjs';
import {healAmount} from './tier-adventure-days/trial/healing.mjs';
""" + driver
    guard="  if(spec.rest?.short==='forbid'"
    if driver.count(guard)!=1:raise ValueError('rest marker changed')
    driver=driver.replace(guard,"""  if(spec.respite){
    if(!['ten','noCast','wait','cost','hurt'].includes(spec.respite))throw Error('unknown window');
    return shortWindow(this,option,spec.respite,{Dice,healAmount});
  }
"""+guard)
    (folder/'instrumented.mjs').write_text(driver)
    jobs=[Job(str(l),(sys.executable,'-B','-m','strength.adventure.career_bard',
                str(parent),'--level',str(l)),timeout=600) for l in range(20,0,-1)]
    for r in run_jobs(jobs,workers):
        if r.error or r.timed_out or r.exitcode:
            raise ValueError((r.key,r.error,r.stderr.decode(errors='replace')[-1100:]))
        print('completed level',r.key,flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('parent',type=Path)
    ap.add_argument('--level',type=int,choices=range(1,21))
    ap.add_argument('--workers',type=int,default=1)
    args=ap.parse_args()
    parent=args.parent.resolve()
    if parent.is_relative_to(ROOT):
        ap.error('use the external career replay work folder')
    folder=parent/'bard'
    if args.level is not None:
        level(parent,folder,args.level)
    else:
        build(parent,folder,args.workers)
