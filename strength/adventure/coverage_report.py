"""Reduce the closed common task and the separate role-specific trials.

The JSON and CSV files produced here contain no ranking fields. The artifacts
remain distinct; they cannot be combined into a party completion probability.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

from . import expanded_courier, study_baseline, wizard_replay, party_expansion
from .field_edition import verify
from .live_pilot import ROOT,sha,encode
from .reassessment_report import table, require
from .validation import digest


def read(path):
    return json.loads(path.read_bytes())


def common(folder):
    info=read(folder/'report.json')
    physical=folder/info['bundle']
    verify(physical)
    verify(folder/info['parent'])
    recipe=read(physical/'recipe.json')
    raw=(folder/'receipts.json').read_bytes()
    require(recipe['level']==info['level'] and recipe['version']==info['edition']==study_baseline.VERSION
            and recipe['parent']==info['parent'] and recipe['rankingEligible'] is info['rankingEligible'] is False
            and info['receipt']==sha(raw) and recipe['spellAccess'] is False,'unverified Study control')
    measurements=[]
    paired={}
    previous={}
    for r in json.loads(raw):
        actor=r['seat']
        sel=recipe['selections'][actor]
        m=study_baseline.assess(r,sel)
        measurements.append(m)
        first=[(x['seed'],x['rolls'],x['total']) for x in r['seeds']]
        require(previous.setdefault(actor,first)==first,'different ability checks across conditions')
        bucket=paired.setdefault(actor,{})
        condition=(m['deadline'],m['dash'])
        require(condition not in bucket,'duplicated arm')
        bucket[condition]=m
    require(list(paired)==recipe['examined'] and len(paired)==info['seats'] and
            sha(table(measurements))==info['table']==sha((folder/'seats.csv').read_bytes()),
            'altered or absent control data')
    results=[]
    for arms in paired.values():
        require(tuple(arms)==study_baseline.CONDITIONS,'missing arm')
        a,b,c=arms.values()
        results.append(dict(level=a['level'],identity=a['identity'],variant=a['variant'],
                speed=a['speed'],modifier=a['mod'],floor=a['floor'],dice=a['dice'],checkChance=a['checkChance'],
                checks=a['checks'],walkSeconds=a['arrival'],dashSeconds=c['arrival'],
                walk180=a['received'],walk84=b['received'],dash84=c['received'],seeds=a['attempts'],
                profile=a['profile']))
    summary=dict(info,tests=sum(r['seeds'] for r in results)*len(study_baseline.CONDITIONS))
    summary.update({k:sum(r[k] for r in results) for k in ('checks','walk180','walk84','dash84')})
    summary['walkExactly84']=sum(r['walkSeconds']==84 for r in results)
    return summary,results


def native(folder,study,rows):
    info=read(folder/'report.json')
    require(info['rankingEligible'] is False and info['study']==study['bundle'] and
            info['level']==study['level'],'wrong party or control')
    verify(folder/info['party'])
    verify(folder/info['edition'])
    raw=(folder/'comparison.csv').read_bytes()
    require(sha(raw)==info['table'],'changed delivery register')
    data=list(csv.DictReader(raw.decode().splitlines()))
    prior={r['identity']:r for r in rows if r['variant']=='same'}
    require([r['identity'] for r in data]==sorted(party_expansion.subjects()+expanded_courier.matched_party_rules.subjects()),
            'different set of party members')
    for r in data:
        who=r['identity']
        blob=(folder/(sha(who.encode())+'.json')).read_bytes()
        require(sha(blob)==r['receipt'] and prior[who]['profile']==r['profile'] and
                int(r['studyOnly'])==prior[who]['walk180'],'unmatched native selection')
        actual=expanded_courier.observe(who,json.loads(blob))
        require(all(r[k]==str(v) for k,v in actual.items()),'altered receipt')
    return info,data


def relay(folder):
    info=read(folder/'report.json')
    path=folder/info['bundle']
    verify(path)
    packet=read(path/'packet.json')
    data=read(folder/'receipts.json')
    require(info['rankingEligible'] is False and info['edition']==packet['edition']==wizard_replay.EDITION
            and digest(data)==info['receipts'],'wrong Wizard receipts')
    result=[]
    for r in data:
        sel=packet['selections'][r['pick']]
        result.append(wizard_replay.check_result(r,None if sel['identity']=='Wizard' else sel))
    require(len(result)==info['trials']==78 and sha(table(result))==info['table']==sha((folder/'relay.csv').read_bytes()),
            'altered Wizard rows')
    return info,result


def oath(path):
    data=read(path)
    require(data['rankEligible'] is False and data['edition']=='paladin-oath-day-v1','wrong oath replay')
    rows=[]
    for r in data['rows']:
        cast=r['cast']
        rest=r['rest']
        result=r['study']
        arm=r['arm']
        require(r['status']=='demonstrated' and bool(cast)==(arm!='reserve-slot'),'unobserved oath case')
        if cast:
            fee=cast['payment']
            diff=[x-y for x,y in zip(cast['slotsBefore'],cast['slotsAfter'],strict=True)]
            require(fee['accepted'] and fee['actionId']==cast['actionId'] and
                    fee['cost']['slotRank']==2 and diff[1]==sum(diff)==1 and min(diff)>=0,'invalid spell debit')
        changed=bool(rest['added'])
        require(rest['event']['completed'] and changed==(bool(r['received']) and
                rest['event']['kind']=='long-rest') and
                (not changed or (rest['added']==['Purify Food and Drink'] and rest['dropped']==['Bless']
                 and rest['nextLegalSlot']['spell']=='Purify Food and Drink')),'unproved Paladin replacement')
        rows.append(dict(identity=r['identity'],arm=arm,spell=fee['cost']['spell'] if cast else '',
                         handoffSecond=r['delivery']['at'],rankPaid=2 if cast else 0,
                         check=result['total'],dc=result['dc'],passCheck=result['passed'],
                         received=bool(r['received']),rest=rest['event']['kind'],changes=int(changed),
                         receipt=digest(r)))
    require(len({(m['identity'],m['arm']) for m in rows})==len(rows)==16,'wrong oath sample')
    return dict(child=data['child'],parent=data['parent'],receipts=digest(data)),rows


def render(root,out):
    require(not out.exists() and not out.is_relative_to(ROOT),'new external folder required')
    tables=defaultdict(list)
    sources={}
    for level in study_baseline.fixture.LEVELS:
        info,base=common(root/f'study-final-{level}')
        sources[str(level)]={'control':info}
        tables['study']+=base
        for kind,(meta,rows) in [('party',native(root/f'extra-{level}',info,base)),
                                 ('wizard',relay(root/f'w-relay-{level}'))]:
            sources[str(level)][kind]=meta
            tables[kind]+=rows
    sources['oaths'],tables['oaths']=oath(root/'qa/oath-demo.log')
    out.mkdir(parents=True)
    checksums={}
    for name,rows in tables.items():
        raw=table(rows)
        (out/(name+'.csv')).write_bytes(raw)
        checksums[name]=sha(raw)
    info=dict(edition='career-coverage-v1',program=sha(Path(__file__).read_bytes()),
              sources=sources,tables=checksums,rankingEligible=False)
    (out/'report.json').write_bytes(encode(info))
    return info


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    print(render(args.root.resolve(),args.out.resolve())['tables'])
