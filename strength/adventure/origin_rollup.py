"""Join the historical known-name audits. No new or old grant is a payment."""
from collections import Counter, defaultdict
import argparse
import hashlib
import json
from pathlib import Path

from . import known_batch
from .live_pilot import ROOT, sha
from .source_census import stamp, write


def require(value,reason):
    if not value:
        raise ValueError(reason)


def secondary(directory,kind,baseline):
    data=(directory/'matched.jsonl').read_bytes()
    info=json.loads((directory/'report.json').read_bytes())
    require(info['kind']==kind and info['source']==baseline and info['matched']==sha(data)
            and info['rankingEligible'] is False,'wrong grant evidence')
    bound={}
    cases=set()
    for line in data.splitlines():
        r=json.loads(line)
        key=r['identity'],r['level']
        require(key not in cases,'duplicate grant case')
        cases.add(key)
        for a in r['options']:
            k=(*key,a['family'],a['alternative'])
            require(k not in bound,'duplicate submitted option')
            bound[k]=dict(profile=a['profile'],source=r['input'],found=set(a['located']))
    require(len(cases)==info['levels'] and len(bound)==info['counts']['options'],'incomplete grant records')
    return bound,info


def tally(detail,others):
    original=set(detail['original'])
    first=set(detail['located'])
    require(first<=original and all(row<=original for row in others),'foreign known name')
    found=first.union(*others)
    return Counter(options=1,originalNames=len(original),found=len(found),
                   unresolvedNames=len(original-found),optionsWithUnresolved=int(original!=found),
                   newlyLocatedOptions=int(bool(found)),allNamesLocated=int(original==found),
                   overlaps=len(first)+sum(map(len,others))-len(found),
                   otherUsesUnproved=len(detail['otherRoutes']))


def merge(census,known,feat,pact):
    main=json.loads((known/'report.json').read_bytes())
    plan=json.loads((known/'plan.json').read_bytes())
    require(main['plan']==stamp(plan) and main['rankingEligible'] is False and
            main['baseline']==plan['inputDigest'],'wrong known-name audit')
    reference=json.loads((ROOT/'docs/work-notes/adventure-policy-evidence/reassessment-20261212/verified-sources.json').read_bytes())
    require(reference['orderedCaseDigests']==main['baseline'],'unknown reference')
    extras=[secondary(d,k,main['baseline']) for d,k in ((feat,'feat'),(pact,'pact'))]
    totals=Counter()
    by_class=defaultdict(Counter)
    seen=set()
    hashed=hashlib.sha256()
    # source_census JSON sorts object keys at serialization. Restore the
    # original case order from the authenticated input receipt, not a map.
    source_plan=json.loads((census/'plan.json').read_bytes())
    require(stamp(source_plan)==reference['planSha256'],'wrong original work order')
    expected={stamp(c) for group in plan['groups'].values() for c in group}
    require(len(expected)==main['totals']['identityLevels'],'incomplete known audit')
    for c in source_plan['cases']:
        key=stamp(c)
        if key not in expected:
            continue
        payload=(known/'cases'/(key+'.json')).read_bytes()
        hashed.update(hashlib.sha256(payload).digest())
        r=json.loads(payload)
        b=json.loads((census/'cases'/(key+'.json')).read_bytes())
        require(r['case']==c and r['details']==known_batch.reconcile(b,r['proof']),'invalid primary case')
        for a in r['details']:
            k=(c['identity'],c['level'],a['family'],a['alternative'])
            require(k not in seen,'duplicate original position')
            seen.add(k)
            other=[]
            for group,info in extras:
                if k in group:
                    match=group.pop(k)
                    require(match['source']==b['input_sha256'] and match['profile']==a['profile'],
                            'foreign selection, family or build')
                    other.append(match['found'])
            delta=tally(a,other)
            totals.update(delta)
            by_class[c['identity'].split('/')[0]].update(delta)
    require(hashed.hexdigest()==main['receipts'] and totals['options']==main['totals']['options']
            and totals['originalNames']==main['totals']['originalNames'],'partial first audit')
    require(all(not x['found'] for group,_ in extras for x in group.values()),'unmatched second proof')
    return dict(baseline=main['baseline'],receipts=[main['receipts'],*[info['matched'] for _,info in extras]],
                scope='known-name provenance in old openings; not use, effects or repaired book results',
                program=sha(Path(__file__).read_bytes()),rankingEligible=False,paymentAuthority=False,
                byClass=by_class,totals=totals)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('census','known','feat','pact','out'):
        parser.add_argument('--'+arg,type=Path,required=True)
    a=parser.parse_args()
    out=a.out.resolve()
    require(not out.exists() and not out.is_relative_to(ROOT),'new external output only')
    result=merge(a.census,a.known,a.feat,a.pact)
    write(out,result)
    print(result['totals'])
