"""Account for rest cost vs clock transitions. Not player actions or scored scenarios."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import subprocess
import sys

from . import career_bard as bard, career_replay as trial
from ..physical_workers import Job,run_jobs
from ..storage import ROOT

LEVELS=(10,17,18,19,20)


def instrument(parent):
    folder=parent/'bard'
    text=(folder/'bard_respite.mjs').read_text()
    anchor="if(permitted==='wait'){"
    if text.count(anchor)!=1:raise ValueError('unknown control')
    (folder/'split.mjs').write_text(text.replace(anchor,anchor+"""
    if(day.w.onlySlot)one.slots[1]--;
    if(day.w.onlyTurn)one.slotTurn=true;"""))
    src=(folder/'follow.mjs').read_text()
    marker='    const party=d.party;'
    if src.count(marker)!=1:raise ValueError('missing terminal observation')
    (folder/'split-driver.mjs').write_text(src.replace("from './bard_respite.mjs'","from './split.mjs'"))


def collect(parent,lv):
    original=json.loads(gzip.decompress((parent/f'{lv}.gz').read_bytes()))
    base=original['base']
    arms,world=bard.funded(lv)
    chosen,_,signature=arms['low_coverage']
    previous=json.loads((parent/f'bard/{lv}.json').read_bytes())['low_coverage']
    if signature!=previous['proof']or trial.sha(chosen)!=previous['profile']:raise ValueError('changed history')
    for p,_,_ in arms.values():
        for n in p['known']:
            if n not in base['world']['spells']:base['world']['spells'][n]=world['spells'][n]
    base['profiles'].append(chosen)
    base['identities']['candidate']='Bard'
    count=json.loads((parent/f'results/{lv}-0.json').read_bytes())['samples']
    jobs=trial.jobs(base,False)[:20]
    indices=[i for i,q in enumerate(jobs)if q['task'] in (9,15,19)]
    base.update(jobs=[jobs[i]for i in indices],samples=count)
    outcomes={}
    for mode in ('noCast','wait','costlyWait','onlySlot','onlyTurn','cost','ten'):
        probe=mode.startswith('only') or mode=='costlyWait'
        spec=dict(base,respite='wait' if probe else mode,
                  world=base['world']|{mode:True} if probe else base['world'])
        process=subprocess.run(['node','--v8-pool-size=1',str(parent/'bard/split-driver.mjs')],input=trial.encode(spec),
                               capture_output=True,timeout=180)
        if process.returncode:raise ValueError(process.stderr.decode(errors='replace')[-1200:])
        outcomes[mode]=[]
        for i,row in zip(indices,json.loads(process.stdout),strict=True):
            v=row['seats']['candidate']
            if mode in ('ten','noCast') and v['mean'][0]!=previous[mode]['rows'][i][0]:
                raise ValueError('bound result changed')
            if len(v['traces'])!=count:raise ValueError('missing observations')
            outcomes[mode].append(v['traces'])
    rows=[]
    for j,i in enumerate(indices):
        stats=Counter()
        for a,b in (('noCast','wait'),('wait','costlyWait'),('wait','onlySlot'),
                    ('wait','onlyTurn'),('onlySlot','cost'),('onlyTurn','cost'),('cost','ten')):
            label=a+'-'+b
            for x,y in zip(outcomes[a][j],outcomes[b][j],strict=True):
                for metric in ('hp','alive','active','delivery'):
                    diff=y[metric]-x[metric]
                    stats[label+'/'+metric+'Changed']+=abs(diff)>1e-10
                    stats[label+'/'+metric+'Total']+=diff
        rows.append(dict(level=lv,day=jobs[i]['task'],team=jobs[i]['team'],seed=jobs[i]['seed'],**stats))
    (parent/f'bard/split-{lv}.json').write_bytes(trial.encode(rows))


def run(parent,workers):
    instrument(parent)
    cmds=[Job(str(l),(sys.executable,'-B','-m','strength.adventure.respite_isolation',
              str(parent),'--level',str(l)),timeout=360) for l in LEVELS]
    for job in run_jobs(cmds,workers):
        if job.error or job.timed_out or job.exitcode:
            raise ValueError((job.key,job.error,job.stderr.decode(errors='replace')[-740:]))
    rows=[r for l in LEVELS for r in json.loads((parent/f'bard/split-{l}.json').read_bytes())]
    trial.write(parent/'split.csv',rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent',type=Path)
    parser.add_argument('--workers',type=int,default=1)
    parser.add_argument('--level',type=int,choices=LEVELS)
    args=parser.parse_args()
    directory=args.parent.resolve()
    if directory.is_relative_to(ROOT):parser.error('run outside project')
    if args.level:collect(directory,args.level)
    else:run(directory,args.workers)
