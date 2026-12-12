"""Reproducible comparison of independent controlled tasks and a separate joint run.

One row is a diagnostic at an actual level. Unavailable and incomplete attempts
remain visible. The row order or actor mix is not an estimate of table frequency.
"""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import subprocess
import sys

from strength.physical_workers import Job, run_jobs
from . import controlled_edition
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle


def report_trial(run, request, address):
    for key in ('subject','mode','variant','seed','kit'):
        if run[key] != request[key]:
            raise ValueError('mismatched trial '+key)
    if (run['edition'] != address or run['registeredKeys'] != 176 or
            run['score'] is not None or run['rankEligible'] is not False):
        raise ValueError('not a diagnostic episode')
    tier = controlled_edition.LEVELS.index(run['level']) + 1
    keys = [f'T{tier}.control.{i}.{j}' for i in range(11) for j in range(4)]
    if [r['key'] for r in run['receipts']] != keys:
        raise ValueError('incomplete or reordered task coordinates')
    previous = None
    for row in run['receipts']:
        arms = set()
        if not row['outcomes']:
            raise ValueError('missing outcome')
        for arm in row['outcomes']:
            option = arm['option']
            if option not in ('primary','alternate') or option in arms:
                raise ValueError('invalid or duplicated arm')
            arms.add(option)
            if request['mode']=='joint':
                if option!='primary' or previous is not None and previous!=arm['entry']:
                    raise ValueError('lost continuous actor, resource, clock or position')
                previous=arm['exit']
            status=arm['status']
            if status not in ('delivered','not-delivered','incomplete') or arm.get('score') is not None:
                raise ValueError('unknown controlled outcome')
            if status!='incomplete' and (arm['observed'] is not (status=='delivered') or arm.get('gap')):
                raise ValueError('cannot infer an outcome from a gap')
            observed=arm['observed']
            if row['key'].endswith('.control.1.3') and status=='incomplete' and isinstance(observed,list):
                # Three repeated measurements on the same two patients. A
                # nonempty list does not imply either patient was healed.
                if len(observed)!=3 or any(not isinstance(pair,list) or len(pair)!=2 for pair in observed):
                    raise ValueError('incomplete repeated care observations')
                ids=[person['id'] for person in observed[0]]
                if (len(set(ids))!=2 or any([p['id'] for p in pair]!=ids for pair in observed)
                    or any(not 0<=p['hp']<=p['maxHp'] for pair in observed for p in pair)):
                    raise ValueError('invalid repeated care measurements')
                observed='measurement'
            elif observed is not None and type(observed) is not bool:
                raise ValueError('invalid local observation')
            yield (run['level'],row['key'],option), status, sum(e['kind']=='payment' for e in arm['events']), observed
        if 'primary' not in arms:
            raise ValueError('missing primary arm')


def one(edition, request):
    verify_bundle(edition, edition.name)
    cmd=['node','--v8-pool-size=1',str(edition/'adventure/controlled.mjs'),encode(request).decode()]
    result=subprocess.check_output(cmd,timeout=360)
    runs=[json.loads(line) for line in result.splitlines()]
    if [r['level'] for r in runs]!=request['levels']:
        raise ValueError('missing level or duplicate execution')
    rows=[[*key,status,n,obs] for run in runs for key,status,n,obs in report_trial(run,request,edition.name)]
    return dict(request=request,traceSha256=sha(result),rows=rows)


