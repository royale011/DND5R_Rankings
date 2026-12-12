"""Source-qualified early Pact of the Tome, separate from the legacy projection.

Default witnesses establish the invocation for represented L1/L2 base Warlocks.
An explicit separate initial journal can qualify levels3–20 through the reviewed
source choice module. Neither branch invents a past book conjuration or recovers
unrecorded historical choices. Real rest/custody creates executable authorization.
"""
from __future__ import annotations
import json
from pathlib import Path

from strength.function.core import packed
from .live_pilot import ROOT, encode, sha

EDITION = 'source-pact-tome-v1'
RULES = {
    'tome': ('5etools-src/data/optionalfeatures.json','/optionalfeature/153','57796668379ef3b62601e845ffa6fd85468a504e01a2af612c3d1c556a1d90c3'),
    'invocations': ('5etools-src/data/class/class-warlock.json','/classFeature/19','36d5b1454985f96cf6d1a37f3ec67a739afcbf9203331bbc3db2774e2547c874'),
    'pactMagic': ('5etools-src/data/class/class-warlock.json','/classFeature/20','84224b3efbc94e1060cc137dff7032a26d15a6b6ef646eba916800ab3b686f7e'),
    'agonizing': ('5etools-src/data/optionalfeatures.json','/optionalfeature/1','19a82324c70e848264c71f8591b877bad8b35aafaa92c6e980332c6260eb48e0'),
    'repelling': ('5etools-src/data/optionalfeatures.json','/optionalfeature/176','67d295f16f41a2c4a0ce305d47a55a21bef684fa7239ecfbbc7c86cec9b9ade2'),
    'shortRest': ('5etools-src/data/variantrules.json','/variantrule/195','3d5bd4a9cef1c5f5969b0678efc54ee84ec456d4865da3eb2b0a764ea4a824cd'),
    'longRest': ('5etools-src/data/variantrules.json','/variantrule/147','8e4401307279c9fdaa94916ce964a32b34a8b4008edcd7ea3f6ac96fb2a85052'),
    'dead': ('5etools-src/data/variantrules.json','/variantrule/50','3fe028e0e0cabd3e5369a355a782b5626be291a462eaba1f4035769a21320a73'),
    'focus': ('5etools-src/data/variantrules.json','/variantrule/210','f0137b1df34992dac3ae6dac44ffc90c2ee12b759b745a954dc2a0c44c2d2696'),
    'verbal': ('5etools-src/data/book/book-xphb.json','/bookData/0/data/7/entries/3/entries/6/entries/2','0d5f1d582b36513eb12e9df7f914f695ff3de0b30f612098ea178e5c0bffa1e5'),
    'somatic': ('5etools-src/data/book/book-xphb.json','/bookData/0/data/7/entries/3/entries/6/entries/3','35d2330edaa0398cd570d110a9a1a9938cdfa1b33b3295443f75a215dda3ba74'),
    'material': ('5etools-src/data/book/book-xphb.json','/bookData/0/data/7/entries/3/entries/6/entries/4','1ce195840096fe395aa5ac6d68897eb3035522b19c40f11a3b9c394329aecebd'),
}
GENERATORS = {
    'docs/work-notes/base-class-trial/cards.py': '421083ac7037dcdd1dcb91a777c2de34bde322981226f25a640647c880ee846f',
    'docs/work-notes/functional-pilot/recon_cards.py': '3a9bd266a27ebe14ecbdf9ead70a8d0996b4505668ee7314d1bd81f5cfe70a73',
    'docs/work-notes/functional-pilot/recon.py': 'b56c788c1938b501c11087a5c5167a33c884a70fa3ea21f6b041a2274b8645ff',
}


def _read(path, pointer, name=None):
    data=(ROOT/path).read_bytes();row=json.loads(data)
    for part in pointer.split('/')[1:]:
        part=part.replace('~1','/').replace('~0','~')
        row=row[int(part)] if isinstance(row,list) else row[part]
    name=name or row['name']
    ref=dict(path=path,pointer=pointer,sha256=sha(data),sourceId=f'XPHB:{path}#{pointer}',visibility='public',name=name)
    return row,ref


def rules():
    out={}
    for key,(path,pointer,digest) in RULES.items():
        row,ref=_read(path,pointer)
        if sha(encode(row))!=digest:raise ValueError('unreviewed Pact of the Tome rule: '+key)
        out[key]=dict(row=row,rowSha256=digest,ref=ref)
    return out


