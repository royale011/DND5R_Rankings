"""Addressed 1E Mountain Door local-route mechanism edition; never a ranked run."""
import argparse
import ast
import json
import os
from pathlib import Path
import shutil
import tempfile

from . import party_battle_edition as party, ritual_edition as ritual
from .live_pilot import ROOT, HERE, encode, sha, tree, refresh_runtime_manifests
from .mountain_sources import RECORDS
from .native_edition import once

PROFILES = {'Cleric': 'a401867a0ed89a432d0a31a1d6d2d2ff2c766280cf59e8cc5ed6c11a90108a1a', 'Rogue': '611933a0f6393f0843f74b93eff22f2df09d0d1c19c786dca1e5c9aae81b6e75', 'Warlock': '75bcdd62240a5b00e2f353d4cb6b81af695e7f3b716172089fec5ed88f07993f', 'Wizard': '4ce435dc237c8df8a30a693f5d007a569d8301ffcda92f9bdbfce0890cf7b0ae'}

CLASSES = ('Wizard', 'Cleric', 'Warlock', 'Rogue')
CHOICES = {'Wizard': ('Ray of Frost', 'Mage Hand', 'Minor Illusion'),
           'Cleric': ('Sacred Flame', 'Guidance', 'Light'),
           'Warlock': ('Eldritch Blast', 'Minor Illusion')}


def sources():
    refs, raw, docs = {}, {}, {}
    for key, (name, pointer, expected) in RECORDS.items():
        path = '5etools-src/data/' + name
        if path not in docs:
            docs[path] = json.loads((ROOT/path).read_bytes())
        row = docs[path]
        for part in pointer.split('/')[1:]:
            row = row[int(part)] if isinstance(row, list) else row[part]
        if sha(encode(row)) != expected:
            raise ValueError(f'unreviewed Mountain Door source: {path}#{pointer}')
        refs[key] = dict(ref=path+'#'+pointer, sha256=expected)
        raw[key] = row
    monsters = {}
    for name in ('Orc', 'Orog', 'Ogre'):
        r = raw[name]
        monsters[name] = dict(name=name, source=r['source'], sourceRef=refs[name]['ref'],
            hp=r['hp']['average'], ac=r['ac'][0]['ac'], speed=r['speed']['walk'],
            init=(r['dex']-10)//2, save=[(r[a]-10)//2 for a in ('str','dex','con','int','wis','cha')],
            passive=r['passive'], immune=[], resist=[], condition=[])
    monsters['Great Ulfe'] = dict(monsters['Ogre'], name='Great Ulfe', source='TftYP', sourceRef=refs['Great Ulfe']['ref'])
    gear = {name: dict(sourceRef=refs[name]['ref'], cp=raw[name]['value'], lb=raw[name]['weight'], ac=raw[name].get('ac'))
            for name in ('Rapier','Shortbow','Arrows (20)','Leather Armor','Breastplate','Shield','Component Pouch','Quiver')}
    spells = {name: dict(sourceRef=refs[name]['ref'], level=raw[name]['level'], components=raw[name]['components'],
                         range=raw[name]['range']['distance'].get('amount',5))
              for name in ('Light','Healing Word','Magic Missile','Sacred Flame','Eldritch Blast','Ray of Frost')}
    return dict(refs=refs, monsters=monsters, gear=gear, spells=spells)


