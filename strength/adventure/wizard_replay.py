"""Scoped native transaction assembly for the three reconstructed Wizards.

Build an addressed child from actual subclass decisions. Do not use a renamed
base character, mutate the historical runtime, or grant by display name.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from . import field_edition, party_edition as party, spell_day, spell_day_rules
from . import wizard_rebuild as rebuild
from . import reassessment_report
from .live_pilot import HERE, ROOT, sha, tree, encode, write
from .native_edition import once
from .validation import digest
from .wizard_course import Course, require, prints
from .source_review import SelectionSources

EDITION = 'adventure-wizard-relay-v1'
FIELD_HOST = '70a531c6dfc995e647a6e17dc1260b0ab9ee7581d1b0a58f1fd1ec35b1553963'
PINS = {
    'party_edition.py':'fa771fc64d2ff66f71a17238305a3c18f037951ab40412fbcc9d4278edfb9a0f',
    'field_edition.py':'b41d51b7540c88719d516337aca9bbbe5c51977673ef6c80bcfae6791c37f495',
    'party_source.mjs':'7eafdfbcc510104d2832a8ab0c1695e5f3081352bee2d0adca3a1a3d9312d152',
    'native_payments.mjs':'69cfa3d9c3b5db7fe57bae8cc7e3f34b4808f094e98a14813219ff92a6d29fc0',
    'spell_day.mjs':'4af26f586d84f56edc1b4cde86d0a9c1aa3d706cdcc3ccf631b9225991f4a4cf',
    'spell_day_policy.mjs':'2246ebc98a0d68ba5a0de35e02921c1235fdda5610bcc9e7559cb755e56bcd0b',
}
# This exercise executes only these three XPHB effects. Unbound spells stay
# in the book AND occupy their real preparation positions.
ROUTES={'Detect Magic','Misty Step','Comprehend Languages'}


def printed(source, course):
    if source['path'].startswith('5etools-src/data/'):
        return party.read_ref(source)
    path,_,expected=prints.PRINTS[course.identity]
    require(source['path']==path and source['sha256']==expected and source['visibility']=='public',
            'foreign or unavailable publication print')
    record,current=course.sources.at(path,source['pointer'])
    require(source==current,'changed publication receipt')
    return record


def _compile_role(row,course,packet,reader):
    proof=rebuild.crosscheck(course,row,reader)
    item=row['selection']
    level=item['level']
    key=item['identity']
    original=row['parent']
    require(item['featAt']==0 and not item['always'] and not item['related'] and
            level in spell_day.LEVELS and original['variant']=='same' and
            original['window']==original['stock']==0 and row['rankingEligible'] is False,
            'not a reviewed opening')
    base=packet['selections'][spell_day.pick('Wizard',level)]
    base_ref=item['classRef']
    require(party.same(base_ref,base['access']['classRef']) and
            party.read_ref(base_ref)==course.classrow and printed(item['subjectRef'],course)==course.subject.obj,
            'base or subclass mismatch')
    spellcasting,=[ref for ref in base['classFeatures'] if ref['name']=='Spellcasting']
    subclass,=[ref for ref in base['classFeatures'] if ref['name']=='Wizard Subclass']
    require(party.same(spellcasting,item['ruleRefs']['Spellcasting']) and
            party.read_ref(subclass)['level']==3,'wrong class acquisition')
    facts=row['profile']
    require(list(facts['slots'])==course.slots[level-1] and facts['short']==course.subject.obj['shortName']
            and facts['stat'][3]==facts['prime'] and facts['level']==level,'wrong wizard profile')
    # No publication action dispatch: publish the original parent coordinate
    # and keep all special abilities separately visible as unaudited effects.
    profile=dict(facts,free=[],arcanum=[],flex=[],readyDI=False,greater=False,
                 lay=False,inspire=0,stored='',taskPermissions={})
    entries=[]
    for name,reference in course.features.items():
        feature=printed(reference,course)
        at=max(3,feature['level'])
        if at<=level:
            entries.append(dict(ref={**reference,'name':name},parentRef=item['subjectRef'],level=at))
    sub=dict(active=True, acquiredAt=3,subjectRef=item['subjectRef'],baseRef=base_ref,
             acquisitionRef=subclass,features=entries,casting=dict(featureRef=spellcasting,ability='int'))
    grants=[]
    bases={}
    rules={}
    unsupported=[]
    for name in item['book']:
        witness=item['spells'][name]
        ref=witness['spellRef']
        require(printed(ref,course)==course.db[name] and course.proof(name)==witness,'changed book spell')
        if name not in ROUTES:
            unsupported.append(dict(reason='not a reviewed relay effect',resource=name,sourceRef=ref))
            continue
        native,=[r for r in packet['index']['spells'] if r['ref']['name']==name]
        require(party.same(native['ref'],ref) and witness['source']=='XPHB' and
                native['level']==witness['rank']==packet['world']['spells'][name]['level'] and
                not packet['world']['spells'][name].get('permissionBooks'),'mismatched transaction print')
        grant_id='book:'+name
        grants.append(dict(id=grant_id,resource=name,acquisition='acquired',route='prepared',
                           sourceRef=spellcasting))
        bases[grant_id]='spellbook'
        rules[grant_id]=dict(basis='spellbook',families=['slot'],ruleRef=spellcasting,
                             printRef=native['ref'])
    require({'book:Detect Magic','book:Comprehend Languages'}<=rules.keys(),
            'no verified printed book routes')
    receipt=digest(row)
    plan=dict(profile=dict(cls='Wizard',level=level,known=item['choices'],releasable=item['choices'],
                           prepCapacity=item['capacity'],longBook=item['book'],shortBook=item['shortBook'],
                           arcanum=[],fullLongPreparation=False),grants=grants,alwaysPrepared=[])
    access=dict(classRef=base_ref,subjectRef=item['subjectRef'],profile_sha256=digest(profile),
                occupancy=dict(rulePreparationLimit=item['capacity'],namedInterchangeable=item['capacity'],
                               unrepresented=0,confirmedVacancies=0),planner=plan,grantBasis=bases,
                prints={n:dict(sourceRef=sp['spellRef']) for n,sp in item['spells'].items()},
                representedSpellbook=item['book'],gaps=unsupported)
    pointer='/selection'
    return dict(identity=key,level=level,window=0,stock=0,variant='same',paid=False,decision=row['decision'],
                family=original['family'],alternative=original['alternative'],familyWeight=row['weight'],
                inputSha256=receipt,sourceId=f'{EDITION}:{receipt}#{pointer}',pointer=pointer,
                projectionSha256=digest(access),producerSha256=sha(Path(__file__).read_bytes()),
                subclass=sub,classFeatures=base['classFeatures'],profile=profile,
                direct=[],rules=rules,bindingGaps=[],access=access,reconstructed=row,check=proof)


def build(work,level):
    work=Path(work).resolve()
    require(not work.is_relative_to(ROOT) and type(level) is int and level in spell_day.LEVELS,
            'external output and a reviewed level required')
    require(all(sha((HERE/k).read_bytes())==v for k,v in PINS.items()), 'unreviewed party or relay')
    work.mkdir(parents=True, exist_ok=True)
    support=[spell_day.pick(s,level) for s in ('Rogue','Wizard','Fighter')]
    parent=field_edition.build(work,support)
    field_edition.verify(parent)
    packet=json.loads((parent/'packet.json').read_bytes())
    roles={}
    reader=SelectionSources(None)
    with rebuild.inputs.full_vocabulary() as modules:
        for identity in prints.PRINTS:
            course=Course(identity,False,modules)
            for row in rebuild.rebuild(course,level):
                item=row['selection']
                if item['featAt']:
                    continue
                pick=f"{identity}:{level}:0:0:{row['parent']['family']}:{row['decision']}"
                require(pick not in roles, 'duplicate course')
                sel=_compile_role(row,course,packet,reader)
                roles[pick]=sel
                for ref in (item['classRef'],item['subjectRef'],*course.features.values()):
                    printed(ref,course)
                    packet['sources'].append(ref)
    require(len(roles)==12, 'incomplete same-shelf decision set')
    packet.update(edition=EDITION,fieldParent=parent.name,selections={**packet['selections'],**roles})
    with tempfile.TemporaryDirectory(dir=work) as temp:
        stage=Path(temp)/'book-relay'
        shutil.copytree(parent,stage)
        (stage/'manifest.json').unlink()
        (stage/'packet.json').write_bytes(encode(packet))
        adv=stage/'adventure'
        host=adv/'party_source.mjs'
        require(sha(host.read_bytes())==FIELD_HOST,'unexpected party host')
        host.write_bytes(once(host.read_bytes(),party.EDITION.encode(),EDITION.encode()))
        tx=adv/'native_payments.mjs'
        require(sha(tx.read_bytes())==PINS[tx.name],'unexpected payment implementation')
        tx.write_bytes(party._subclass_payments(tx.read_bytes(),roles))
        # This scene carries the one proved book. The parent scribing adapter
        # accepts a base character only. No scroll, ink, GP or copy right is
        # introduced for the newly admitted selections.
        runner=(HERE/'spell_day.mjs').read_bytes()
        runner=once(runner,b"if(cls==='Wizard') members[0].scribing=",b"if(subject==='Wizard') members[0].scribing=")
        runner=once(runner,b'  const actual=Object.fromEntries',b"""  if(cls==='Wizard'&&subject!=='Wizard'){
    const access=operator.access();
    need(subject===operator.identity&&a.p.short&&access.level===level,'wrong published Operator');
    api.bindWizardBookCustody({inventory:inv.forActor(C),actor:a,bookId:'own-book',
      contains:n=>access.longBook.includes(n)});
  }
  const actual=Object.fromEntries""")
        for f in ('spell_day_policy.mjs','spell_day_ritual.mjs'):
            write(stage/f,(HERE/f).read_bytes())
        write(stage/'relay.mjs',runner)
        raw=encode(tree(stage))
        write(stage/'manifest.json',raw)
        result=work/sha(raw)
        if not result.exists():
            stage.rename(result)
        field_edition.verify(result)
        field_edition.verify(parent)
    return result,roles


def check_result(r, selection):
    """Read actual paid actions, not an inference from having a selection."""
    measured=reassessment_report.station(r)
    window=r['window']
    starting=r['initial']['access']
    prepared=set(starting['ordinary'])
    book=set(starting['wizardBook'])
    require(len(prepared)==starting['representedCapacity'] and prepared<=book,
            'opening disagrees with book')
    if selection:
        item=selection['reconstructed']['selection']
        require(r['continuity']['selection']==selection['sourceId'] and
                selection['identity']==r['subject']==item['identity'] and
                selection['level']==r['level']==item['level'] and
                starting['wizardBook']==item['book'] and starting['ordinary']==item['choices'] and
                r['initial']['states']['operator']['slots']==list(selection['profile']['slots']),
                'wrong actor or opening')
    require(set(window['prepared'])==(prepared-set(window['dropped']))|set(window['added'])
            and set(window['prepared'])<=book and len(window['prepared'])==len(prepared)
            and not (window['kind']=='short' and len(window['added'])>int(r['level']>=5)),
            'changed preparation without the correct book or allowance')
    casts=[x for x in r['events'] if x['kind']=='cast']
    trip=0
    pools=[list(r['initial']['states']['operator']['slots']),list(window['after']['operator']['slots'])]
    for e in casts:
        n=e['spell']
        require(e['actor']=='operator' and n in ('Misty Step','Detect Magic') and
                e['route']=='slot' and n in book and e['at']-e['paidAt']==6 and
                n in (prepared if e['paidAt']<window['start'] else set(window['prepared'])),
                'unprepared or unbound payment')
        if selection:
            require(json.loads(e['grant'])==['operator',selection['sourceId'],'book:'+n]
                    and party.same(e['printing'],item['spells'][n]['spellRef']),
                    'wrong printed spell or payment owner')
        i=int(e['paidAt']>=window['end'])
        rank=e['rank']
        require((i or e['at']<=window['start']) and e['slotsBefore']==pools[i] and type(rank) is int
                and (2 if n=='Misty Step' else 1)<=rank<=len(pools[i]) and pools[i][rank-1]>0,
                'unavailable rank or overlapping rest')
        pools[i][rank-1]-=1
        require(e['slotsAfter']==pools[i], 'debit differs from payment')
        trip+=int(n=='Misty Step')
    require(trip<=1 and pools[0]==window['before']['operator']['slots'] and
            pools[1]==r['final']['operator']['slots'],'unexplained slot movement')
    after=window['after']['operator']['slots']
    recovered=[i+1 for i,(a,b) in enumerate(zip(pools[0],after,strict=True)) for _ in range(b-a)]
    require(all(b>=a for a,b in zip(pools[0],after,strict=True)) and
            (not recovered if not window['event'] else
             after==r['initial']['states']['operator']['slots'] if window['kind']=='long' else
             all(n<=5 for n in recovered) and sum(recovered)<=(r['level']+1)//2),
            'recovery without a sufficient completed rest')
    return dict(**measured,decision=selection['decision'] if selection else -1,
                sheet=item['sheet'] if selection else 'base',
                invested=item['invest'] if selection else False,
                mistyStepInBook='Misty Step' in book,tripSlots=trip,
                beforeRestSeconds=window['start'],restoredRanks='|'.join(map(str,recovered)),trace=digest(r))


def run(work,level):
    folder,roles=build(work,level)
    picks=[spell_day.pick('Wizard',level),*roles]
    cfg=dict(picks=picks,reader=spell_day.pick('Rogue',level),conditions=spell_day.CONDITIONS,
             evidence=spell_day_rules.evidence())
    rows=json.loads(subprocess.check_output(['node','--v8-pool-size=1',str(folder/'relay.mjs'),str(folder)],
                    cwd=ROOT,input=encode(cfg),env={**os.environ,'UV_THREADPOOL_SIZE':'1'},timeout=360))
    field_edition.verify(folder)
    require([(r['pick'],r['condition']) for r in rows]==[(k,c) for k in picks for c in spell_day.CONDITIONS],
            'missing or duplicated relay receipts')
    initial={}
    table=[]
    for row in rows:
        require(initial.setdefault(row['pick'],row['initial'])==row['initial'],'changed initial state')
        table.append(check_result(row,roles.get(row['pick'])))
    return folder,roles,rows,table


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--level',type=int,required=True)
    args=parser.parse_args()
    folder,roles,rows,table=run(args.work,args.level)
    write(args.work/'receipts.json',encode(rows))
    write(args.work/'relay.csv',reassessment_report.table(table))
    write(args.work/'report.json',encode(dict(edition=EDITION,bundle=folder.name,rankingEligible=False,
          trials=len(table),level=args.level,receipts=digest(rows),table=sha((args.work/'relay.csv').read_bytes()))))
    print(folder.name, len(rows))
