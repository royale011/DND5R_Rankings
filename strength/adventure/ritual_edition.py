"""Addressed 3E sibling: python -m strength.adventure.ritual_edition --work /tmp/adventure-3e."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from . import life_edition, party_battle_edition as party
from .live_pilot import ROOT, HERE, encode, sha, tree, refresh_runtime_manifests
from .native_edition import once

DEFAULT = [f'{c}:14:0:0:0:0' for c in ('Wizard', 'Cleric', 'Warlock', 'Rogue')]
DATA = '5etools-src/data/'
BOOK = 'adventure/adventure-rot.json'
CARD = 'docs/work-notes/tier-adventure-days/cards.md'


def sources():
    refs, documents = {}, {}

    def read(key, name, pointer, expected):
        path = DATA + name
        if path not in documents:
            documents[path] = json.loads((ROOT/path).read_bytes())
        v = documents[path]
        for p in pointer.split('/')[1:]:
            v = v[int(p)] if isinstance(v, list) else v[p]
        if sha(encode(v)) != expected:
            raise ValueError(f'unreviewed 3E source: {path}#{pointer}')
        refs[key] = dict(ref=path+'#'+pointer, sha256=expected)
        return v

    ch = '/adventureData/0/data/8/entries/'
    for k, ptr, digest in [
        ('pens', '5/entries/23', '7183e9df66e0dfbaa33fe3c966ee7cf447341f6525d15a97348d1f60ab9b0add'),
        ('exit', '5/entries/28', '2f8c2af996ca1e5dccbbf0d3d0a2c3d3060b34a057e724831a0df7a343ab3f8a'),
        ('layout', '6/entries/3', '8c3bcfd237a8f2eb3dc41ff16bb52b974f4cd756eb2bb2beeb402f6df7dcb084'),
        ('ritual', '6/entries/4', 'fe5d2ffc536f82edbd74399752a26d81155746494c14c5bd8694e30b92c107e3'),
        ('assign', '7/entries/2', 'e53a3ff964e1071045fecb1bc89518aea42daca10993f6788b5c91543746478f'),
        ('severin', '7/entries/3/entries/0/entries/0', 'aeddc167deac7bbeb08558153c4c8904921c75c77b8d8f03b3b4e7be036c6f99'),
        ('rath', '7/entries/3/entries/0/entries/1', '99e33aec1cf576d85cea2186871573a1635043810126387930f096ebe4d3b23b'),
        ('mask', '7/entries/3/entries/0/entries/10', '1657993b088842ae6fa8e80f5ee26d36d9d377bbeffe1e7d662a37344176b2e6'),
    ]:
        read(k, BOOK, ch+ptr, digest)
    for k, book, ptr, digest in [
        ('fire', 'spells-phb', 136, '1d9afcb32fe863fca7ffa7c349c62208600f0ffba598f1fc8606bade86b6f6b3'),
        ('fly', 'spells-phb', 144, '2cb87dcf6f27dc53a007de0c7b5fc3d6ada1a71835cebd596cbc185661573fa9'),
        ('command', 'spells-xphb', 56, 'e1296abb4ec2e64e32cb80cb4527a9a61689f1263cfb71491a53ca63087b3230'),
    ]:
        read(k, f'spells/{book}.json', f'/spell/{ptr}', digest)
    read('concentration', 'conditionsdiseases.json', '/status/2', 'be5b2601e1c4b4464bdf2ffcf825626788e928f80252afdb6fb35e704df02bef')
    read('dash', 'actions.json', '/action/6', '321afcc200fc43d7d384dd2ee23279f2219f86f762988cfa129e0732c6696afc')
    raw = {}
    for k, book, ptr, digest in [
        ('Mage', 'mm', 259, 'fcce8ac0fcc2adc6ab03dd41022b067a338ad69f88f4e4e6b2f9d8a5714837c3'),
        ('Red Wizard', 'rot', 19, 'd91404af576a9963f5bd9a856a78b58f0c0a49642a6a5fb8170d8e1f03513b48'),
        ('Rath Modar', 'hotdq', 18, '4328d22e3e5b672937e4e3a95e7abab626b65965265c6aabc2707f8b07d962eb'),
        ('Severin', 'rot', 20, '7fda9c54947a19acdea41abcbf0f4fa7f483b661e2ed6dcfdd2f2e0dbc6bb116'),
        ('Dragonclaw', 'hotdq', 4, '8991ded31c1e9bbad950d3f9179b0adff0b8d15ebaf277092d7cd11ddd3a59e3'),
        ('Dragonfang', 'rot', 4, '36b52976552c605b3d47208d3e093d5cf2ac0477647fb1dd73e402f32d30d18c'),
        ('Guard Drake', 'hotdq', 10, '5db69faa7173b5a29424749677948cb9b55584f5e646479906b5acb94f40c856'),
        ('Commoner', 'mm', 86, 'e4e875a5bb8ce4a55b9ecf24a58513041846c1dd2cb9e4e6fc7dd74dc3486a96'),
    ]:
        raw[k] = read(k, f'bestiary/bestiary-{book}.json', f'/monster/{ptr}', digest)
    raw['Red Wizard'] = {**raw['Mage'], **raw['Red Wizard']}
    profiles = {}
    # Fixed printed action selections, not an NPC spell selector or traits census.
    for k, (attack, hit, dice, swings, dtype, reach) in {
        'Red Wizard': ('Fire Bolt', 6, [2,10,0], 1, 'fire', 120),
        'Rath Modar': ('Fire Bolt', 7, [3,10,0], 1, 'fire', 120),
        'Severin': ('Flaming Orb', 9, [9,8,0], 1, 'fire', 90),
        'Dragonclaw': ('Multiattack (Scimitar)', 5, [1,6,3], 2, 'slashing', 5),
    }.items():
        m = raw[k]
        ac = m['ac'][0]
        profiles[k] = dict(name=k, source=m['source'], sourceRef=refs[k]['ref'], hp=m['hp']['average'],
                           ac=ac if isinstance(ac,int) else ac['ac'], cr=int(m['cr']), type=m['type']['type'],
                           init=(m['dex']-10)//2, speed=m['speed']['walk'],
                           save=[int(m.get('save', {}).get(a,(m[a]-10)//2)) for a in ('str','dex','con','int','wis','cha')],
                           lr=5 if k=='Severin' else 0, mr=False, immune=['fire'] if k=='Severin' else [],
                           resist=['acid','cold','lightning','poison','mundane'] if k=='Severin' else [],
                           condition=['charmed','frightened','poisoned'] if k=='Severin' else [],
                           attack=attack, hit=hit, dice=[dice], swings=swings, printedType=dtype, reach=reach,
                           slots={r:int(v['slots']) for r,v in m.get('spellcasting',[{}])[0].get('spells',{}).items() if 'slots' in v})
    return dict(refs=refs, profiles=profiles, commonerSpeed=raw['Commoner']['speed']['walk'])


def port(combat):
    b = once(combat, b'export function enemy(day,name,override={}){\n  const m=day.w.monsters[name];',
             b'export function enemy(day,name,override={},printed=day.w.monsters){\n  const m=printed[name];')
    b = once(b, b'  if(dmg>0&&e.stingSleep)', b'  if(was>e.hp)e.sceneDamage?.(was-e.hp);\n  if(dmg>0&&e.stingSleep)')
    anchor = b"    if(mode==='wall'&&(!opt.choke"
    b = once(b, anchor, b'    if(opt.onlyControl && opt.onlyControl!==n)continue;\n'+anchor)
    # Extend the existing enemyAction slot to visit dead/disabled entries too;
    # this scene binding owns their condition/expiry and calls native attacks.
    early_exit = b'!foes.some(e=>e.hp>(o.until??0))'
    if b.count(early_exit)!=4:
        raise ValueError('unreviewed scene initiative exit checks')
    b = b.replace(early_exit, b'(!o.sceneInitiative&&'+early_exit+b')')
    b = once(b, b'||!day.choices(o.ids).length)break;', b'||!o.sceneInitiative&&!day.choices(o.ids).length)break;')
    b = once(b, b'const e=foes[index-16];if(e.hp<=0)continue;e.shifted=false;',
             b'const e=foes[index-16];if(e.hp<=0&&!o.sceneInitiative)continue;const shifted=e.shifted;e.shifted=false;')
    return once(b, b'        if(e.stingSleep){denied++;continue;}', b'''        if(o.sceneInitiative){
          const attack=()=>hostileTurn(day,e,o.ids.filter(i=>!day.party[i].away),r,o);
          if(!o.enemyAction(day,e,r,attack,{shifted}))throw Error('unconsumed registered NPC turn');
          continue;
        }
        if(e.stingSleep){denied++;continue;}''')


def build(work, picks=None):
    work = Path(work).resolve()
    picks = list(DEFAULT if picks is None else picks)
    if len(picks)!=4 or len({p.split(':')[1] for p in picks})!=1 or not 11 <= int(picks[0].split(':')[1]) <= 16:
        raise ValueError('3E benchmark requires four actual same-level T3 profiles (11–16); the book recommends 14–15')
    data = sources()
    base = life_edition.build(work, list(dict.fromkeys(picks)))
    frozen = tree(base)
    packet = json.loads((base/'packet.json').read_bytes())
    card = party.reviewed(ROOT/CARD,b'### 3E',b'### 4A','7bcdfef5c0d9c9ded0311fa85976f4eb3ec0c355d63010a50c2a15bfaa42b7bb')
    scenes = Path(packet['dayPath']).with_name('scenes.mjs')
    old = party.reviewed(base/scenes,b'function ritual(',b'export const earlyScenes',
                         'a84253b84685e5166aa445d7c0c9d013652985c391dcac9e4ec538e1dbc2d855')
    data.update(picks=picks, card=sha(card), old=sha(old), base=base.name, producer=sha(Path(__file__).read_bytes()))
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)/'edition'
        shutil.copytree(base,dest)
        (dest/'manifest.json').unlink()
        adv = dest/'adventure'
        for name in ('ritual.mjs','ritual_turns.mjs','objectives.mjs','card_contracts.mjs'):
            shutil.copyfile(HERE/name,adv/name)
        combat = dest/packet['combatPath']
        before = combat.read_bytes()
        after = port(before)
        combat.write_bytes(after)
        # Keep the inherited life binding as evidence of the parent install.
        data['combatPort'] = dict(path=packet['combatPath'], before=sha(before), after=sha(after))
        (adv/'ritual-binding.json').write_bytes(encode(data))
        n = adv/'native-battle.mjs'
        n.write_bytes(once(n.read_bytes(),b'battleSteps,readyCombat',b'battleSteps,readyCombat,enemy,offense,control,reduceHP'))
        n = adv/'party_battle.mjs'
        b = once(n.read_bytes(),b'information={},...extra',b'information={},ritual=null,...extra')
        b = once(b,b'  const native=nativeDayClock', b'  const npcRegistry=ritual===null?null:ritualRegistry(day,roster,ritual);\n  const native=nativeDayClock')
        b = once(b,b'#Actor.pay`,operations});',b'#Actor.pay`,operations,npcRegistry});')
        b = once(b,b'check(Array.isArray(spec.names)',b'check((npcRegistry&&spec.npcOperationId!==undefined)||Array.isArray(spec.names)')
        b = once(b,b'actors:party.actors.map((m,i)=>({id:m.id,identity:m.identity,zone:members[i].zone,io:m.io})),',
                 b'actors:[...party.actors.map((m,i)=>({id:m.id,identity:m.identity,zone:members[i].zone,io:m.io})),...(npcRegistry?.actors??[])],')
        b = once(b,b'[armorAdapter(party),...(scene.adapters??[])]',b'[armorAdapter(party),...(npcRegistry?[npcRegistry.adapter]:[]),...(scene.adapters??[])]')
        b = once(b,b'{party,day,session,nativeClock,enrollment,',b'{party,day,session,nativeClock,enrollment,npcRegistry,')
        n.write_bytes(b+b"\nimport {ritualRegistry} from './ritual_turns.mjs';\n")
        n = dest/scenes
        n.write_bytes(once(n.read_bytes().replace(b'\r\n',b'\n'),old,
            b"function ritual(){throw Error('Use the addressed 3E Session runner: adventure/ritual.mjs');}\n\n"))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work/sha(manifest)
        (dest/'manifest.json').write_bytes(manifest)
        if tree(base)!=frozen:
            raise RuntimeError('changed parent party edition')
        if not out.exists():
            dest.rename(out)
        elif tree(out)!=tree(dest):
            raise ValueError('changed addressed 3E edition')
    return out


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--pick',action='append')
    args = parser.parse_args()
    print(build(args.work,args.pick))