def _initial_invocations(choice,sel,rule,table):
    """Optional new initial build branch; never claim it was the old history.

    Only the three already-reviewed invocations are represented here. Missing
    choices remain unresolved in the default record; they are not empty slots.
    """
    if not isinstance(choice,dict) or set(choice)!={'levels'} or not isinstance(choice['levels'],list) or len(choice['levels'])!=sel['level']:
        raise ValueError('complete initial invocation levels required for this exact pick')
    known=[];seen=set();spells={}
    class_cantrips=sel['access'].get('classCantrips')
    if not isinstance(class_cantrips,list) or len(class_cantrips)!=table['rows'][sel['level']-1][1]:
        raise ValueError('initial invocation prerequisites need complete source class cantrip choices')
    for level,event in enumerate(choice['levels'],1):
        if not isinstance(event,dict) or set(event)!={'level','gained','replaced'} or event['level']!=level or event['replaced']!=[]:
            raise ValueError('only explicitly unreplaced initial Tome growth is bound')
        gained=event['gained'];previous=0 if level==1 else table['rows'][level-2][0]
        if not isinstance(gained,list) or len(gained)!=table['rows'][level-1][0]-previous:
            raise ValueError('invocation choices do not fill the actual gained positions')
        for item in gained:
            if not isinstance(item,dict) or item.get('invocation') not in {'Pact of the Tome|XPHB','Agonizing Blast|XPHB','Repelling Blast|XPHB'}:
                raise ValueError('invocation choice needs another source binding')
            name=item['invocation'].split('|')[0];cantrip=item.get('cantrip');prerequisite={}
            if name=='Pact of the Tome':
                if set(item)!={'invocation'} or any(k[0]==name for k in seen):raise ValueError('Tome is not repeatable')
                key=(name,None);ref=rule['tome']['ref']
            else:
                if level<2 or set(item)!={'invocation','cantrip'} or cantrip not in {n+'|XPHB' for n in class_cantrips}:
                    raise ValueError('unmet or unbound initial invocation prerequisite')
                n=cantrip.split('|')[0]
                if n not in spells:
                    rows=json.loads((ROOT/'5etools-src/data/spells/spells-xphb.json').read_bytes())['spell']
                    spells[n]=next(r for r in rows if (r['name'],r['source'])==(n,'XPHB'))
                spell=spells[n]
                if spell['level']!=0 or not spell.get('damageInflict') or name=='Repelling Blast' and not spell.get('spellAttack'):
                    raise ValueError('cantrip does not meet the invocation damage/attack prerequisite')
                key=(name,cantrip);ref=rule['agonizing' if name=='Agonizing Blast' else 'repelling']['ref']
                if key in seen:raise ValueError('repeatable invocation must choose a different eligible cantrip')
                own=[g for g in sel['access']['planner']['grants'] if g['resource']==n and g['acquisition']=='acquired' and
                     sel['access']['grantBasis'][g['id']]=='class-cantrip']
                if len(own)!=1:raise ValueError('unbound independent class cantrip prerequisite')
                prerequisite=dict(prerequisiteEvidence=dict(cantripPrint=sel['access']['prints'][n]['sourceRef'],
                    canonicalClassGrantId=own[0]['id'],classFeatureRef=own[0]['sourceRef'],requiredWarlockLevel=2))
            seen.add(key);known.append(dict(name=name,sourceRef=ref,usesPositions=1,acquiredAt=level,
                                           witnessedAtLevel=sel['level'],**({'cantrip':cantrip} if cantrip else {}),**prerequisite))
    if sum(k['name']=='Pact of the Tome' for k in known)!=1:raise ValueError('initial branch must retain the witnessed Tome selection')
    return known