def summarize(responses, seeds):
    expected = set(seeds)
    if not expected or len(expected) != len(seeds):
        raise ValueError('expected distinct seeds')
    groups=defaultdict(Counter)
    seen=defaultdict(set)
    variants={'reference','structural'}
    for result in responses:
        req=result['request']
        if req['variant'] not in variants or req['seed'] not in expected:
            raise ValueError('unexpected variant or seed')
        if type(req['kit']) is not bool:
            raise ValueError('invalid equipment condition')
        for level,key,arm,status,n,obs in result['rows']:
            cell=(level,key,arm,req['mode'],req['subject'],req['kit'],req['variant'])
            if req['seed'] in seen[cell]:
                raise ValueError('duplicate trial for the same cell and seed')
            seen[cell].add(req['seed'])
            groups[cell][status]+=1
            groups[cell]['payments']+=n
            if status=='incomplete':
                groups[cell][{True:'partialYes',False:'partialNo',None:'unobserved','measurement':'measurement'}[obs]]+=1
    if not groups:
        raise ValueError('missing controlled trial receipts')
    for key in sorted(groups):
        if any((*key[:-2],kit,variant) not in groups for kit in (False,True) for variant in variants):
            raise ValueError('missing paired conditions')
        counts=groups[key]
        if seen[key]!=expected or sum(counts[s] for s in ('delivered','not-delivered','incomplete'))!=len(seeds):
            raise ValueError('inconsistent trial count')
        yield (*key,len(seeds),counts['delivered'],counts['not-delivered'],counts['incomplete'],
               counts['partialYes'],counts['partialNo'],counts['measurement'],counts['unobserved'],counts['payments'])


def execute(work, first, count, workers):
    if work.exists() or work.is_relative_to(ROOT):
        raise ValueError('use a new directory outside the repository')
    if not 0 <= first or count<1 or first+count>2**32:
        raise ValueError('invalid seed interval')
    work.mkdir(parents=True)
    edition=controlled_edition.build(work)
    subjects=[('independent',s) for s in controlled_edition.CLASSES]+[('joint','Wizard')]
    seeds=list(range(first,first+count))
    plan=[dict(levels=list(controlled_edition.LEVELS),tasks=[],mode=mode,subject=s,seed=i,variant=v,kit=kit)
          for mode,s in subjects for i in seeds for kit in (False,True) for v in ('reference','structural')]
    (work/'requests.json').write_bytes(encode(plan))
    jobs=[]
    for request in plan:
        key=digest(request)
        cmd=[sys.executable,'-B','-m','strength.adventure.controlled_coverage','--work',str(work),
             '--trial',encode(request).decode(),'--edition',edition.name]
        jobs.append(Job(key,cmd,cwd=ROOT,timeout=400,env={'UV_THREADPOOL_SIZE':'1','NODE_OPTIONS':'--v8-pool-size=1'}))
    results=run_jobs(jobs,workers=workers)
    rows=[]
    for req,r in zip(plan,results,strict=True):
        if r.key!=digest(req) or r.error or r.timed_out or r.exitcode!=0:
            raise ValueError((r.key,r.error,r.stderr.decode(errors='replace')[-900:]))
        data=json.loads((work/(r.key+'.json')).read_bytes())
        if data['request']!=req:
            raise ValueError('unexpected trial receipt')
        rows.append(data)
    verify_bundle(edition,edition.name)
    cells=list(summarize(rows,seeds))
    table=work/'cells.csv'
    with table.open('w',encoding='utf8',newline='') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(('level','task','arm','mode','actor','kit','variant','trials','delivered','not_delivered',
                         'incomplete','partial_yes','partial_no','measurement','unobserved','payments'))
        writer.writerows(cells)
    return dict(edition=edition.name,program=sha(Path(__file__).read_bytes()),runner='controlled_coverage',
                levels=list(controlled_edition.LEVELS),population=subjects,seeds=seeds,
                roles='Independent or continuous four-member party; joint subject is the focal seat',
                plan=digest(plan),traceSeries=digest([r['traceSha256'] for r in rows]),cells=len(cells),
                table=sha(table.read_bytes()),rankingEligible=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--first',type=int,default=170341)
    p.add_argument('--count',type=int,default=4)
    p.add_argument('--workers',type=int,default=1)
    p.add_argument('--trial',help=argparse.SUPPRESS)
    p.add_argument('--edition',help=argparse.SUPPRESS)
    a=p.parse_args()
    work=a.work.resolve()
    if a.trial:
        if work.is_relative_to(ROOT) or not a.edition or not a.edition.isalnum():
            p.error('invalid trial workspace')
        req=json.loads(a.trial)
        result=one(work/a.edition,req)
        with (work/(digest(req)+'.json')).open('xb') as f:
            f.write(encode(result))
    else:
        report=execute(work,a.first,a.count,a.workers)
        (work/'summary.json').write_bytes(encode(report))
        print(json.dumps(report,ensure_ascii=False,indent=2))
