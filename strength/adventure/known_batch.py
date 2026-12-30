"""Pair previously unresolved known names by the exact submitted profile.

Read a complete --lineage source_census. Every new proof is a provenance claim,
not an actor permission. Multiple legal routes are never counted as two spells.
"""
from __future__ import annotations

import argparse
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
import sys

from strength.physical_workers import Job, run_jobs
from . import census_report,known_proof,source_review
from .live_pilot import HERE, ROOT, sha
from .source_census import stamp, write


def require(condition,message):
    if not condition:
        raise ValueError(message)


def reconcile(baseline,proof):
    for field in ('identity','level','input_sha256'):
        require(proof[field]==baseline[field], 'different original input')
    require(proof['ranking_eligible'] is False and proof['paymentAuthority'] is False and
            proof['effectCoverage'] is False,'unreviewed use of a source audit')
    actual={}
    for r in proof['options']:
        key=(r['family'],r['alternative'])
        require(key not in actual,'duplicate proof')
        actual[key]=r
    result=[]
    for alt in baseline['alternatives']:
        key=alt['family'],alt['alternative']
        r=actual.pop(key)
        require(alt['profile_sha256']==r['profile_sha256'],'changed original option')
        missing=set(alt['review']['unresolvedKnown'])
        excluded=set(alt['review']['identifiedKnown'])
        require(not missing.intersection(excluded),'inconsistent original provenance')
        if not missing:
            continue
        found={}
        for n in sorted(missing.intersection(r['accepted'])):
            evidence=r['accepted'][n]
            require(evidence and all(e['refs'] and all(type(i) is int and 0<=i<len(proof['refs'])
                    for i in e['refs']) for e in evidence), 'missing or unbound rule')
            found[n]=sorted({e['basis'] for e in evidence})
        result.append(dict(family=key[0],alternative=key[1],profile=alt['profile_sha256'],
                           original=sorted(missing),located=found,
                           otherRoutes=sorted(set(found).intersection(r['unresolved']))))
    require(not actual,'unmatched proof')
    return result


def calculate(folder,index,source,cases):
    for case in cases:
        key=stamp(case)
        before=json.loads((source/'cases'/(key+'.json')).read_bytes())
        p=known_proof.review(case['identity'],case['level'],index=index)
        details=reconcile(before,p)
        write(folder/(key+'.json'),dict(case=case,details=details,proof=p))


def task_list(source,index):
    plan,report=census_report.verify(source)
    require(plan.get('review')==source_review.EDITION and plan['review_producers']==source_review.producer_hashes(),
            'unverified recheck version')
    require(all(sha((index/k).read_bytes())==v for k,v in plan['resource_index'].items()),'changed shelf')
    tasks=defaultdict(list)
    hasher=hashlib.sha256()
    for case in plan['cases']:
        blob=(source/'cases'/(stamp(case)+'.json')).read_bytes()
        hasher.update(hashlib.sha256(blob).digest())
        row=json.loads(blob)
        require(row['identity']==case['identity'] and row['level']==case['level'] and
                row['review']==plan['review'] and row['ranking_eligible'] is False,'wrong source receipt')
        if any(x['review']['unresolvedKnown'] for x in row['alternatives']):
            tasks[case['identity']].append(case)
    reference=json.loads((ROOT/'docs/work-notes/adventure-policy-evidence/reassessment-20261212/verified-sources.json').read_bytes())
    require(hasher.hexdigest()==reference['orderedCaseDigests'],'unverified previous evidence')
    return tasks,hasher.hexdigest()


def run(work,index,source,workers):
    require(not work.exists() and not work.is_relative_to(ROOT) and not work.is_relative_to(source),
            'new directory outside repository and previous census required')
    tasks,ref=task_list(source,index)
    folder=work/'cases'
    folder.mkdir(parents=True)
    plan=dict(inputDigest=ref,groups=tasks,rankingEligible=False,
              code={f:sha((HERE/f).read_bytes()) for f in ('known_proof.py','known_batch.py')})
    write(work/'plan.json',plan)
    jobs=[]
    for ident,group in tasks.items():
        args=[sys.executable,'-B','-m','strength.adventure.known_batch','--work',str(work),
              '--index',str(index),'--census',str(source),'--identity',ident,'--expected',stamp(plan)]
        jobs.append(Job(stamp(group),args,cwd=ROOT,timeout=900,env={'DND5R_SOURCE_ONLY_ROSTER':'1'}))
    results=run_jobs(jobs,workers=workers)
    errors=[(r.key,r.stderr.decode(errors='replace')[-600:]) for r in results
            if r.error or r.exitcode or r.timed_out]
    require(len(results)==len(jobs) and not errors, ('incomplete worker outputs',len(errors),errors[:2]))
    require(json.loads((work/'plan.json').read_bytes())==plan and
            all(sha((HERE/f).read_bytes())==h for f,h in plan['code'].items()),'changed program or plan')
    totals=Counter()
    by_class=defaultdict(Counter)
    bases=Counter()
    receipts=hashlib.sha256()
    for ident,items in tasks.items():
        for case in items:
            key=stamp(case)
            blob=(folder/(key+'.json')).read_bytes()
            receipts.update(hashlib.sha256(blob).digest())
            out=json.loads(blob)
            before=json.loads((source/'cases'/(key+'.json')).read_bytes())
            require(out['case']==case and out['proof']['audit_sha256']==plan['code']['known_proof.py']
                    and out['details']==reconcile(before,out['proof']),'mismatched audit receipt')
            totals['identityLevels']+=1
            for line in out['details']:
                original,found=line['original'],line['located']
                for counts in (totals,by_class[ident.split('/')[0]]):
                    counts.update(options=1,originalNames=len(original),locatedNames=len(found),
                                  affectedOptions=int(bool(found)),coveredNamesOnOption=int(len(found)==len(original)),
                                  additionalRoutesPending=len(line['otherRoutes']))
                for evidence in found.values():
                    bases.update(evidence)
    summary=dict(edition=known_proof.EDITION,plan=stamp(plan),baseline=ref,receipts=receipts.hexdigest(),
                 identities=len(tasks),totals=totals,byClass=by_class,bases=bases,
                 rankingEligible=False,paymentAuthority=False,effectCoverage=False)
    write(work/'report.json',summary)
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ('--work','--index','--census'):
        p.add_argument(flag,type=Path,required=True)
    p.add_argument('--workers',type=int,default=1)
    p.add_argument('--identity',help=argparse.SUPPRESS)
    p.add_argument('--expected',help=argparse.SUPPRESS)
    a=p.parse_args()
    work,index,source=[x.resolve() for x in (a.work,a.index,a.census)]
    if a.identity:
        plan=json.loads((work/'plan.json').read_bytes())
        require(stamp(plan)==a.expected and not work.is_relative_to(ROOT),'worker inputs changed')
        calculate(work/'cases',index,source,plan['groups'][a.identity])
    else:
        print(run(work,index,source,a.workers)['totals'])
