"""Materialize the source party + common battle clock sibling (not a scored card).

python -m strength.adventure.party_battle_edition --work /tmp/shared --pick Wizard:5:0:0:0:0 --pick Cleric:5:0:0:0:0 --pick Warlock:5:0:0:0:0 --pick Rogue:5:0:0:0:0
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import tempfile

from . import battle_edition as battle, party_edition as party
from .live_pilot import HERE, ROOT, encode, sha, tree, write, refresh_runtime_manifests
from .native_edition import once, source_rows

EDITION = 'adventure-party-battle-v1'


def reviewed(path, start, end, expected):
    b = path.read_bytes().replace(b'\r\n', b'\n')
    if b.count(start) != 1 or b.count(end) != 1:
        raise ValueError(f'unreviewed {path.name} boundaries')
    section = b[b.index(start):b.index(end)]
    if sha(section) != expected:
        raise ValueError(f'unreviewed {path.name} setup effects')
    return section


def adopt(actions, bridge):
    # Pin the *whole* constructor: a future added heal, prebuff, reroll or
    # preparation is not harmless just because the actor allocation still matches.
    ctor = reviewed(actions, b'export class Day', b'  tick(',
                    '08118ca76df3d8ca2d70fdba79c095dd565bfdafe525c38c6792fc372a4f2c37')
    port = once(ctor, b'condition,seed) {', b'''condition,seed,enrollment) {
    const source=consumeEnrollment(enrollment,world,profiles,lv,day,policy,seed);''')
    port = once(port, b'this.r=new Dice(seed);', b'this.r=source.dice;')
    port = once(port, b'this.party=profiles.map(p=>new Actor(p,world,day,world.window[day],policy));',
                b'this.party=source.actors;')
    # The constructor's native SCC index and parity bindings are needed. No
    # Diviners are admitted. There is no legacy card briefing/prep window here.
    i = port.index(b'    const prep=world.cards')
    port = port[:i] + port[port.index(b'  }\n', i):]
    return (f'import {{consumeEnrollment}} from {json.dumps(bridge)};\n'.encode() +
            once(actions.read_bytes().replace(b'\r\n', b'\n'), ctor, port))


def guarded_actor(b, bridge):
    b = battle.observed_actor(b)
    # Same native initializer and carry list on genuine long rest, no throwaway
    # Actor. World/profile references can now be read-only for the whole run.
    b = once(b, b'this.p=p;this.w=world;this.day=day;', b'''this.p=p;this.w=world;
    this.#initialize(p,world,day,window,policy);
  }
  #initialize(p,world,day,window,policy){
    this.day=day;''')
    b = once(b, b'const recovered=new Actor(p,w,day,3,policy);Object.assign(this,recovered);',
             b'this.#initialize(p,w,day,3,policy);')
    b = once(b, b'  can(n,min=0,options={}) {', b'''  can(n,min=0,options={}) {
    const price=this.#nativeCan(n,min,options);
    return price && combatPrice(this,n,price,false)===false ? null : price;
  }
  #nativeCan(n,min,options) {''')
    b = once(b, b'    const result=this.#nativePay(n,payment);', b'''    const bound=combatPrice(this,n,payment,true);
    if(bound!==undefined)return bound;
    const result=this.#nativePay(n,payment);''')
    return b + f'import {{combatPrice}} from {json.dumps(bridge)};\n'.encode()


def rules():
    [study] = source_rows('5etools-src/data/actions.json', 'action', lambda r: r['name'] == 'Study')
    if (study['time'] != [dict(number=1, unit='action')] or not any('Investigation|XPHB' in json.dumps(e)
            and 'ciphers' in json.dumps(e) for e in party.read_ref(study['ref'])['entries'])):
        raise ValueError('changed cipher action rule')
    [ac] = source_rows('5etools-src/data/variantrules.json', 'variantrule', lambda r: r['name']=='Armor Class')
    if party.read_ref(ac['ref'])['entries'][1] != ("Your base AC calculation is 10 plus your Dexterity modifier. "
            "If a rule gives you another base AC calculation, you choose which calculation to use; you can't use more than one."):
        raise ValueError('changed XPHB base AC rule')
    path = '5etools-src/data/spells/spells-xphb.json'
    [armor] = source_rows(path, 'spell', lambda r: r['name'] == 'Mage Armor')
    row = party.read_ref(armor['ref'])
    if not (row['duration'] == [dict(type='timed', duration=dict(type='hour', amount=8))] and
            row['range']['distance'] == {'type':'touch'} and row['time'] == [dict(number=1,unit='action')] and
            "isn't wearing armor" in row['entries'][0] and '13 plus its Dexterity modifier' in row['entries'][0]
            and 'ends early if the target dons armor' in row['entries'][0]):
        raise ValueError('changed self Mage Armor rule')
    checks = {}
    for cls, name in [('Cleric','Sacred Flame'),('Wizard','Ray of Frost'),('Warlock','Eldritch Blast')]:
        [r] = source_rows(path,'spell',lambda r: r['name']==name)
        if r['level'] != 0 or r['components'] != {'v':True,'s':True} or r['time'] != [dict(number=1,unit='action')]:
            raise ValueError('changed generic combat V/S assumption')
        checks[cls] = r['ref']
    return b''.join(b'export const '+k+b'=Object.freeze('+encode(v)+b');\n' for k,v in
                    [(b'studyRule',study['ref']), (b'baseACRule',ac['ref']), (b'armorRule',armor['ref']), (b'genericChecks',checks)])


def common_session():
    b = battle.session_clock((HERE/'session.mjs').read_bytes())
    b = once(b,b'  #nativeSerial = 0;',b'''  #nativeSerial = 0;
  get nativeActive(){return this.#nativeLane!==null;}
  permitsRest(id){return !this.#closed && !this.#occupiedBy(id,'exclusive');}''')
    b = once(b,b'    if(this.#nativeLane)return true;',b'    if(this.#nativeLane || this.#nativeClock.resting(actorId))return true;')
    b = once(b,b'    if(nativeClock){nativeClock.attach',b"    requireThat(nativeClock,'source Day clock required');\n    if(nativeClock){nativeClock.attach")
    return once(b,b'      this.#clockTo(to);',b'      to=Math.min(to,this.#deadline?.at??Infinity);this.#clockTo(to);')


def build(work, picks, *, variant='same', paid=False):
    work = Path(work).resolve()
    if work.is_relative_to(ROOT):
        raise ValueError('external work directory required')
    for pick in picks:
        cls, level, window, stock, _, _ = pick.split(':')
        if cls not in ('Wizard','Cleric','Warlock','Rogue') or (window,stock) != ('0','0') or not (level=='5' or cls=='Rogue' and level=='1'):
            raise ValueError('level five base selections or level one Rogue; zero window/stock required')
    base = party.build(work, picks, variant=variant, paid=paid)
    frozen = tree(base)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)/'edition'
        shutil.copytree(base,dest)
        (dest/'manifest.json').unlink()
        packet = json.loads((dest/'packet.json').read_bytes())
        actors = dest/packet['nativePath']
        trial, adv = actors.parent, dest/'adventure'
        actions, combat = trial/'actions.mjs', trial/'combat.mjs'
        rel = os.path.relpath(trial,adv).replace(os.sep,'/')
        bridge = os.path.relpath(adv/'party_battle.mjs',trial).replace(os.sep,'/')
        reviewed(trial/'barbs.mjs', b'export function attachBarbs', b'function inert',
                 'ab0684c9e7de6263a49a82ea6dec1798ca408e1e9031d24439b58e254e20ad7a')
        reviewed(trial.parent.parent/'published-coverage/parity_actions.mjs', b'export function linkParty', b'export function prepareRites',
                 'b097478b6441d2f3162bad25f1d016a8744162626e5a6953a72a703850a7603b')
        reviewed(combat,b'export function readyCombat',b'function spellHit','d227ae915d8bfef8889febabf4149474041daf7d62b4f5667ee716a429f53dcf')
        setup = reviewed(combat,b'export function setup',b'const elemental','21d040716e3e0ea0136a20f38c227be91acd057d3fd5f95733bcb214763280b4')
        packet.update(edition=EDITION, partyEdition=base.name, dayPath=actions.relative_to(dest).as_posix(),
                      combatPath=combat.relative_to(dest).as_posix(), originalDay=sha(actions.read_bytes()),
                      originalCombat=sha(combat.read_bytes()), bridgeProducer=sha(Path(__file__).read_bytes()))
        actions.write_bytes(adopt(actions,bridge))
        actors.write_bytes(guarded_actor(actors.read_bytes(),bridge))
        b = battle.combat_steps(combat.read_bytes())
        b = once(b, setup, b"export function setup(){throw Error('legacy setup cannot debit enrolled Actors');}\n")
        # Generic native cantrip is not Actor.pay and has no acquisition grant.
        # Keep its bounded combat assumption, not a new source-qualified cast.
        anchor = b"  if(e.m.name==='Vecna the Archlich'&&e.reactions&&e.sight&&!e.reacted)"
        b = once(b,anchor,b'  checkGenericComponents(a);\n'+anchor)
        combat.write_bytes(b + f'import {{checkGenericComponents}} from {json.dumps(bridge)};\n'.encode())
        obs = (HERE/'battle-observations.mjs').read_bytes() + b'\nexport const inDispatch=a=>listeners.has(a);\n'
        write(trial/'battle-observations.mjs',obs)
        b = once((adv/'party_source.mjs').read_bytes(),party.EDITION.encode(),EDITION.encode())
        (adv/'party_source.mjs').write_bytes(b)
        # Record the derived base AC/status in the same versioned snapshots
        # used by session audit. Never expose private custody revision counters.
        payments = adv/'native_payments.mjs'
        b = once(payments.read_bytes(), b'const state=structuredClone({hp:a.hp,',
                 b'const state=structuredClone({...wizardDefense(a,inv),hp:a.hp,')
        payments.write_bytes(b+b"\nimport {wizardDefense} from './party_battle.mjs';\n")
        b = once((HERE/'battle_clock.mjs').read_bytes(), b'  let attached=false,', b'''  must(!clocked.has(day),'Day already has a clock');clocked.add(day);
  let attached=false,''')
        # Mandatory source-side guard at each boundary, in addition to the
        # existing trusted arena's geometry/timing checks.
        b = once(b, b'        sameParty();must(day.hours', b'        certifyParty(day,now);sameParty();must(day.hours')
        write(adv/'battle_clock.mjs', b + b"\nconst clocked=new WeakSet();\nimport {certifyParty} from './party_battle.mjs';\n")
        write(adv/'session.mjs',common_session())
        for n in ('party_battle','battle_operations'):
            shutil.copyfile(HERE/(n+'.mjs'),adv/(n+'.mjs'))
        write(adv/'operation_rules.mjs',rules())
        modules = [('Actor,Dice','actors'),('Day','actions'),('advanceBarbs','barbs'),('battleSteps,readyCombat','combat'),('observeDuring,inDispatch','battle-observations')]
        write(adv/'native-battle.mjs', ''.join(f'export {{{names}}} from "{rel}/{module}.mjs";\n' for names,module in modules).encode() +
              f'export const combatPath={json.dumps(packet["combatPath"])}, actorPath={json.dumps(packet["nativePath"])};\n'.encode())
        (dest/'packet.json').write_bytes(encode(packet))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work/sha(manifest)
        write(dest/'manifest.json',manifest)
        if tree(base) != frozen:
            raise RuntimeError('changed parent party edition')
        if out.exists():
            if tree(out) != tree(dest):
                raise ValueError('damaged addressed edition')
        else:
            dest.rename(out)
        return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--pick',action='append',required=True)
    parser.add_argument('--variant',choices=['same','related','selective'],default='same')
    parser.add_argument('--paid',action='store_true')
    args = parser.parse_args()
    print(build(args.work,args.pick,variant=args.variant,paid=args.paid))
