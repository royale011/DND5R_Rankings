"""A complete, explicit initial XPHB invocation journal, separate from old Card intent.

This qualifies acquisition, not effects. Other printings and nested origin-feat
selections remain named coverage gaps rather than being treated as unavailable.
"""
import json
from pathlib import Path
from copy import deepcopy
from .live_pilot import ROOT,encode,sha

EDITION='source-warlock-initial-invocations-v1'
PATH='5etools-src/data/optionalfeatures.json'
CLASS_PATH='5etools-src/data/class/class-warlock.json'
CLASS_FEATURE_SHA='36d5b1454985f96cf6d1a37f3ec67a739afcbf9203331bbc3db2774e2547c874'
PARAMETERIZED={'Agonizing Blast','Repelling Blast','Eldritch Spear'}
CATALOGUE_SHA='7d924964ae1ced83b9f0f27953aad0b12c8cbcc38464bd5cc33c4b68002a6622'
TRUE_STRIKE_SHA='cbc752bf8f15c233d20fbc2568e09b7844621464348a9df69637b0372d5fa92b'

def need(ok,message):
    if not ok:raise ValueError(message)


def _read(path,pointer,name=None):
    raw=(ROOT/path).read_bytes();obj=json.loads(raw)
    for part in pointer.split('/')[1:]:obj=obj[int(part)] if isinstance(obj,list) else obj[part]
    ref=dict(path=path,pointer=pointer,sha256=sha(raw),sourceId=f"XPHB:{path}#{pointer}",visibility='public',name=name or obj['name'])
    return obj,ref


def catalogue():
    raw=json.loads((ROOT/PATH).read_bytes())['optionalfeature'];out=[]
    selected=[dict(index=i,row=r) for i,r in enumerate(raw) if r.get('source')=='XPHB' and 'EI' in r.get('featureType',[])]
    need(sha(encode(selected))==CATALOGUE_SHA,'review changed complete XPHB invocation catalogue')
    for i,r in enumerate(raw):
        if r.get('source')!='XPHB' or 'EI' not in r.get('featureType',[]):continue
        row,ref=_read(PATH,f'/optionalfeature/{i}')
        out.append(dict(uid=row['name']+'|XPHB',row=row,objectSha256=sha(encode(row)),ref=ref,
            choiceBinding='unbound-origin-feat-selection' if row['name']=='Lessons of the First Ones' else 'source-initial-journal',
            executionBound=False))
    return out


