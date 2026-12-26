"""Re-evaluate the same controlled tasks with the same initial roll seeds.

Keep route observations, actual attempts and unimplemented coverage separate.
Even a fully observed pair says nothing about a different character or route.
"""
import argparse
from collections import Counter, defaultdict
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

from strength.physical_workers import Job, run_jobs
from . import controlled_coverage, controlled_edition, controlled_recheck
from .live_pilot import HERE, ROOT, sha
from .paired_outcomes import compare
from .validation import digest, encode, verify_bundle

OLD = ROOT/'docs/work-notes/adventure-policy-evidence/controlled-conditions-20261212.json'
ROUTES = frozenset(controlled_recheck.EXTENSIONS)
ATTEMPTS = ('performed','no-route','no-opportunity','unimplemented','interrupted')
FIELDS = ('level','task','arm','mode','actor','kit','variant')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def requests(seeds):
    subjects=[('independent',s) for s in controlled_edition.CLASSES]+[('joint','Wizard')]
    return [dict(levels=list(controlled_edition.LEVELS),tasks=[],mode=mode,subject=s,seed=i,variant=v,kit=kit)
            for mode,s in subjects for i in seeds for kit in (False,True) for v in ('reference','structural')]


def freeze(work, first, count):
    require(not work.exists() and not work.is_relative_to(ROOT),'use a new external work directory')
    require(0<=first and 0<count and first+count<=2**32,'invalid seed range')
    work.mkdir(parents=True)
    updated=controlled_recheck.build(work)
    parent=json.loads((updated/'adventure/controlled.json').read_bytes())['controlledParent']
    for key in (parent,updated.name):
        verify_bundle(work/key,key)
    seeds=list(range(first,first+count))
    plan=dict(before=parent,after=updated.name,seeds=seeds,requests=requests(seeds),
              code={n:sha((HERE/n).read_bytes()) for n in
                    ('controlled_coverage.py','controlled_reassessment.py','paired_outcomes.py','controlled_recheck.py')},
              rankingEligible=False)
    (work/'plan.json').write_bytes(encode(plan))
    return plan


def terminal(code, status, observed, attempt):
    """This is the limit of the inference, not a class-wide ability verdict."""
    if attempt is not None:
        require(attempt in ATTEMPTS,'unknown attempt classification')
        if observed is True:
            require(attempt=='performed','completion without action evidence')
    if observed=='measurement':
        require(code=='1.3' and status=='incomplete','measurement outside repeated care')
        return 'measurement'
    if observed is None:
        require(status=='incomplete','missing observed outcome')
        return 'unobserved'
    require(type(observed) is bool,'outcome must be boolean or unknown')
    if status=='incomplete':
        return 'partial_yes' if observed else 'partial_no'
    require(status==('delivered' if observed else 'not-delivered'),'inconsistent completed observation')
    return 'yes' if observed else 'no'


def classify(code,status,observed,attempt,gap):
    """An unavailable route never means the class cannot solve the task."""
    local=terminal(code,status,observed,attempt)
    require(not gap or status=='incomplete','coverage gap promoted to completion')
    return dict(observation=local,attempt=attempt or 'not-traced',
                observedOutcome=type(observed) is bool,
                coverage='partial' if gap else 'unobserved' if observed is None else 'tested-route-only',
                rankingEligible=False)


def play(path,request):
    verify_bundle(path,path.name)
    raw=subprocess.check_output(['node','--v8-pool-size=1',str(path/'adventure/controlled.mjs'),
                                 encode(request).decode()],timeout=300)
    reports=[json.loads(line) for line in raw.splitlines()]
    require([r['level'] for r in reports]==request['levels'],'changed level list')
    rows=[]
    for report in reports:
        require(report['kit'] is request['kit'],'changed gear condition')
        trial=controlled_coverage.report_trial(report,request,path.name)
        arms=[a for rec in report['receipts'] for a in rec['outcomes']]
        for (key,status,payments,obs),arm in zip(trial,arms,strict=True):
            level,name,option=key
            code=name.split('.control.')[1]
            attempt=arm.get('attempt')
            category=classify(code,status,obs,attempt,arm.get('gap'))['observation']
            rows.append([level,name,option,status,payments,obs,category,attempt,
                         digest(arm['events']),digest(arm['exit']),arm.get('gap'),arm['detail']])
    return dict(request=request,traceSha256=sha(raw),rows=rows)


def run_pair(work,plan,request):
    result={phase:play(work/plan[phase],request) for phase in ('before','after')}
    result['plan']=digest(plan)
    return result


def verify_requests(plan,rows):
    require(plan['rankingEligible'] is False and plan['requests']==requests(plan['seeds']),'invalid request plan')
    require(len(rows)==len(plan['requests']),'missing trials')
    frozen=digest(plan)
    for request,pair in zip(plan['requests'],rows,strict=True):
        require(pair['plan']==frozen and pair['before']['request']==pair['after']['request']==request,
                'different source row, decision fixture or seed')
        for old,new in zip(pair['before']['rows'],pair['after']['rows'],strict=True):
            require(old[:3]==new[:3],'different endpoints')
            code=old[1].split('.control.')[1]
            for arm in (old,new):
                require(arm[6]==terminal(code,arm[3],arm[5],arm[7]),'changed local result')
            if code in ROUTES:
                require(new[7] in ATTEMPTS and old[7] is None,'missing or pre-existing revised decision')
            elif request['mode']=='independent':
                # A new expedition item can change the inventory fingerprint.
                # It cannot silently change a decision in a different task.
                require(old[3:8]==new[3:8],'unrelated standalone outcome changed: '+old[1])
            yield request,code,old,new


