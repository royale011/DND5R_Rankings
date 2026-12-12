"""Reduce witnessed route outcomes to reproducible, non-ranking tables."""
from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path

from . import matched_party_rules, spell_day
from .live_pilot import HERE,ROOT,sha
from .paired_outcomes import compare
from .validation import encode

WINDOWS={'standard':(180,False),'short':(120,False),'aware':(120,True)}


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def table(rows):
    stream=io.StringIO()
    out=csv.DictWriter(stream,fieldnames=tuple(rows[0]),lineterminator='\n')
    out.writeheader()
    out.writerows(rows)
    return stream.getvalue().encode()


def courier_records(data,level,settings):
    """One original per role. A cast or successful Study alone is never delivery."""
    roster=matched_party_rules.subjects()
    require(data['registered']==roster and data['completeRequested'] is True and
            data['rankEligible'] is False and data['support']==matched_party_rules.SUPPORT and
            data['level']==level and data['count']==12 and data['seed']==55111,'incomplete or changed dispatch')
    due,aware=settings
    require(data['announcement']==dict(deadline=due,considerTime=aware),'wrong announced time')
    require([r['identity'] for r in data['rows']]==roster,'missing or duplicate seat')
    result={}
    for seat in data['rows']:
        name=seat['identity']
        require(seat['status']=='executed','unexecuted identity')
        key=seat['edition']
        recipe=data['editions'][key]
        sel=recipe['selections'][name]
        require(recipe['parent']==matched_party_rules.FULL_PARENT[level] and
                recipe['producer']==sha((HERE/'matched_party.py').read_bytes()) and
                recipe['evidenceProducer']==sha((HERE/'matched_party_rules.py').read_bytes()) and
                sel['pick']==f'{name}:{level}:0:0:0:0','foreign source or build')
        attempts=seat['trials']
        require([t['seed'] for t in attempts]==list(range(55111,55123)),'incomplete roll set')
        outcomes=[]
        for trial in attempts:
            goal=trial['objective']
            require(goal['scorable'] and goal['id']=='signed-original' and type(goal['value']) is bool,
                    'unresolved receipt')
            success=goal['value']
            require(success==(trial['original']['holder']=='receiver') and
                    success==(goal['delivered']==['packet-a']) and
                    (not success or trial['elapsed']<due),'wrong recipient or deadline')
            used=sum(trial['slotsBefore'])-sum(trial['slotsAfter'])
            require(used==int(trial['cast'] is not None),'unmatched slot debit')
            require((trial['paperReceipt'] is None)==(trial['check'] is None),'unmatched Study action')
            outcomes.append((trial['seed'],success))
        sources={(r['sourceSnapshot'],tuple(r['slotsBefore']),r['openingSlotRoute']) for r in attempts}
        require(len(sources)==1,'initial conditions changed between dice')
        result[name]=dict(version=key,source=sel['sourceId'],initial=sources.pop(),rolls=outcomes,
                          slotUses=sum(t['cast'] is not None for t in attempts),
                          handChecks=sum(t['check'] is not None for t in attempts))
    return result


def courier_table(records):
    rows=[]
    for level in matched_party_rules.LEVELS:
        sets={k:courier_records(records[k,level],level,settings) for k,settings in WINDOWS.items()}
        for name,base in sets['standard'].items():
            short,aware=sets['short'][name],sets['aware'][name]
            for other in (short,aware):
                require(all(base[k]==other[k] for k in ('initial','source','version')),'changed initial role')
            contrasts=compare(short['rolls'],aware['rolls'])
            won=lambda r:sum(x for _,x in r['rolls'])
            rows.append(dict(level=level,identity=name,opening=base['initial'][2],trials=contrasts['total'],
                normal=won(base),short=won(short),aware=won(aware),gained=contrasts['gains'],lost=contrasts['losses'],
                normalSlots=base['slotUses'],shortSlots=short['slotUses'],awareSlots=aware['slotUses'],
                normalChecks=base['handChecks'],awareChecks=aware['handChecks']))
    return rows


