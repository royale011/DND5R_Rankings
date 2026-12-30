"""Source-addressed, unranked 2A Triboar local execution sibling."""
import argparse
import ast
import json
import os
from pathlib import Path
import shutil
import tempfile

from . import party_battle_edition as party, ritual_edition as ritual, command_rules, giants_riders_rules as riders
from .live_pilot import ROOT, HERE, encode, sha, tree, refresh_runtime_manifests
from .native_edition import once
from .giants_sources import RECORDS as BASE_RECORDS

RECORDS = {**BASE_RECORDS, **riders.RIDER_RECORDS}
CLASSES=('Wizard','Cleric','Warlock','Rogue')
PROFILE={'Cleric':'6318c81ff8d388ba58ea79d6a1e7422e97ff31ee76ab6d6867b6d5dcd3f52f73','Rogue':'e917cfa2b2d6b671e2673566ee3ba4d9c101c9d50771ebe33403a8fe4191946a','Warlock':'c6d9972159b8c7fb51638c3859e1303d5e83c371ea1642006e569d246387061d','Wizard':'7641e653112b0c872ed13b0531eab556c224eb23d185a5833146c71d389b7c7b'}
CHOICES={'Wizard':('Ray of Frost','Mage Hand','Minor Illusion','Prestidigitation'),
         'Cleric':('Sacred Flame','Guidance','Light','Spare the Dying'),
         'Warlock':('Eldritch Blast','Minor Illusion','Mage Hand')}
ALLIES=('Darathra Shendrel','Darz Helgar','Urgala Meltimer','Ghelryn Foehammer')


