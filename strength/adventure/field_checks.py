"""Run paired spot checks for the field child editions, without granting scores."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess

from . import fieldcare, fieldorder
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle


def settings():
    for environment in fieldcare.ENVIRONMENTS:
        cells = fieldcare.CELLS
        if environment in ('relapse', 'bound'):
            cells = cells[:2]
        elif environment=='dispersing':
            cells = cells[2:]
        yield dict(environment=environment, cells=list(cells), stock='none', prior=False)
    for stock in ('held','packed'):
        yield dict(environment='standard', cells=list(fieldcare.CELLS), stock=stock, prior=False)
    yield dict(environment='standard', cells=list(fieldcare.CELLS), stock='held', priority='spell', prior=False)
    yield dict(environment='standard', cells=list(fieldcare.CELLS), stock='none', prior=True)


def check(value, reason):
    if not value:
        raise ValueError(reason)


def care_cases(data, spec):
    expected=[(t,cell) for t in spec['tiers'] for cell in spec['cells']]
    check([(r['tier'],r['cell']) for r in data['runs']]==expected,'wrong medical dispatch')
    for r in data['runs']:
        check(all(r[k]==spec[k] for k in ('environment','stock','seed')) and r['priority']==spec.get('priority','potion') and
              (r['priorCare'] is not None)==spec['prior'] and r['rankEligible'] is False and
              r['fieldParent']==data['fieldParent'],'wrong field conditions')
        opening=r['opening']['medicSlots']
        previous=opening
        for turn in r['turns']:
            check(turn['beforeSlots']==previous,'lost resource state between medical turns')
            previous=turn['afterSlots']
        check(previous==r['final']['medicSlots'] and len(r['turns'])==r['rounds'],
              'wrong medical account at close')
        costs=sum(opening)-sum(previous)
        earlier=sum(r['arrival']['medicSlots'])-sum(opening)
        check(costs>=0 and earlier>=0 and (not earlier or spec['prior']),'unexpected change in spell slots')
        people=r['outcomes']
        check(len(people)==(1 if r['cell'].startswith('1.') else 3),'lost patient')
        counts=dict(trials=1,slots=costs,earlierSlots=earlier,missingHP=sum(p['missingAtClose'] for p in people))
        if len(people)==1:
            p=people[0]
            counts.update(healedFromZero=int(bool(p['fromZero'])),ableOnOwnTurn=int(bool(p['awakeOnOwnTurns'])),
                          aliveAtSafety=int(p['aliveAtSafety']))
        label='prior' if spec['prior'] else spec['stock'] if spec['stock']!='none' else spec['environment']
        if spec.get('priority')=='spell':
            label+='-spell-first'
        yield (r['tier'],r['cell'],label),counts


def order_cases(data, seed):
    expected=[(t,b) for t in range(1,5) for b in range(2)]
    check(data['seed']==seed and data['rankEligible'] is False and
          [(r['tier'],r['branch']) for r in data['rows']]==expected,'wrong initiative dispatch')
    for row in data['rows']:
        check([r['label'] for r in row['variants']]==['预警','来不及','遮蔽'],'missing timing control')
        first=None
        for episode in row['variants']:
            i,s=episode['initiative'],episode['saves']
            for result,job in ((i,3),(s,4)):
                check(result['cell']['job']==job and result['cell']['tier']==row['tier'] and
                      result['cell']['branch']==row['branch'] and result['score'] is None and
                      result['rankEligible'] is False,'unexpected attachment')
            check(i['after']==s['before'],'lost state between initiative and saves')
            attack=i['attachment']['records'][-1]
            saves=s['attachment']['records'][-1]
            faces={p['id']:p['faces'][0] for p in saves['rolls']}
            check(len(faces)==3 and (first is None or first==faces),'unpaired saving throw dice')
            first=faces
            used=sum(s['before']['slots'])-sum(s['after']['slots'])
            benefits=sum(bool(r.get('benefit')) for r in saves['rolls'])
            check(used in (0,1) and not (benefits and not used),'benefit without payment')
            yield (row['tier'],str(row['branch']),episode['label']),dict(trials=1,
                ahead=len(attack['ahead']), saves=len(saves['passed']), blessed=benefits, slots=used)


def run(work,first,count):
    check(not work.exists() and not work.is_relative_to(ROOT),'new external directory required')
    check(count>0 and first>=0 and first+count<=2**32,'invalid seed interval')
    work.mkdir(parents=True)
    care=fieldcare.build(work,{tier:fieldcare.roster(tier) for tier in fieldcare.TIERS})
    order=fieldorder.build(work)
    plan=dict(first=first,count=count,care=care.name,order=order.name,conditions=list(settings()),
              program=sha(Path(__file__).read_bytes()),rankingEligible=False)
    frozen=encode(plan)
    (work/'plan.json').write_bytes(frozen)
    hashes=[]
    groups=defaultdict(Counter)
    def execute(folder,name,*args):
        verify_bundle(folder,folder.name)
        raw=subprocess.check_output(['node','--v8-pool-size=1',str(folder/'adventure'/(name+'.mjs')),*args],timeout=180)
        hashes.append(sha(raw))
        return json.loads(raw)
    for seed in range(first,first+count):
        for setting in plan['conditions']:
            spec=dict(**setting,tiers=list(fieldcare.TIERS),seed=seed)
            result=execute(care,'fieldcare',encode(spec).decode())
            for key,values in care_cases(result,spec):
                groups['care',*key].update(values)
        for key,values in order_cases(execute(order,'fieldorder',str(seed),'--json'),seed):
            groups['order',*key].update(values)
    for path in (care,order):
        verify_bundle(path,path.name)
    check((work/'plan.json').read_bytes()==frozen and sha(Path(__file__).read_bytes())==plan['program'],
          'field plan changed')
    check(all(row['trials']==count for row in groups.values()),'missing seed')
    result=dict(plan=plan,traceSeries=digest(hashes),rows=[
        dict(study=s,tier=t,cell=c,condition=v,**values) for (s,t,c,v),values in sorted(groups.items())])
    (work/'report.json').write_bytes(encode(result))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',required=True,type=Path)
    parser.add_argument('--first',default=12371,type=int)
    parser.add_argument('--count',default=8,type=int)
    args=parser.parse_args()
    result=run(args.work.resolve(),args.first,args.count)
    print(json.dumps(dict(groups=len(result['rows']),traceSeries=result['traceSeries'],rankingEligible=False)))