def comparison(plan,rows):
    grouped=defaultdict(list)
    counts=defaultdict(Counter)
    match=Counter()
    reasons=defaultdict(Counter)
    intersections=Counter()
    joint=Counter()
    for request,code,old,new in verify_requests(plan,rows):
        q=request
        key=(*old[:3],q['mode'],q['subject'],q['kit'],q['variant'])
        grouped[key].append((q['seed'],old,new))
        for pos,arm in (('before',old),('after',new)):
            counts[pos][arm[6]]+=1
            if code in ROUTES:
                counts[code+'-'+pos][arm[6]]+=1
                if pos=='after':
                    reasons[code][arm[7]]+=1
                    intersections[code,arm[7],arm[6]]+=1
        if q['mode']=='joint':
            joint[code,'observed']+=type(new[5]) is bool
            joint[code,'changed']+=old[5]!=new[5]
        if q['mode']=='joint' and code not in ROUTES and old[5]!=new[5]:
            match['changedLaterObservations']+=1
        if old[5] is None and type(new[5]) is bool:
            match['newlyObserved']+=1
        if new[5] is None and type(old[5]) is bool:
            match['lostObservations']+=1
    table=io.StringIO()
    writer=csv.writer(table,lineterminator='\n')
    header=True
    for key in sorted(grouped):
        entries=grouped[key]
        require([t[0] for t in entries]==plan['seeds'],'unpaired or missing seeds in a cell')
        if key[1].split('.control.')[1] not in ROUTES:
            continue
        bounds=compare(((seed,o[5]) for seed,o,_ in entries),((seed,n[5]) for seed,_,n in entries))
        observed=Counter(n[7] for _,_,n in entries)
        if header:
            writer.writerow((*FIELDS,'before_yes','before_no','after_yes','after_no',*ATTEMPTS,*bounds))
            header=False
        writer.writerow((*key,*(sum(v[i][5] is flag for v in entries) for i in (1,2) for flag in (True,False)),
                         *(observed[x] for x in ATTEMPTS),*bounds.values()))
    split=[dict(task=k,attempt=a,local=o,count=n) for (k,a,o),n in sorted(intersections.items())]
    follow=[dict(task=k,observed=joint[k,'observed'],changed=joint[k,'changed'])
            for k in sorted({k for k,_ in joint})]
    return dict(cells=len(grouped),observations=counts,attempts=reasons,changes=match,
                localByAttempt=split,continuousParty=follow),table.getvalue().encode()


def execute(work,first,count,workers):
    plan=freeze(work,first,count)
    jobs=[]
    for req in plan['requests']:
        cmd=[sys.executable,'-B','-m','strength.adventure.controlled_reassessment',
             '--work',str(work),'--trial',digest(req),'--plan',digest(plan)]
        jobs.append(Job(digest(req),cmd,cwd=ROOT,timeout=640,env={'UV_THREADPOOL_SIZE':'1','NODE_OPTIONS':'--v8-pool-size=1'}))
    results=run_jobs(jobs,workers=workers)
    rows=[]
    for req,r in zip(plan['requests'],results,strict=True):
        if r.key!=digest(req) or r.error or r.timed_out or r.exitcode!=0:
            raise ValueError((r.key,r.error,r.stderr.decode(errors='replace')[-1500:]))
        rows.append(json.loads((work/(r.key+'.json')).read_bytes()))
    require(encode(plan)==(work/'plan.json').read_bytes(),'changed input plan')
    for file,expected in plan['code'].items():
        require(sha((HERE/file).read_bytes())==expected,'changed program during replay')
    for phase in ('before','after'):
        verify_bundle(work/plan[phase],plan[phase])
    reference=json.loads(OLD.read_bytes())
    traces={p:digest([r[p]['traceSha256'] for r in rows]) for p in ('before','after')}
    same=plan['seeds']==reference['seeds']
    if same:
        require(reference['plan']==digest(plan['requests']) and plan['before']==reference['edition'] and
                reference['traceSeries']==traces['before'],'historical measurements not reproduced')
    summary,table=comparison(plan,rows)
    (work/'paired.csv').write_bytes(table)
    return dict(**summary,study='controlled-reassessment-v1',rankingEligible=False,
                baselineReproduced=same,editions={k:plan[k] for k in ('before','after')},
                seeds=plan['seeds'],program=plan['code'],plan=digest(plan),table=sha(table),traceSeries=traces)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',required=True,type=Path)
    p.add_argument('--first',type=int,default=170341)
    p.add_argument('--count',type=int,default=12)
    p.add_argument('--workers',type=int,default=1)
    p.add_argument('--trial',help=argparse.SUPPRESS)
    p.add_argument('--plan',help=argparse.SUPPRESS)
    a=p.parse_args()
    work=a.work.resolve()
    if a.trial:
        require(not work.is_relative_to(ROOT),'external work directory required')
        plan=json.loads((work/'plan.json').read_bytes())
        require(digest(plan)==a.plan,'plan changed before trial')
        req,=[r for r in plan['requests'] if digest(r)==a.trial]
        data=run_pair(work,plan,req)
        with (work/(digest(req)+'.json')).open('xb') as f:
            f.write(encode(data))
    else:
        report=execute(work,a.first,a.count,a.workers)
        (work/'summary.json').write_bytes(encode(report))
        print(json.dumps(report,indent=2,ensure_ascii=False))


if __name__=='__main__':
    main()