def qualify(pick,sel,spells,world,producers,initial_choices=None):
    """Append a separate executable lane, never rewrite the paid source profile."""
    extended=sel['identity']=='Warlock' and 3<=sel['level']<=20 and initial_choices is not None
    if sel['identity']!='Warlock' or sel['level'] not in (1,2) and not extended:
        if initial_choices is not None:raise ValueError('unreviewed initial invocation choice scope')
        return []
    a=sel['access'];legacy=[g for g in a['planner']['grants'] if a['grantBasis'][g['id']]=='pact-book']
    if {g['resource'] for g in legacy}!={'Detect Magic','Find Familiar'} or any(g['acquisition']!='acquired' for g in legacy):
        if initial_choices is not None:raise ValueError('missing original Tome generation witness')
        return [] # Missing ownership witness is not an empty invocation slot.
    evidence=[];live={r['path']:r['sha256'] for r in producers}
    for path,digest in GENERATORS.items():
        if sha((ROOT/path).read_bytes())!=digest:raise ValueError('changed Tome generation witness: '+path)
        if path.endswith(('cards.py','recon_cards.py')) and live.get(path)!=digest:
            raise ValueError('Tome witness is not an actual selected producer: '+path)
        evidence.append(dict(path=path,sha256=digest,role='output-intent' if path.endswith('/recon.py') else 'actual-selected-producer'))
    rule=rules();base,base_ref=_read(a['classRef']['path'],a['classRef']['pointer'])
    if (base['name'],base['source'])!=('Warlock','XPHB') or rule['tome']['row'].get('prerequisite'):
        raise ValueError('unreviewed Tome acquisition prerequisite')
    groups=[(i,g) for i,g in enumerate(base['classTableGroups']) if g['colLabels'][0].startswith('{@filter Invocations|')]
    if len(groups)!=1 or [r[0] for r in groups[0][1]['rows'][:2]]!=[1,3]:raise ValueError('changed invocation capacities')
    gi,table=groups[0];level=sel['level'];capacity=table['rows'][level-1][0]
    capacity_ref=_read(base_ref['path'],f"{base_ref['pointer']}/classTableGroups/{gi}/rows/{level-1}/0",'Invocations capacity')[1]
    feature=rule['tome']['ref'];grants=[];options=[];refs=[v['ref'] for v in rule.values()]+[capacity_ref]
    initial_evidence=None
    if extended:
        from .warlock_invocation_choices import qualify as qualify_initial
        initial_evidence=qualify_initial(initial_choices,sel,table,rule['invocations'])
        refs.extend(initial_evidence['refs'])
    known=initial_evidence['known'] if extended else _initial_invocations(initial_choices,sel,rule,table) if initial_choices is not None else [dict(name='Pact of the Tome',sourceRef=feature,
        usesPositions=1,witnessedAtLevel=level,acquiredAt=1 if level==1 else None)]
    record=dict(exactPick=pick,parentSourceId=sel['sourceId'],parentProfileSha256=sha(encode(sel['profile'])),
                kind='explicit-new-initial-choices' if initial_choices is not None else 'recovered-current-generation-witness',choices=initial_choices)
    if initial_evidence:record['sourceChoiceEvidence']={k:v for k,v in initial_evidence.items() if k!='refs'}
    record_id=EDITION+':'+sha(encode(record))+'#/invocations'
    membership_path='5etools-src/data/spells/sources.json'
    memberships=json.loads((ROOT/membership_path).read_bytes())['XPHB']
    unsupported=[]
    for entry in spells:
        n,rank=entry['ref']['name'],entry['level']
        if not(rank==0 or rank==1 and entry.get('meta',{}).get('ritual')):continue
        if not memberships.get(n,{}).get('class'):continue
        definition=world['spells'].get(n)
        if not definition or definition['level']!=rank or definition.get('source')!='XPHB' or definition.get('permissionBooks'):
            unsupported.append(dict(resource=n,reason='eligible printing lacks a reviewed native definition'));continue
        ptr='/XPHB/'+n.replace('~','~0').replace('/','~1')+'/class'
        membership_ref=_read(membership_path,ptr,n+' class-list membership')[1]
        gid=packed(['pact-tome','prepared',n+'|XPHB'])
        grants.append(dict(id=gid,resource=n,route='prepared',acquisition='eligible',sourceRef=feature))
        sel['rules'][gid]=dict(basis='pact-tome',families=['cantrip'] if rank==0 else ['slot','ritual'],ruleRef=feature,printRef=entry['ref'])
        options.append(dict(uid=n+'|XPHB',resource=n,level=rank,ritual=bool(entry.get('meta',{}).get('ritual')),
                            grantId=gid,printRef=entry['ref'],membershipRef=membership_ref))
        refs.append(membership_ref)
    if not {'Guidance|XPHB','Find Familiar|XPHB','Detect Magic|XPHB'} <= {o['uid'] for o in options}:
        raise ValueError('missing source-witnessed Tome options')
    sel['tome']=dict(edition=EDITION,featureRef=feature,rules=rule,grants=grants,options=options,
        selection=dict(exactPick=pick,sourceId=sel['sourceId'],inputSha256=sel['inputSha256'],
                       paidSelections=a['selectedBuild']['selected'],learnedSlots=a['learnedSlots'],
                       classCantrips=a.get('classCantrips'),classCantripCapacity=table['rows'][level-1][1],profileSha256=sha(encode(sel['profile'])),
                       originalProjectionSha256=sha(encode(a))),
        invocations=dict(capacity=capacity,capacityRef=capacity_ref,known=known,record=record,recordId=record_id,
            unresolvedPositions=capacity-len(known),status='complete-current-slots' if len(known)==capacity else 'partial-current-slots',
            progression=[dict(level=l,capacity=table['rows'][l-1][0]) for l in range(1,level+1)],
            replacements='explicit-initial-journal-no-replacements' if initial_choices is not None else 'none-before-level-1' if level==1 else 'history-unresolved; no replacement or missing selection inferred'),
        generatorEvidence=evidence,historicalBookIntent=dict(cantrips=['Guidance|XPHB'],unresolvedCantripPositions=2,
            rituals=['Find Familiar|XPHB','Detect Magic|XPHB'],creation='unproved',activeBook=False),
        originalPactProjection=legacy,unsupported=unsupported,
        scope='Tome acquisition, real rest creation, custody/preparation and native transactions only; XPHB spell pool. Other printings/effects and unrecorded invocations remain gaps.',
        producerSha256=sha(Path(__file__).read_bytes()))
    return refs