def sources():
    refs,raw,docs={},{},{}
    for key,(name,pointer,expected) in RECORDS.items():
        path='5etools-src/data/'+name
        if path not in docs:docs[path]=json.loads((ROOT/path).read_bytes())
        row=docs[path]
        for step in pointer.split('/')[1:]:row=row[int(step)] if isinstance(row,list) else row[step]
        if sha(encode(row))!=expected:raise ValueError('unreviewed Triboar source: '+path+'#'+pointer)
        refs[key]=dict(ref=path+'#'+pointer,sha256=expected);raw[key]=row
    models={}
    for name in ('Fire Giant','Orog','Orc','Axe Beak','Magmin','Commoner','Warhorse',*ALLIES):
        r=raw[name];ac=r['ac'][0]
        models[name]=dict(name=name,source=r['source'],sourceRef=refs[name]['ref'],hp=r['hp']['average'],
          ac=ac if isinstance(ac,int) else ac['ac'],size=r['size'][0],speed=r['speed']['walk'],
          strength=r['str'],init=(r['dex']-10)//2,
          save=[int(r.get('save',{}).get(a,(r[a]-10)//2)) for a in ('str','dex','con','int','wis','cha')],
          immune=r.get('immune',[]),resist=['mundane'] if name=='Magmin' else r.get('resist',[]),
          skill=r.get('skill',{}),giantSlayer=name in ('Urgala Meltimer','Ghelryn Foehammer'),
          reaction='parry' if name=='Othovir' else None)
    gear={n:dict(sourceRef=refs[n]['ref'],cp=raw[n]['value'],lb=raw[n]['weight'],ac=raw[n].get('ac'))
      for n in ('Studded Leather Armor','Breastplate','Shield','Rapier','Shortbow','Arrows (20)','Component Pouch','Quiver')}
    spells={n:dict(sourceRef=refs[n]['ref'],level=raw[n]['level'],components=raw[n]['components'],range=raw[n]['range']['distance'].get('amount',5))
      for n in ('Eldritch Blast','Magic Missile','Ray of Frost','Sacred Flame','Healing Word','Spare the Dying','Light')}
    return dict(refs=refs,models=models,gear=gear,spells=spells,command=command_rules.command_source(),
      fragment=dict(weightLb=1000,lengthFeet=11,thicknessInches=2,digActions=10,pullActions=1,sourceRef=refs['fragment']['ref']),
      rod=dict(weightLb=raw['Rod of the Vonindod']['weight'],charges=raw['Rod of the Vonindod']['charges'],sourceRef=refs['Rod of the Vonindod']['ref']))


def qualify(packet,data,picks):
    text=(ROOT/'docs/work-notes/base-class-trial/cards.py').read_text();
    if sha(text.encode())!='421083ac7037dcdd1dcb91a777c2de34bde322981226f25a640647c880ee846f':raise ValueError('changed ability witness')
    module=ast.parse(text)
    stats=ast.literal_eval(next(n.value for n in module.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='STATS' for t in n.targets)))
    if 'STATS[_c]=((8,14,14,10,12,17)' not in text:raise ValueError('changed Warlock ability witness')
    stats['Warlock']=((8,14,14,10,12,17),{4:(5,2)})
    out={}
    for pick in picks:
        s=packet['selections'][pick];p=s['profile'];cls=s['identity'];initial,advances=stats[cls];scores=list(initial)
        for level,indices in advances.items():
            if level<=5:
                for i in indices:scores[i]+=1
        if sha(encode(p))!=PROFILE[cls] or s['level']!=5 or p['stat']!=[(n-10)//2 for n in scores] or p['gear'] or s['stock'] or s['paid']:
            raise ValueError('unbound Triboar source profile '+pick)
        armor=None if cls=='Wizard' else 'Breastplate' if cls=='Cleric' else 'Studded Leather Armor';shield=cls=='Cleric'
        if armor and data['gear'][armor]['ac']+(min(2,p['stat'][1])+2 if shield else p['stat'][1])!=p['ac']:
            raise ValueError('Triboar equipment does not establish profile AC')
        out[pick]=dict(profileRef=s['sourceId'],profileSha256=sha(encode(p)),armor=armor,shield=shield,strength=scores[0],
            strengthWitness=dict(path='docs/work-notes/base-class-trial/cards.py',sha256=sha((ROOT/'docs/work-notes/base-class-trial/cards.py').read_bytes())),
            classRefs=[f['sourceId'] for f in s['classFeatures']],originRefs=[data['refs'][n]['ref'] for n in ('Human','Skilled')],
            bookRef=next((f['sourceId'] for f in s['classFeatures'] if cls=='Wizard' and f['name']=='Spellcasting'),None),
            characterComplete=False,gap='Base-class projection: subclass, complete invocation/growth choices and all effect handlers remain unresolved, not absent.')
    return out


def install(dest,packet):
    adv=dest/'adventure'
    for n in ('giants_geometry.mjs','giants_policy.mjs','giants_riders.mjs','command_effects.mjs'):
        shutil.copyfile(HERE/n,adv/n)
    for n,bind in (('giants.mjs',riders.entry),('giants_turns.mjs',riders.turns)):
        (adv/n).write_bytes(bind((HERE/n).read_bytes()))
    p=dest/packet['combatPath'];b=ritual.port(p.read_bytes())
    # The source NPC follows its PC immediately, including equal initiative
    # values. A controlled mount is an entity but has no extra independent turn.
    b=once(b,b'const e=foes[i];if(first){',b'''const e=foes[i];if(o.sceneInitiative&&e.controlledBy!==undefined){e.order=foes[e.controlledBy].order;continue;}if(first){
        if(o.sceneInitiative&&e.ownerPC!==undefined)e.order=initiatives.get(e.ownerPC);else {''')
    b=riders.initiative(b)
    b=once(b,b"e.order=init+(e.m.init??0)+(e.m.name==='Kas the Betrayer'?dice.die(10):0);",b"e.order=init+(e.m.init??0)+(e.m.name==='Kas the Betrayer'?dice.die(10):0);}")
    b=once(b,b'order.sort((a,b)=>b[1]-a[1]||a[0]-b[0]);',b'''const tie=i=>i<4?i*2:i>=16&&foes[i-16].ownerPC!==undefined?foes[i-16].ownerPC*2+1:32+i;
    order.sort((a,b)=>b[1]-a[1]||tie(a[0])-tie(b[0]));''')
    b=once(b,b'const initial=foes.reduce((n,e)=>n+e.hp,0);',b'const initial=foes.filter(e=>!e.sceneFriendly).reduce((n,e)=>n+e.hp,0);')
    b=once(b,b'const left=foes.filter(e=>e.hp>(o.until??0));const survivors=',b'const left=foes.filter(e=>!e.sceneFriendly&&!e.sceneDeparted&&e.hp>(o.until??0));const survivors=')
    b=once(b,b'killed:foes.length-left.length,denied,safeRounds,turns,hp:foes.reduce((s,e)=>s+e.hp,0),initial,foes',b'killed:foes.filter(e=>!e.sceneFriendly&&e.hp<=0).length,denied,safeRounds,turns,hp:foes.filter(e=>!e.sceneFriendly).reduce((s,e)=>s+e.hp,0),initial,foes')
    p.write_bytes(b)
    p=adv/'native-battle.mjs';heal=os.path.relpath(dest/packet['ownTurns']['healing']['path'],adv).replace(os.sep,'/')
    p.write_bytes(once(p.read_bytes(),b'battleSteps,readyCombat',b'battleSteps,readyCombat,attackRoll')+f'\nexport {{healAmount}} from {json.dumps(heal)};\n'.encode())
    p=adv/'party_battle.mjs';b=once(p.read_bytes(),b'information={},...extra',b'information={},giants=null,...extra')
    b=once(b,b'  const native=nativeDayClock',b'  const npcRegistry=giants&&giantsRegistry(day,roster,giants);\n  const native=nativeDayClock')
    b=once(b,b'#Actor.pay`,operations});',b'#Actor.pay`,operations,npcRegistry});')
    b=once(b,b'check(Array.isArray(spec.names)',b'check((npcRegistry&&spec.npcOperationId!==undefined)||Array.isArray(spec.names)')
    b=once(b,b'bindScene({party,day,session:()=>session})',b'bindScene({party,day,npcRegistry,session:()=>session})')
    b=once(b,b'actors:party.actors.map((m,i)=>({id:m.id,identity:m.identity,zone:members[i].zone,io:m.io})),',b'actors:[...party.actors.map((m,i)=>({id:m.id,identity:m.identity,zone:members[i].zone,io:m.io})),...npcRegistry.actors],')
    b=once(b,b'[armorAdapter(party),...(scene.adapters??[])]',b'[armorAdapter(party),...npcRegistry.adapters,...(scene.adapters??[])]')
    p.write_bytes(b+b"\nimport {giantsRegistry} from './giants_turns.mjs';\n")
    p=adv/'session.mjs';b=once(p.read_bytes(),b'this.#verification.groups.npc.includes(actorId) &&',b"(this.#verification.groups.npc.includes(actorId) || this.#verification.groups.party[q.boundary.index]===actorId && payment?.timing==='native-own-turn') &&")
    p.write_bytes(once(b,b'  nextEvent() {',b'  nextEventAt(){const t=this.#soon();return t===Infinity?null:t;}\n  nextEvent() {'))
    p=adv/'battle_clock.mjs';p.write_bytes(once(p.read_bytes(),b'positions.find(p=>p.id===m.id)?.at===zone',b'(npc?.partyPosition ? npc.partyPosition(m.id,positions) : positions.find(p=>p.id===m.id)?.at===zone)'))
    p=adv/'native_payments.mjs';p.write_bytes(once(p.read_bytes(),b'hp:a.hp,maxHp:a.p.hp,',b'hp:a.hp,maxHp:a.p.hp,prone:!!a.prone,stable:a.stable,successes:a.successes,failures:a.failures,'))


def build(work):
    work=Path(work).resolve();data=sources();picks=[f'{c}:5:0:0:0:0' for c in CLASSES]
    base=party.build(work,picks,cantrip_choices={p:[n+'|XPHB' for n in CHOICES[p.split(':')[0]]] for p in picks if p.split(':')[0] in CHOICES})
    frozen=tree(base);packet=json.loads((base/'packet.json').read_bytes())
    data.update(picks=picks,qualified=qualify(packet,data,picks),allies=list(ALLIES),base=base.name,producer=sha(Path(__file__).read_bytes()))
    card=(ROOT/'docs/work-notes/tier-adventure-days/cards.md').read_bytes();card=card[card.index(b'### 2A'):card.index(b'### 2B')];data['cardSha256']=sha(card)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest=Path(tmp)/'edition';shutil.copytree(base,dest);(dest/'manifest.json').unlink();install(dest,packet)
        (dest/'adventure/giants-binding.json').write_bytes(encode(data));refresh_runtime_manifests(dest)
        manifest=encode(tree(dest));out=work/sha(manifest);(dest/'manifest.json').write_bytes(manifest)
        if tree(base)!=frozen:raise RuntimeError('changed parent edition')
        if not out.exists():dest.rename(out)
        elif tree(out)!=tree(dest):raise RuntimeError('changed addressed Triboar edition')
    return out


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--work',required=True);print(build(p.parse_args().work))
