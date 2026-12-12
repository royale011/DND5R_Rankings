"""Summarize an already executed, source-only census without publishing private paths."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from .source_census import stamp


def load(path):
    return json.loads(path.read_bytes())


def verify(root):
    plan, report = load(root/'plan.json'), load(root/'report.json')
    if (plan['scope'] != 'source-projection-only' or plan['ranking_eligible'] is not False
            or plan['population'] != 'admitted-cold-input-intersection'
            or report['source_complete'] is not False or report['ranking_eligible'] is not False
            or report['plan_sha256'] != stamp(plan) or report['cases'] != len(plan['cases'])
            or report['producer_errors'] or report['changed_inputs']):
        raise ValueError('need the complete, consistent public projection report')
    keys = [stamp(c) for c in plan['cases']]
    receipts = [key for r in report['execution'] for key in r.get('case_keys',[r['key']])]
    if (not keys or len(set(keys)) != len(keys) or receipts != keys or
            any(r['exitcode'] != 0 or r['timed_out'] or r['error'] for r in report['execution'])):
        raise ValueError('missing, duplicate, reordered or unsuccessful worker receipt')
    return plan, report


def summarize(root, independent=None):
    plan, report = verify(root)
    levels=Counter()
    counts=Counter()
    gaps=Counter()
    statuses=Counter()
    issues=Counter()
    witnesses=[]
    expected={stamp(c) for c in plan['cases']}
    if independent:
        check,_ = verify(independent)
        for k in ('resource_index','source_census_sha256','variant','window','stock','paid','review','review_producers'):
            if check.get(k)!=plan.get(k):
                raise ValueError('independent run used different inputs')
        if check.get('process_scope')=='one-identity':
            raise ValueError('expected independent single-case replays')
        for c in check['cases']:
            key=stamp(c)
            if key not in expected:
                raise ValueError('replay case outside census')
            path=Path('cases')/(key+'.json')
            if (root/path).read_bytes() != (independent/path).read_bytes():
                raise ValueError(('inconsistent replay',c))
            witnesses.append(c)
    proof=hashlib.sha256()
    for c in plan['cases']:
        data=(root/'cases'/(stamp(c)+'.json')).read_bytes()
        r=json.loads(data)
        if any(r.get(k)!=v for k,v in c.items()) or r.get('status')!='projected' or r.get('ranking_eligible') is not False:
            raise ValueError('invalid source result')
        if (r.get('review')!=plan.get('review') or
                any(('review' in alt)!=('review' in plan) for alt in r['alternatives'])):
            raise ValueError('mixed review evidence')
        for source in r['producers']+r['sources']:
            if report['source_file_hashes'].get(source['path'])!=source['sha256']:
                raise ValueError('inconsistent producer')
        proof.update(hashlib.sha256(data).digest())
        lv=str(c['level'])
        levels[lv]+=1
        for alt in r['alternatives']:
            counts[lv]+=1
            statuses[alt['status']]+=1
            for g in alt['gaps']:
                gaps[g['basis']+': '+g['reason']]+=1
            if alt['status']=='unsupported':
                issues[(c['identity'],c['level'])]+=1
    recomputed={'projected':sum(levels.values()),**{'alternatives:'+k:v for k,v in statuses.items()}}
    if recomputed!=report['status_counts'] or gaps!=report['gap_counts']:
        raise ValueError('inconsistent aggregate evidence')
    return dict(**({'review':plan['review']} if 'review' in plan else {}),
                scope=plan['scope'],rankingEligible=False,allEffectsCovered=False,planSha256=stamp(plan),
                censusCode=plan['source_census_sha256'],orderedCaseDigests=proof.hexdigest(),
                index=plan['resource_index'],sourceFileCount=len(report['source_file_hashes']),
                sourceRevisions=stamp(report['source_file_hashes']),subjects=len(plan['subjects']),
                eligible=len(plan['cases']),outsideCareer=len(plan['excluded']),
                levels={k:dict(identities=levels[k],alternatives=counts[k]) for k in sorted(levels,key=int)},
                alternatives=dict(statuses),unsupported=[dict(identity=k,level=lv,count=n) for (k,lv),n in sorted(issues.items())],
                gapOccurrences=dict(gaps.most_common()),independentColdMatches=witnesses)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    parser.add_argument('--independent',type=Path)
    args=parser.parse_args()
    print(json.dumps(summarize(args.run,args.independent),ensure_ascii=False,indent=2))
