"""Addressed PaBTSO road/H6 sibling; never edits the verified party battle parent."""
import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import shutil
import tempfile

from . import fungi_edition as fungi, party_battle_edition as party, ritual_edition as ritual
from .live_pilot import HERE, ROOT, encode, sha
from .native_edition import once, refresh_runtime_manifests, tree

ADVENTURE = 'adventure/adventure-pabtso.json'
CH1 = '/adventureData/0/data/1/entries/'
PHB = 'book/book-xphb.json'
RECORDS = {
    'road': (ADVENTURE, CH1+'6/entries/4', 'b79f240c8df5db15627c3350c627d9f2f76f6e0ef01d8d0c58c6545eb2aa12d2'),
    'trail': (ADVENTURE, CH1+'6/entries/6', '7413cf9120d9392d4eb9bed03ccf0c25297c500c89e664e9aab809a9da3d8f88'),
    'h6': (ADVENTURE, CH1+'7/entries/4/entries/7', '1d59acb41cafff6ee7aa9b2deeac9d41c6a343f5643fd3c8127c324d92820604'),
    'h8': (ADVENTURE, CH1+'7/entries/4/entries/9', '5224b94b805e9014b6eb2f8ed17002950e7012b4a694a491b4e456db67d957db'),
    'Goblin': ('bestiary/bestiary-mm.json', '/monster/196', 'e45b3a67913119f3def784166eaac8059eec00f18b52a1c1d1c36217c34ec003'),
    'Goblin Boss': ('bestiary/bestiary-mm.json', '/monster/197', '8b7abcbb9cf65968bc83d5a7d3ceff6f8decd5b3da5e7557d8b454dd92ae6c35'),
    'Draft Horse': ('bestiary/bestiary-mm.json', '/monster/110', '29e560fada1948533cd933cc45b60a6b68340b9c2b7f740b9181a2f2f01d8fbe'),
    'Commoner': ('bestiary/bestiary-mm.json', '/monster/86', 'e4e875a5bb8ce4a55b9ecf24a58513041846c1dd2cb9e4e6fc7dd74dc3486a96'),
    'guide': ('bestiary/bestiary-pabtso.json', '/monster/51', '4f4e1ff91770b3ccf284588baf17ca022035f69c343a4c5b44e43779c1ff7b47'),
    'wagon': ('items.json', '/item/2478', 'fb6ace4119797dcd12061bab65876bea649b8a0c8022b229d47e7c5c67c8c3f8'),
    'capacity': ('variantrules.json', '/variantrule/24', 'd3ebf266863b9e2375076c3823b68c07acc589a024d41d1e9461db25840ab0f6'),
    'short rest': ('variantrules.json', '/variantrule/195', '3d5bd4a9cef1c5f5969b0678efc54ee84ec456d4865da3eb2b0a764ea4a824cd'),
    'pace': (PHB, '/bookData/0/data/1/entries/15/entries/6/entries/3', 'f22bdb03fc45241d07ef72bede98a835500222b9924329437d6ff12a72f1acef'),
    'draw': (PHB, '/bookData/0/data/6/entries/7', '094a34c8d3636d7c70be0aa5a23631415003619b14272e40c814e5dd0fde5a40'),
    'surprise': (PHB, '/bookData/0/data/1/entries/16/entries/2/entries/2/entries/1', '7affc937273b468f18c04e977c119843d3a224ed685cd948fde7c1ae8d495009'),
    'life': (PHB, '/bookData/0/data/1/entries/17/entries/9', 'cb728a1d79a4f986d12c2954d16ded420c421f558e6f3056a1b2257d0d210dcf'),
}
RECORDS.update({'Healing Word': ('spells/spells-xphb.json',
                  '/spell/180',
                  '741ab26ef073d5ff4c029f5ecf6797ae9735fa5a784dc81e7786358799b9c6c7'),
 'Magic Missile': ('spells/spells-xphb.json',
                   '/spell/220',
                   '19c86b31f5a77b3bc93232c82e4f4df9377ce76b4247654be2f4618c0fc5c81d'),
 'Sacred Flame': ('spells/spells-xphb.json',
                  '/spell/293',
                  'f8cb78506a3f35a107dbeae411962e67ba776dad1dc9ca5cc3e33590f5c88fae'),
 'Eldritch Blast': ('spells/spells-xphb.json',
                    '/spell/117',
                    'e5f9e7e9d2873c06caebc5d6de2bd7ed5cfaa5468a4b792f7de9b72fae0005bc'),
 'Ray of Frost': ('spells/spells-xphb.json',
                  '/spell/283',
                  'e4b8a075db14d2e94cda12c64cc0ddae4c540776a4890ff031470444416ab653'),
 'Shortbow': ('items-base.json',
              '/baseitem/177',
              'b24452deecf7c5a3da9d44e1fc16a4e6f76f749ee33ded7861871ecb3496dd4b'),
 'Rapier': ('items-base.json',
            '/baseitem/157',
            '1c0b1d5488a37ddfd620c51b0f6d8105fc1d7e35d8a52a80d40736f00970212a'),
 'Arrows (20)': ('items-base.json',
                 '/baseitem/7',
                 'f6cc8fa608fd86b395a82e44239d6404db41786297f39879c54155984c830857'),
 'Chain Shirt': ('items-base.json',
                 '/baseitem/36',
                 'c5a34860d5c0d54e0b5a5656e49645d52aace50b36feafdb4a119182dac0e594'),
 'Breastplate': ('items-base.json',
                 '/baseitem/24',
                 'ea022bbf290f58b7fa2e7318af40fd1edb5cd56b18a7378e6e0479577596c9ee'),
 'Leather Armor': ('items-base.json',
                   '/baseitem/106',
                   '1a72047d2c9becd5358cb0422edc5f887f6a0bcf0a67248b1fa03ba4c7c67ebd'),
 'Shield': ('items-base.json',
             '/baseitem/175',
             '06f3c5a68434728fca40671cdace8b18504d40df97c94b6d466eb7f17e9cf0df'),
 'Component Pouch': ('items.json',
                     '/item/507',
                     '9c6d8c73774f1376306e00bcc29c622306fafc0eb18dc7f1c362b8ffc0cd10e3'),
 'sneak': ('class/class-rogue.json',
           '/classFeature/24',
           '409139985f008cc1dfc0ad9dbc8f567eb6b473742085035e8906313f54f33ff7'),
 'Human': ('races.json', '/race/94', '9b724811a4e86fcdc49c0ca430a612feae1bd07cd1633bc946237b041644c2c5'),
 'Skilled': ('feats.json', '/feat/260', 'fc18290c7b89d02d0d48c33347d5c18a4fdd184dcdd020f691b64b7e4010e52a'),
 'hit points': ('variantrules.json',
                '/variantrule/127',
                '972f129895ae4f5acf82e043872164d875bb14fddab5dafcf5f99f13c5aaf165'),
 'temporary hp': ('variantrules.json',
                 '/variantrule/221',
                 '55cf642e4a5abd0a34b240e3ef7bea23e92a66ee9af64102ff6b1c7285bd40de'),
 'death save': ('variantrules.json',
                '/variantrule/51',
                '96ad215af82efc0897e5126ee5fa0929955979e5156a266ade6438ccbb76cc55'),
 'unconscious': ('conditionsdiseases.json',
                 '/condition/29',
                 'd5febdfa354deb3154ba093c08e6d7e8d842a1ffec88f7a4a27538764b897741'),
 'utilize': ('actions.json',
             '/action/46',
             'a4d0209a477e9044bc3687badd5af090f100ab754eafb14d2a7cdcbec7962bbe'),
 'driving': ('adventure/adventure-pabtso.json',
             '/adventureData/0/data/1/entries/6/entries/3',
             'cc8692fa3689229c5b6999ff88a520e9a7dfa4ee3ff5446fd49a333643bc7df1'),
 'features': ('adventure/adventure-pabtso.json',
              '/adventureData/0/data/1/entries/7/entries/3',
              '52c4550f67db32410f54f676f486cffc0426e34b810a6c701f3b46b818733941'),
 'Light': ('spells/spells-xphb.json',
           '/spell/209',
           'c1afdc9f41c18e55e1d2b739bf0ce7427cc22d69012f89bbb5df7bd04c5d7060'),
 "Healer's Kit": ('items.json',
                  '/item/1015',
                  '489345f0187531259561a1f09b66dad03a4bf2b998dd40785bc914c311d28d5b'),
 'horse price': ('items.json',
                 '/item/646',
                 '7c7cbc4e9d8175340fa0add1b6c1c94409545e9c8f31a681a6de89beb6808191'),
 'Dash': ('actions.json', '/action/6', '321afcc200fc43d7d384dd2ee23279f2219f86f762988cfa129e0732c6696afc'),
 'Disengage': ('actions.json', '/action/9', 'db2cdea57bc1a1dddc7d87db4446222005754240dabce07d696dded9b4a0e589'),
 'Help': ('actions.json', '/action/21', 'de4ece3fff7adf4f0b08a4ee6f16168d3c563c1344c17e76ca622567e82e5c88'),
 'Prone': ('conditionsdiseases.json',
           '/condition/23',
           '0a991aba5476f5d5cea8df2d924673346311a9492a7d92cb981d9e25eff68137')})
