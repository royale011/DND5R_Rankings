"""Run the unchanged delivery objective on original and newly joined party members."""
import argparse
import csv
import json
from pathlib import Path
import subprocess

from . import matched_party_rules, party_expansion as expansion
from .field_edition import verify
from .live_pilot import HERE,ROOT,encode,sha
from .reassessment_report import require,table
from .study_baseline import SEEDS

REFERENCE=ROOT/'docs/work-notes/adventure-policy-evidence/reassessment-20261212'


def observe(seat,attempts):
    require([r['seed'] for r in attempts]==list(SEEDS),'changed dice set')
    require(len({(r['sourceSnapshot'],tuple(r['slotsBefore'])) for r in attempts})==1,
            'replaced character or initial resources')
    for r in attempts:
        goal=r['objective']
        require(goal['scorable'] and goal['id']=='signed-original' and type(goal['value']) is bool and
                goal['value']==(r['original']['holder']=='receiver')==(goal['delivered']==['packet-a'])
                and (not goal['value'] or r['elapsed']<180),'missing original or late delivery')
        casting=r['cast'] is not None
        require((r['paperReceipt'] is not None)==(r['check'] is not None)==(not casting) and
                r['blankSheets']==int(casting),'missing page cost or unaudited strategy')
        debits=[a-b for a,b in zip(r['slotsBefore'],r['slotsAfter'],strict=True)]
        require(all(delta in (0,1) for delta in debits) and sum(debits)==int(casting),'wrong debit')
        if seat in expansion.subjects():
            require(not casting and not debits,'unbound extra payment')
    return dict(identity=seat,trials=len(attempts),delivered=sum(r['objective']['value'] for r in attempts),
                paper=sum(r['check'] is not None for r in attempts),slots=sum(r['cast'] is not None for r in attempts))


def run(work,level,study):
    require(not work.exists() and not work.is_relative_to(ROOT) and
            not work.is_relative_to(study),'new external output required')
    seats=sorted(expansion.subjects()+matched_party_rules.subjects())
    old=(REFERENCE/'courier.csv').read_bytes()
    require(sha(old)==json.loads((REFERENCE/'missions.json').read_bytes())['tables']['courier'],'changed original')
    previous={r['identity']:r for r in csv.DictReader(old.decode().splitlines()) if int(r['level'])==level}
    info=json.loads((study/'report.json').read_bytes())
    require(info['level']==level and info['rankingEligible'] is False and
            sha((study/'seats.csv').read_bytes())==info['table'] and
            sha((study/'receipts.json').read_bytes())==info['receipt'],'changed Study control')
    single={r['seat']:r for r in json.loads((study/'receipts.json').read_bytes())
            if r['deadline']==180 and r['dash'] is False}
    roster={r['identity']:r for r in csv.DictReader((study/'seats.csv').read_text(encoding='utf-8').splitlines())
            if r['deadline']=='180' and r['dash']=='False'}
    output,recipe=expansion.build_courier(work,level,seats)
    rows=[]
    for seat in seats:
        selected=recipe['selections'][seat]
        require(selected['identity']==seat and selected['profileSha256']==roster[seat]['profile'],
                'different originally selected character')
        raw=subprocess.check_output(['node','--v8-pool-size=1',str(output/'matched_party.mjs'),seat,
                                     str(SEEDS[0]),str(len(SEEDS)),'{"deadline":180,"considerTime":false}'],
                                    cwd=ROOT,timeout=180)
        trials=json.loads(raw)
        result=observe(seat,trials)
        if seat in previous:
            old=previous[seat]
            require((result['delivered'],result['slots'],result['paper'])==
                    tuple(int(old[k]) for k in ('normal','normalSlots','normalChecks')),
                    'extension changed original routes')
        for a,b in zip(trials,single[seat]['seeds'],strict=True):
            if a['check']:
                require(a['check']['rolls']==b['rolls'] and a['check']['total']==b['total'] and
                        a['objective']['value']==b['delivered'] and a['elapsed']==b['elapsed'],
                        'Study-only control and actual party disagree')
        (work/(sha(seat.encode())+'.json')).write_bytes(raw)
        rows.append(dict(level=level,**result,studyOnly=single[seat]['delivered'],
                         newSeat=seat in expansion.subjects(),profile=selected['profileSha256'],receipt=sha(raw)))
    verify(output)
    verify(work/recipe['parent'])
    data=table(rows)
    (work/'comparison.csv').write_bytes(data)
    report=dict(level=level,party=recipe['parent'],edition=output.name,rankingEligible=False,
                seats=len(rows),new=len(expansion.subjects()),study=info['bundle'],
                producer=sha(Path(__file__).read_bytes()),table=sha(data))
    (work/'report.json').write_bytes(encode(report))
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--level',type=int,choices=matched_party_rules.LEVELS,required=True)
    p.add_argument('--study',type=Path,required=True)
    args=p.parse_args()
    print(run(args.work.resolve(),args.level,args.study.resolve()))