def qualify(packet, data, picks):
    # Exact scores come from the source producer, never from reversing -1.
    path = 'docs/work-notes/base-class-trial/cards.py'
    src = (ROOT/path).read_text()
    tree_ = ast.parse(src)
    stats = ast.literal_eval(next(n.value for n in tree_.body if isinstance(n,ast.Assign) and
                                  any(isinstance(t,ast.Name) and t.id=='STATS' for t in n.targets)))
    for cls in ('Bard','Sorcerer','Warlock'):
        if 'STATS[_c]=((8,14,14,10,12,17)' not in src:
            raise ValueError('unreviewed Warlock ability producer')
        stats[cls] = ((8,14,14,10,12,17),{})
    qualified = {}
    for pick in picks:
        s = packet['selections'][pick]
        p, cls = s['profile'], s['identity']
        if sha(encode(p)) != PROFILES[cls] or s['level'] != 3 or p['stat'] != [(v-10)//2 for v in stats[cls][0]] or p['gear'] or s['paid'] or s['stock']:
            raise ValueError('unbound level-3 Mountain Door profile '+pick)
        armor = 'Breastplate' if cls=='Cleric' else 'Leather Armor' if cls in ('Rogue','Warlock') else None
        if armor and p['ac'] != data['gear'][armor]['ac'] + (min(2,p['stat'][1])+2 if cls=='Cleric' else p['stat'][1]):
            raise ValueError('loan does not establish actual AC')
        qualified[pick] = dict(profileRef=s['sourceId'], profileSha256=sha(encode(p)), armor=armor, shield=cls=='Cleric',
            strength=stats[cls][0][0], strengthWitness=dict(path=path,sha256=sha((ROOT/path).read_bytes()),object='STATS'),
            classRefs=[f['sourceId'] for f in s['classFeatures']],
            bookRef=next((f['sourceId'] for f in s['classFeatures'] if cls=='Wizard' and f['name']=='Spellcasting'),None),
            originRefs=[data['refs'][k]['ref'] for k in ('Human','Skilled')],
            gap='Base-class projection only: unresolved subclass/origin/invocation choices remain coverage gaps; this is not a complete level-3 character census.')
    return qualified


def install(dest, packet):
    adv = dest/'adventure'
    for name in ('mountain.mjs','mountain_turns.mjs','mountain_policy.mjs'):
        shutil.copyfile(HERE/name,adv/name)
    p = dest/packet['combatPath']
    p.write_bytes(ritual.port(p.read_bytes()))
    p = adv/'native-battle.mjs'
    heal = os.path.relpath(dest/packet['ownTurns']['healing']['path'],adv).replace(os.sep,'/')
    p.write_bytes(once(p.read_bytes(),b'battleSteps,readyCombat',b'battleSteps,readyCombat,attackRoll')+
                  f'\nexport {{healAmount}} from {json.dumps(heal)};\n'.encode())
    # Same existing native clock, Actor IO, and Session. Only this new addressed
    # sibling receives registry wiring; shared source files remain untouched.
    p = adv/'party_battle.mjs'
    b = once(p.read_bytes(),b'information={},...extra',b'information={},mountain=null,...extra')
    b = once(b,b'  const native=nativeDayClock',b'  const npcRegistry=mountain&&mountainRegistry(day,roster,mountain);\n  const native=nativeDayClock')
    b = once(b,b'#Actor.pay`,operations});',b'#Actor.pay`,operations,npcRegistry});')
    b = once(b,b'check(Array.isArray(spec.names)',b'check((npcRegistry&&spec.npcOperationId!==undefined)||Array.isArray(spec.names)')
    b = once(b,b'bindScene({party,day,session:()=>session})',b'bindScene({party,day,npcRegistry,session:()=>session})')
    b = once(b,b'actors:party.actors.map((m,i)=>({id:m.id,identity:m.identity,zone:members[i].zone,io:m.io})),',
        b'actors:[...party.actors.map((m,i)=>({id:m.id,identity:m.identity,zone:members[i].zone,io:m.io})),...npcRegistry.actors],')
    b = once(b,b'[armorAdapter(party),...(scene.adapters??[])]',b'[armorAdapter(party),...npcRegistry.adapters,...(scene.adapters??[])]')
    p.write_bytes(b+b"\nimport {mountainRegistry} from './mountain_turns.mjs';\n")
    p = adv/'session.mjs'
    p.write_bytes(once(p.read_bytes(),b'this.#verification.groups.npc.includes(actorId) &&',
        b"(this.#verification.groups.npc.includes(actorId) || this.#verification.groups.party[q.boundary.index]===actorId && payment?.timing==='native-own-turn') &&"))
    p.write_bytes(once(p.read_bytes(), b'  nextEvent() {', b'  nextEventAt(){const t=this.#soon();return t===Infinity?null:t;}\n  nextEvent() {'))
    p = adv/'battle_clock.mjs'
    p.write_bytes(once(p.read_bytes(),b'positions.find(p=>p.id===m.id)?.at===zone',
        b'(npc?.partyPosition ? npc.partyPosition(m.id,positions) : positions.find(p=>p.id===m.id)?.at===zone)'))
    p = adv/'native_payments.mjs'
    p.write_bytes(once(p.read_bytes(),b'hp:a.hp,maxHp:a.p.hp,',b'hp:a.hp,maxHp:a.p.hp,prone:!!a.prone,stable:a.stable,successes:a.successes,failures:a.failures,'))


def build(work):
    work = Path(work).resolve()
    data = sources()
    picks = [f'{cls}:3:0:0:0:0' for cls in CLASSES]
    base = party.build(work,picks,cantrip_choices={p:[n+'|XPHB' for n in CHOICES[p.split(':')[0]]]
                       for p in picks if p.split(':')[0] in CHOICES})
    frozen = tree(base)
    packet = json.loads((base/'packet.json').read_bytes())
    card = (ROOT/'docs/work-notes/tier-adventure-days/cards.md').read_bytes()
    card = card[card.index(b'### 1E'):card.index(b'### 2A')]
    if sha(card) != '09a4a1e2890627aff6001f51827c0a0cf5904ee25219a8e0a6bcc1c69361f153':
        raise ValueError('unreviewed Mountain Door contract')
    data.update(picks=picks,qualified=qualify(packet,data,picks),base=base.name,cardSha256=sha(card),
                producer=sha(Path(__file__).read_bytes()),sourceCatalog=sha((HERE/'mountain_sources.py').read_bytes()))
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest=Path(tmp)/'edition'
        shutil.copytree(base,dest);(dest/'manifest.json').unlink()
        install(dest,packet)
        (dest/'adventure/mountain-binding.json').write_bytes(encode(data))
        refresh_runtime_manifests(dest)
        manifest=encode(tree(dest));out=work/sha(manifest)
        (dest/'manifest.json').write_bytes(manifest)
        if tree(base)!=frozen:
            raise RuntimeError('changed parent edition')
        if not out.exists(): dest.rename(out)
        elif tree(out)!=tree(dest): raise RuntimeError('changed addressed Mountain Door edition')
    return out


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--work',required=True)
    print(build(p.parse_args().work))