RECORDS['hirelings'] = (PHB, '/bookData/0/data/6/entries/8/entries/5', 'bb2eb88fdc0d0d830ac499d74d8fb4f7efaacc7c4c3152ea8468f66d80be0711')

RECORDS['turn'] = (PHB, '/bookData/0/data/1/entries/16/entries/2/entries/3', '6a1b6865160ad0a0cc00a4dfd506353b03ec046347c255f44a1ced8610406040')
RECORDS['Cure Wounds'] = ('spells/spells-xphb.json', '/spell/86', 'd4a7307827bbabaa9a876010c59b0e07647a60c170dce2fadf7ba94ea15752ba')


def sources():
    refs, raw, docs = {}, {}, {}
    for key, (path, pointer, digest) in RECORDS.items():
        path = '5etools-src/data/'+path
        if path not in docs:
            docs[path] = json.loads((ROOT/path).read_bytes())
        row = docs[path]
        for step in pointer.split('/')[1:]:
            row = row[int(step)] if isinstance(row, list) else row[step]
        if sha(encode(row)) != digest:
            raise ValueError(f'unreviewed 1A source: {path}#{pointer}')
        refs[key] = dict(ref=path+'#'+pointer, sha256=digest)
        raw[key] = row
    assert [raw[k]['id'] for k in ('road', 'trail', 'h6', 'h8')] == ['029', '02e', '04f', '057']
    monsters = {}
    for k in ('Goblin', 'Goblin Boss', 'Draft Horse', 'Commoner', 'guide'):
        m = raw[k]
        ac = m['ac'][0]
        monsters[k] = dict(name=m['name'], source=m['source'], hp=m['hp']['average'],
                           ac=10 if k == 'guide' else ac if isinstance(ac, int) else ac['ac'],
                           init=(m['dex']-10)//2, speed=m['speed']['walk'], strength=m['str'], size=m['size'][0],
                           dex=(m['dex']-10)//2, sourceRef=refs[k]['ref'], type=m['type']['type'] if isinstance(m['type'], dict) else m['type'],
                           cr=float(Fraction(m['cr'])),
                           save=[int(m.get('save', {}).get(a, (m[a]-10)//2)) for a in ('str','dex','con','int','wis','cha')])
    gear = {k: dict(sourceRef=refs[k]['ref'], cp=v['value'], lb=v.get('weight', 0), ac=v.get('ac'))
            for k, v in raw.items() if 'value' in v}
    return dict(refs=refs, monsters=monsters, gear=gear, wagon=gear['wagon'])


def install(dest, packet):
    adv = dest/'adventure'
    for name in ('ambush.mjs', 'ambush_turns.mjs', 'ambush_policy.mjs', 'ambush_transport.mjs',
                 'objectives.mjs', 'card_contracts.mjs'):
        shutil.copyfile(HERE/name, adv/name)
    path = adv/'ambush_turns.mjs'
    b = once(path.read_bytes(), b'sourceStatus,lightUntil,policy,held,position}',
             b'sourceStatus,lightUntil,policy,held,position,bearers}')
    b = once(b, b"'horse1','horse2'].map(id=>{", b"'horse1','horse2'].filter(id=>bearers!==false||!id.startsWith('bearer')).map(id=>{")
    b = once(b, b'    return {id,m,...fullHealth(m.hp),p:{hp:m.hp,cls:',
             b"    const injured=bearers==='injured'&&id==='bearer2';\n"
             b'    return {id,m,...fullHealth(injured?1:m.hp),incapacitated:injured,p:{hp:m.hp,cls:')
    path.write_bytes(once(b, b"'tests/adventure_ambush_healing.mjs'];",
                          b"'tests/adventure_ambush_healing.mjs','tests/adventure_ambush_transport.mjs'];"))
    path = dest/packet['combatPath']
    b = ritual.port(path.read_bytes())
    b = once(b, b'?1:0);\n    const alert=', b'?1:(o.surprised?.(i)?-1:0));\n    const alert=')
    # Friendly initiative entries and actual fugitives are not slain enemies.
    b = once(b, b'const initial=foes.reduce((n,e)=>n+e.hp,0);',
             b'const initial=foes.filter(e=>!e.sceneFriendly).reduce((n,e)=>n+e.hp,0);')
    b = once(b, b'const left=foes.filter(e=>e.hp>(o.until??0));',
             b'const hostiles=foes.filter(e=>!e.sceneFriendly), left=hostiles.filter(e=>!e.sceneDeparted&&e.hp>(o.until??0));')
    b = once(b, b'killed:foes.length-left.length,denied,safeRounds,turns,hp:foes.reduce((s,e)=>s+e.hp,0),initial,foes',
             b'killed:hostiles.filter(e=>e.hp<=0).length,denied,safeRounds,turns,hp:left.reduce((s,e)=>s+e.hp,0),initial,foes')
    b = once(b, b'if(!activeEnemies)safeRounds++;', b'if(o.sceneInitiative?o.sceneSafe?.()===true:!activeEnemies)safeRounds++;')
    path.write_bytes(b)
    path = adv/'native-battle.mjs'
    heal = os.path.relpath(dest/packet['ownTurns']['healing']['path'], adv).replace(os.sep, '/')
    path.write_bytes(once(path.read_bytes(), b'battleSteps,readyCombat', b'battleSteps,readyCombat,attackRoll')+
                     f'\nexport {{healAmount}} from {json.dumps(heal)};\n'.encode())
    path = adv/'party_battle.mjs'
    b = once(path.read_bytes(), b'information={},...extra', b'information={},ambush=null,...extra')
    b = once(b, b'  const native=nativeDayClock', b'  const npcRegistry=ambush&&ambushRegistry(day,roster,ambush);\n  const native=nativeDayClock')
    b = once(b, b'#Actor.pay`,operations});', b'#Actor.pay`,operations,npcRegistry});')
    b = once(b, b'check(Array.isArray(spec.names)', b'check((npcRegistry&&spec.npcOperationId!==undefined)||Array.isArray(spec.names)')
    b = once(b, b'bindScene({party,day,session:()=>session})', b'bindScene({party,day,npcRegistry,session:()=>session})')
    b = once(b, b'actors:party.actors.map((m,i)=>({id:m.id,identity:m.identity,zone:members[i].zone,io:m.io})),',
             b'actors:[...party.actors.map((m,i)=>({id:m.id,identity:m.identity,zone:members[i].zone,io:m.io})),...(npcRegistry?.actors??[])],')
    b = once(b, b'[armorAdapter(party),...(scene.adapters??[])]', b'[armorAdapter(party),...(npcRegistry?.adapters??[]),...(scene.adapters??[])]')
    path.write_bytes(b+b"\nimport {ambushRegistry} from './ambush_turns.mjs';\n")
    path = adv/'session.mjs'
    path.write_bytes(once(path.read_bytes(), b'this.#verification.groups.npc.includes(actorId) &&',
                         b"(this.#verification.groups.npc.includes(actorId) || this.#verification.groups.party[q.boundary.index]===actorId && payment?.timing==='native-own-turn') &&"))
    path.write_bytes(once(path.read_bytes(), b'  nextEvent() {', b'  nextEventAt(){const t=this.#soon();return t===Infinity?null:t;}\n  nextEvent() {'))
    path = adv/'native_payments.mjs'
    path.write_bytes(once(path.read_bytes(), b'hp:a.hp,maxHp:a.p.hp,',
                         b'hp:a.hp,maxHp:a.p.hp,stable:a.stable,successes:a.successes,failures:a.failures,'))


def build(work):
    work = Path(work).resolve()
    data = sources()
    by_level = {lv: [f'{c}:{lv}:0:0:0:0' for c in fungi.CLASSES] for lv in (1, 2)}
    picks = sum(by_level.values(), [])
    base = party.build(work, picks, cantrip_choices={p: [n+'|XPHB' for n in fungi.CHOICES[c]]
                       for p in picks if (c := p.split(':')[0]) in fungi.CHOICES})
    frozen = tree(base)
    packet = json.loads((base/'packet.json').read_bytes())
    card = party.reviewed(ROOT/'docs/work-notes/tier-adventure-days/cards.md', b'### 1A', b'### 1B',
                          '38e02deffabb05725eb7a159057e233038fb34b479e311f58598e6751078886d')
    data.update(card=sha(card), picks=by_level, qualified=fungi.qualify(packet, data, by_level), base=base.name,
                producer=sha(Path(__file__).read_bytes()))
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)/'edition'
        shutil.copytree(base, dest)
        (dest/'manifest.json').unlink()
        install(dest, packet)
        (dest/'adventure/ambush-binding.json').write_bytes(encode(data))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        (dest/'manifest.json').write_bytes(manifest)
        out = work/sha(manifest)
        if tree(base) != frozen:
            raise RuntimeError('changed parent source-party battle edition')
        if not out.exists():
            dest.rename(out)
        elif tree(out) != tree(dest):
            raise RuntimeError('changed addressed ambush edition')
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True)
    print(build(parser.parse_args().work))