def station(row):
    """Do not infer delivery, healing, or an extra turn from a preparation."""
    window=row['window']
    before=row['initial']['states']['operator']['slots']
    need=row['continuity']
    require(need['sameActorAndIO'] is True and len(row['stations'])==3 and
            all(s['choice']==s['receivedOrder'] for s in row['stations']),'broken handover')
    gained=window['added']
    if gained:
        require(window['event'] and window['known'] and len(gained)<=window['budget'] and
                len(gained)==len(window['dropped']),'unjustified preparation')
    deliveries=row['stations']
    harm=[s['hpBeforeHandling']-s['hpAfterHandling'] for s in deliveries]
    appointment=row.get('appointment',{})
    cast=appointment.get('casting')
    if appointment.get('status')=='completed':
        require(cast and cast['slotsBefore']==cast['slotsAfter'] and cast['payment']['route']=='ritual'
                and cast['end']-cast['start']==606 and len(cast['turns'])==101,
                'invalid appointment evidence')
    payments=[e for e in row['events'] if e['kind']=='cast' and e['spell']=='Detect Magic']
    vials=[item['itemId'] for item in row['inventoryHistory'] if item['kind']=='quantity-expended']
    require(len(set(vials))==len(vials)<=2,'duplicate or invented stock')
    return dict(level=row['level'],subject=row['subject'],condition=row['condition'],
        arm=row.get('arm','baseline'),received=bool(window['known']),completedRest=bool(window['event']),
        changes=len(gained),added=' | '.join(gained),dropped=' | '.join(window['dropped']),
        appointment=appointment.get('status','none'),ritualTurns=len(cast['turns']) if cast else 0,
        detectSlots=len(payments),injuryFree=sum(n==0 for n in harm),handlingLoss=sum(harm),
        vials=len(vials),openingSlots=sum(before),remainingSlots=sum(row['final']['operator']['slots']))


def relays(records):
    rows=[]
    initial={}
    comparisons={}
    for seconds,report in records.items():
        require(report['rankingEligible'] is False and report['ritualVariant']['lead']==seconds and
                report['ritualVariant']['protect']==['Wish'],'wrong experiment')
        require(all(sha((HERE/name).read_bytes())==h for name,h in report['program'].items()),
                'changed spell study')
        seen=set()
        for r in report['rows']:
            key=r['subject'],r['level'],r['condition'],r.get('arm','baseline')
            require(key not in seen,'duplicate trial')
            seen.add(key)
            require(initial.setdefault(key[:2],r['initial'])==r['initial'],'different opening sheet or inventory')
            if 'arm' not in r:
                # Bundle addresses vary with how many other choices are being
                # materialized. No other data may differ in repeated controls.
                reading=station(r)
                require(comparisons.setdefault(key,reading)==reading,'baseline changed with lead time')
                if seconds!=606:
                    continue
            rows.append(dict(lead=seconds if 'arm' in r else '',**station(r)))
        base=set(spell_day.SUBJECTS) if seconds==606 else {'Wizard'}
        levels=set(spell_day.LEVELS) if seconds==606 else {17}
        expected={(s,l,c,'baseline') for s in base for l in levels for c in spell_day.CONDITIONS}
        expected.update(('Wizard',l,c,a) for l in levels for c in spell_day.CONDITIONS for a in ('slot-control','book-ritual'))
        if seconds==606:
            expected.update(('Wizard',l,'early-long',a) for l in levels for a in ('ritual-interrupted','book-unavailable'))
        require(expected==seen,'incomplete spell-day coverage')
    return rows


def make(inputs,out):
    require(not out.exists() and not out.is_relative_to(ROOT) and not out.is_relative_to(inputs),
            'use a new directory outside the source and records')
    files={}
    def load(name):
        raw=(inputs/name).read_bytes()
        files[name]=sha(raw)
        return json.loads(raw)
    courier=courier_table({(k,l):load(f'{k}-{l}.json') for k in WINDOWS for l in matched_party_rules.LEVELS})
    relay=relays({s:load(f'{name}.json') for s,name in ((606,'spell-replay'),(605,'spell-short'),(0,'spell-zero'))})
    report=dict(rankingEligible=False,sourceReceipts=files,reportProgram=sha(Path(__file__).read_bytes()),
                couriers=len(courier),relayConditions=len(relay),courierDefinitions=WINDOWS,tables={})
    out.mkdir(parents=True)
    for name,measurements in [('courier',courier),('relay',relay)]:
        raw=table(measurements)
        (out/(name+'.csv')).write_bytes(raw)
        report['tables'][name]=sha(raw)
    (out/'summary.json').write_bytes(encode(report))
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(make(args.inputs.resolve(),args.out.resolve())['tables']))
