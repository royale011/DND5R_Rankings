"""Independently read the two interceptions and the 10% locator at the real deadline."""
import argparse
from fractions import Fraction
import json
from pathlib import Path

from strength.physical_workers import Job,run_jobs
from . import route_trials,steading_guide_edition
from .live_pilot import ROOT,sha
from .validation import verify_bundle,digest,encode

WORKER=Path(__file__).with_suffix('.mjs')
REFERENCE=ROOT/'docs/work-notes/adventure-policy-evidence/structural-3A-20261212.json'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unopened_map(row):
    """Only the one registered map. Never infer absence from a missing receipt alone."""
    m=row['atClose']
    return (row['closed'] and row['at']==row['limit'] and not row['material']
            and row['receipt'] is None and m['authorized']==['d33-rift-map']
            and m['opened'] is False and m['alive'] is True and m['holder'] is None
            and m['changes']==[] and isinstance(m['startPoint'],list)
            and len(m['startPoint'])==3 and m['point']==m['startPoint']
            and not any(e['field']!='march' for e in row['recorded']))


def audit(row):
    current=row['assessed']
    require(current['id']=='3A' and current['ranking_eligible'] is False and
            not current['executionFaults'],'wrong authority')
    require([(p['id'],p['weight']) for p in current['parts']]==
            [('stopped',[90,1]),('locator',[10,1])],'changed card terms')
    forces=row['forces']
    require([q['id'] for q in forces]==['force1','force2'],'wrong roster')
    require(all(e['at']<=row['limit'] and e['kind']=='observed' for e in row['recorded']),
            'late or unobserved event')
    stopped,locator=current['parts']
    for q in forces:
        require(not (q['halted'] and q['passed']),'contradictory interception')
        if q['halted'] or q['passed']:
            expected='halted' if q['halted'] else 'passed'
            require([x['value'] for x in row['recorded'] if x['subject']==q['id']
                     and x['field']=='march']==[expected],'unwitnessed interception')
    if stopped['value'] is not None:
        require(all(q['halted'] or q['passed'] for q in forces) and
                type(stopped['value']) in (int,float) and
                stopped['value']==sum(int(q['halted']) for q in forces)/2,'wrong interception value')
    if locator['value'] is not None:
        require(locator['value'] is True and row['receipt'] is not None,'unwitnessed locator')
    if row['receipt']:
        r=row['receipt']
        signals=[(e['subject'],e['field'],e['value']) for e in row['recorded']
                 if e['event']==locator['witness'] and e['at']==r['at']]
        require(locator['value'] is True and r['reliable'] is True and r['recipient']=='camp-guide-01'
                and r['itemId']=='d33-rift-map' and r['itemId'] in row['atClose']['authorized']
                and len(signals)==4 and set(signals)=={
                    (r['itemId'],'locator-target','frost-rift'),
                    (r['itemId'],'locator-evidence','reliable-location'),
                    (r['recipient'],'accepted-locator-source',r['itemId']),
                    (r['recipient'],'locator-receipt','accepted-usable-location')},
                'missing recipient event')
    known=Fraction(0)
    pending=Fraction(0)
    for part in current['parts']:
        weight=Fraction(*part['weight'])/100
        if part['value'] is None:
            require(part['reasons'],'silent missing outcome')
            pending+=weight
        else:
            require(row['closed'] and not part['reasons'],'premature objective result')
            known+=weight*Fraction(part['value'])
    require((current['value'] is None)==bool(pending),'unknown weight must stay open')
    if not pending:
        require(abs(float(known)-current['value'])<1e-12,'inconsistent weighted result')
    # Retain the original contract result exactly, including missing reads.
    # For this specific fixture, an unopened cask at the deadline and an
    # unbroken position/custody record can independently exclude delivery.
    closed_negative=(current['parts'][1]['value'] is None and unopened_map(row))
    remainder=pending-(Fraction(1,10) if closed_negative else 0)
    return dict(known=str(known),upper=str(known+pending),pending=str(pending),
                unopenedAtDeadline=closed_negative,fixtureUpper=str(known+remainder),
                fixtureResult=None if remainder else str(known))


def execute(work,workers=1):
    require(not work.exists() and not work.is_relative_to(ROOT),'new external work directory required')
    reference=json.loads(REFERENCE.read_bytes())
    work.mkdir(parents=True)
    bundle=steading_guide_edition.build(work)
    require(bundle.name==reference['edition'],'changed 3A replay inputs')
    verify_bundle(bundle,bundle.name)
    worlds=route_trials.crossed_worlds('3A')
    require([r['conditions'] for r in reference['cases']]==worlds and reference['trialsPerWorld']==1,
            'not the four declared witnesses')
    cases=[dict(**setting,seed=reference['firstSeed']) for setting in worlds]
    plan=dict(edition=bundle.name,program=sha(WORKER.read_bytes()),cases=cases,
              assessor=sha(Path(__file__).read_bytes()),baseline=sha(REFERENCE.read_bytes()))
    (work/'plan.json').write_bytes(encode(plan))
    jobs=[Job(digest(c),['node','--v8-pool-size=1',str(WORKER),str(bundle),encode(c).decode()],
              cwd=ROOT,timeout=850,env={'UV_THREADPOOL_SIZE':'1'}) for c in cases]
    rows=[]
    results=run_jobs(jobs,workers=workers)
    for c,res in zip(cases,results,strict=True):
        if res.key!=digest(c) or res.exitcode!=0 or res.error or res.timed_out or res.stdout_truncated:
            raise ValueError((res.key,res.error,res.stderr.decode(errors='replace')[-700:]))
        (work/(res.key+'.json')).write_bytes(res.stdout)
    for c,base,res in zip(cases,reference['cases'],results,strict=True):
        row=json.loads(res.stdout)
        require(c==row['settings'],'wrong conditions')
        observed=base['observedCounts']
        require([int(q['halted']) for q in row['forces']]==[observed['first'],observed['second']]
                and int(bool(row['receipt']))==observed['mapDelivered'],'old checkpoint not reproduced')
        row['bound']=audit(row)
        rows.append(row)
    verify_bundle(bundle,bundle.name)
    require(sha(WORKER.read_bytes())==plan['program'] and sha(REFERENCE.read_bytes())==plan['baseline'] and
            sha(Path(__file__).read_bytes())==plan['assessor'] and (work/'plan.json').read_bytes()==encode(plan),
            'changed inputs')
    report=dict(plan=plan,cases=rows,rankEligible=False,scope='one seed; fixed local 3A encounters')
    (work/'report.json').write_bytes(encode(report))
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',required=True,type=Path)
    parser.add_argument('--workers',type=int,default=1)
    args=parser.parse_args()
    print([x['bound'] for x in execute(args.work.resolve(),args.workers)['cases']])
