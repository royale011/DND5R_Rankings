"""Check feats or invocation intent on exact openings from the public source census."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from . import census_report, feat_evidence, inputs, pact_origins, source_census
from .live_pilot import ROOT, sha
from .validation import digest, encode


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bind(old, item):
    require((item['family'],item['alternative'],item['profile_sha256'])==
            (old['family'],old['alternative'],old['profile_sha256']), 'different source choice')
    return set(old['review']['unresolvedKnown'])


def report_case(original,kind):
    key,level=original['identity'],original['level']
    feat=kind=='feat'
    review=(feat_evidence if feat else pact_origins).review(key,level)
    require(review['input_sha256']==original['input_sha256'] and
            review['identity']==key and review['level']==level,'different original input')
    options=review['options'] if feat else [a for g in review['profiles'] for a in g['alternatives']]
    totals=Counter()
    observations=[]
    for old,option in zip(original['alternatives'],options,strict=True):
        outstanding=bind(old,option)
        found=set()
        names={}
        if feat:
            for n,e in option['accepted'].items():
                require(e['histories'] and e['sourceRef']['visibility']=='public','unproved feat')
                totals['confirmedFeatNames']+=1
                found.add(n)
            totals['unresolvedFeatFindings']+=len(option['unresolved'])
        else:
            for n,e in option['spells'].items():
                if 'known' not in e['fields']:
                    continue
                names[n]=dict(origins=[p['basis'] for p in e['origins']],
                              independent=[p['basis'] for p in e['admissions']])
                totals['known/'+n]+=1
                if e['admissions']:
                    found.add(n)
                    totals['independentlyBound/'+n]+=1
                if e['origins']:
                    require(all(p['acquisition_verified'] is False for p in e['origins']),
                            'a declaration is not a learned invocation')
                    totals['implicit/'+n]+=1
                    if not e['admissions']:
                        totals['implicitWithoutOtherProof/'+n]+=1
        totals['options']+=1
        totals['additionalNameProofs']+=len(outstanding & found)
        totals['newlyCoveredOptions']+=int(bool(outstanding) and outstanding<=found)
        observations.append(dict(family=old['family'],alternative=old['alternative'],profile=old['profile_sha256'],
                                 located=sorted(outstanding & found),invocations=names))
    return dict(identity=key,level=level,proof=digest(review),options=observations,
                input=original['input_sha256'],counts=totals)


def run(census,work,kind):
    require(not work.exists() and not work.is_relative_to(ROOT) and not work.is_relative_to(census),
            'supply a new outside directory')
    plan,_=census_report.verify(census)
    verified=ROOT/'docs/work-notes/adventure-policy-evidence/reassessment-20261212/verified-sources.json'
    baseline=json.loads(verified.read_bytes())
    with inputs.full_vocabulary() as modules:
        who={k for k in plan['subjects'] if (feat_evidence.eligible(k,modules)
             if kind=='feat' else modules[0][k].cls=='Warlock' and not modules[0][k].mapped)}
    require(who and (kind!='feat' or len(who)==130),'unexpected source roster')
    work.mkdir(parents=True)
    seal=hashlib.sha256()
    outcomes=work/'matched.jsonl'
    counts=Counter()
    groups=Counter()
    with outcomes.open('xb') as stream:
        for case in plan['cases']:
            payload=(census/'cases'/(source_census.stamp(case)+'.json')).read_bytes()
            seal.update(hashlib.sha256(payload).digest())
            if case['identity'] not in who:
                continue
            original=json.loads(payload)
            require((original['identity'],original['level'])==(case['identity'],case['level']),'changed case')
            row=report_case(original,kind)
            counts.update(row['counts'])
            groups[case['identity']]+=1
            stream.write(encode(row)+b'\n')
            stream.flush()
    require(seal.hexdigest()==baseline['orderedCaseDigests'] and set(groups)==who and
            all(n==plan['subjects'][k]['limit_level'] for k,n in groups.items()), 'wrong baseline or career')
    result=dict(kind=kind,source=seal.hexdigest(),matched=sha(outcomes.read_bytes()),identities=len(who),
                byIdentity=groups,levels=sum(groups.values()),counts=counts,rankingEligible=False,
                program={Path(p).name:sha(Path(p).read_bytes()) for p in
                         (__file__,(feat_evidence if kind=='feat' else pact_origins).__file__)})
    (work/'report.json').write_bytes(encode(result))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',required=True,type=Path)
    parser.add_argument('--census',required=True,type=Path)
    parser.add_argument('--kind',required=True,choices=('feat','pact'))
    a=parser.parse_args()
    print(run(a.census.resolve(),a.work.resolve(),a.kind)['counts'])