def qualify(choice,sel,table,invocations_rule):
    """Called only by the actual party producer, after class cantrip qualification.

    A final cantrip list cannot attest what was known at an earlier level. The
    separate cantripHistory therefore fills the actual table at every level.
    No replacement history is fabricated: this first interface requires none.
    """
    lv=sel['level'];a=sel['access'];p=sel['profile']
    need(sel['identity']=='Warlock' and 3<=lv<=20,'extended initial invocation journal requires XPHB Warlock3–20')
    need(sha(encode(invocations_rule['row']))==CLASS_FEATURE_SHA,'changed XPHB invocation acquisition rule')
    need(type(choice) is dict and set(choice)=={'levels','cantripHistory'},'extended invocation choices require levels and cantripHistory')
    need(type(choice['levels']) is list and len(choice['levels'])==lv and type(choice['cantripHistory']) is list and len(choice['cantripHistory'])==lv,
         'complete chronological initial invocation and cantrip history required')
    final=a.get('classCantrips');packet=sel.get('sourcePacket')
    need(type(final) is list and len(final)==table['rows'][lv-1][1] and packet and
         packet.get('edition')=='adventure-initial-class-cantrips-v1' and
         sorted(x['uid'] for x in packet['journal'])==sorted(n+'|XPHB' for n in final),
         'actual complete class-cantrip producer witness required')
    need(packet['profile']==p and packet['parent']['pick'].split(':')[0]=='Warlock','cantrip parent/profile mismatch')
    options={r['uid']:r for r in catalogue()};refs=[r['ref'] for r in options.values()]
    known=[];seen=set();cantrips=[];journal=[];cantrip_journal=[];spell_cache={}
    def definition(uid):
        if uid not in spell_cache:
            need(type(uid) is str and uid.endswith('|XPHB'),'exact XPHB cantrip UID required')
            name=uid.rsplit('|',1)[0];pr=a['prints'].get(name)
            need(pr and pr['source']=='XPHB' and pr['rank']==0,'unbound actual class cantrip printing')
            row,ref=_read(pr['sourceRef']['path'],pr['sourceRef']['pointer']);need(row['name']==name and row['source']=='XPHB' and row['level']==0,'changed cantrip source')
            spell_cache[uid]=(row,ref)
        return spell_cache[uid]
    for level,(turn,cturn) in enumerate(zip(choice['levels'],choice['cantripHistory']),1):
        for r,label in [(turn,'invocation'),(cturn,'cantrip')]:
            need(type(r) is dict and set(r)=={'level','gained','replaced'} and type(r['level']) is int and r['level']==level and
                 type(r['gained']) is list and r['replaced']==[],f'explicit unreplaced chronological {label} history required')
        prev=0 if level==1 else table['rows'][level-2][1];cap=table['rows'][level-1][1]
        need(len(cturn['gained'])==cap-prev,'wrong initial cantrip gain count')
        for uid in cturn['gained']:
            need(type(uid) is str and uid in {n+'|XPHB' for n in final} and uid not in cantrips,'duplicate or foreign initial cantrip')
            definition(uid);cantrips.append(uid)
        need(len(cantrips)==cap,'cantrip history does not fill actual table')
        cantrip_journal.append(dict(level=level,gained=deepcopy(cturn['gained']),known=cantrips[:]))
        prev=0 if level==1 else table['rows'][level-2][0];cap=table['rows'][level-1][0]
        need(len(turn['gained'])==cap-prev,'wrong initial invocation gain count')
        before=[(x['name'],x.get('cantrip')) for x in known]
        for item in turn['gained']:
            need(type(item) is dict and type(item.get('invocation')) is str and item['invocation'] in options,'invocation printing or choice needs another source binding')
            opt=options[item['invocation']];row,ref=opt['row'],opt['ref'];name=row['name']
            need(opt['choiceBinding']=='source-initial-journal','origin-feat choice and its independent grants require their own source binding')
            parameterized=name in PARAMETERIZED
            need(set(item)==({'invocation','cantrip'} if parameterized else {'invocation'}),'wrong invocation parameters')
            chosen=item.get('cantrip');key=(name,chosen)
            need(key not in seen,'duplicate invocation or repeatable choice')
            prerequisites=row.get('prerequisite',[])
            need(len(prerequisites)<=1,'unbound alternative invocation prerequisites')
            evidence={}
            if prerequisites:
                req=prerequisites[0];need(set(req)<={'level','optionalfeature','spell'},'unbound invocation prerequisite fields')
                if 'level' in req:
                    q=req['level'];need(q['class']['name']=='Warlock' and q['class']['source']=='XPHB' and level>=q['level'],'invocation acquired before required Warlock level')
                if 'optionalfeature' in req:
                    need(all(x.lower() in {k['name'].lower()+'|xphb' for k in known} for x in req['optionalfeature']),
                         'invocation prerequisite was not yet acquired')
                    evidence['invocations']=deepcopy(req['optionalfeature'])
                if 'spell' in req:
                    need(parameterized,'unbound chosen-spell prerequisite')
            if parameterized:
                need(chosen in cantrips,'chosen cantrip was not actually known at invocation acquisition')
                spell,sref=definition(chosen)
                attack=bool(spell.get('spellAttack')) or spell['name']=='True Strike' and sha(encode(spell))==TRUE_STRIKE_SHA
                need(attack if name=='Repelling Blast' else spell.get('damageInflict'),
                     'chosen cantrip does not meet damage/attack-roll prerequisite')
                if name=='Eldritch Spear':
                    ran=spell.get('range',{}).get('distance',{})
                    need(ran.get('type')=='feet' and type(ran.get('amount')) is int and ran['amount']>=10,
                         'Eldritch Spear needs actual printed range of at least ten feet')
                g=[g for g in a['planner']['grants'] if g['resource']==spell['name'] and g['acquisition']=='acquired' and a['grantBasis'][g['id']]=='class-cantrip']
                need(len(g)==1,'no exact actual class-cantrip grant')
                evidence.update(cantripPrint=sref,canonicalClassGrantId=g[0]['id'],classFeatureRef=g[0]['sourceRef'],
                    knownSince=next(x['level'] for x in cantrip_journal if chosen in x['known']))
            seen.add(key);known.append(dict(name=name,sourceRef=ref,usesPositions=1,acquiredAt=level,witnessedAtLevel=lv,
                **({'cantrip':chosen} if parameterized else {}),prerequisiteEvidence=evidence,effectBound=False))
        need(len(known)==cap,'invocation history does not fill actual table')
        journal.append(dict(level=level,before=before,gained=deepcopy(turn['gained']),after=[(x['name'],x.get('cantrip')) for x in known]))
    need(len(cantrips)==len(final) and {u.rsplit('|',1)[0] for u in cantrips}==set(final),'final cantrips differ from source actor')
    need(sum(x['name']=='Pact of the Tome' for x in known)==1,'this source branch must retain its originally witnessed Tome occupation')
    return dict(edition=EDITION,known=known,refs=refs,journal=journal,cantripHistory=cantrip_journal,
        catalogue=[{k:v for k,v in x.items() if k!='row'} for x in options.values()],
        producer=dict(path='strength/adventure/warlock_invocation_choices.py',sha256=sha(Path(__file__).read_bytes()),symbol='qualify'),
        phase='new-initial-build-before-briefing',scope='explicit current XPHB initial acquisition journal; no recovered old replacement history, general effects, historical independent/Tome-cantrip prerequisites, origin-feat nested selections or other printings')
