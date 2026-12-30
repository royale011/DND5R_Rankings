"""Materialize a bounded source party + common battle clock sibling (not a scored card).

python -m strength.adventure.party_battle_edition --work /tmp/shared --pick Wizard:1:0:0:0:0 --pick Cleric:1:0:0:0:0 --pick Warlock:1:0:0:0:0 --pick Rogue:1:0:0:0:0
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import tempfile

from . import battle_edition as battle, party_edition as party, turn_rules, combat_horizon, damage_selection
from .live_pilot import HERE, ROOT, encode, sha, tree, write, refresh_runtime_manifests
from .native_edition import once, source_rows
from .skill_check_rules import transform as skill_checks

EDITION = 'adventure-party-battle-v2'
BASE = ('Wizard', 'Cleric', 'Warlock', 'Rogue')

# Pin the actual generated modules, including level-dependent dispatch,
# reaction, recovery and skill code, not similarly named work-note scripts.
NATIVE = {
    'actors.mjs': 'b6e79d74daae674ab6ecad6deea60b9ff8d76ed6fab73b3955b8412d9a13376a',
    'actions.mjs': '52f17aaf0a63ae56536de9cbb4ab9d56796688e29ff48ce7152364d5291469ec',
    'combat.mjs': 'f4db3bf7f350b0bddd4b1c06188a29129f46231884a25dd4352399679c8d7964',
    'healing.mjs': 'a612fe03dba5967c8621b93d25a7abd7b57936d1015e134835c28a769e92e48a',
}

# Active only for features attached to the selected printed base class. These
# refine the parent inventory's generic 'no complete handler' evidence.
FEATURE_GAPS = {
    'Wizard': {
        'Spellcasting': 'Represented canonical preparation only, not a complete spellbook or level-up journal. No source-bound generic Ray of Frost effect or speed rider.',
        'Arcane Recovery': 'Native short rest chooses slot recovery automatically; no player choice of recovery or slot allocation.',
        'Spell Mastery': 'Only selected qualified action spell transactions; no mastery replacement window or general effect coverage.',
        'Signature Spells': 'Always-prepared and ordinary slots are distinct from the free casts. Native free-use selector has no qualified signature payment/recovery binding.',
    },
    'Cleric': {
        'Divine Order': 'Native profile AC and modifiers are represented build values, not a live equipment or divine-order choice binding.',
        'Channel Divinity': 'Native balance and rest recovery only; no Divine Spark, Turn Undead or Sear Undead dispatch.',
        'Blessed Strikes': 'The legacy cantrip formula assumes a Wisdom damage bonus; it does not verify the choice between Divine Strike and Potent Spellcasting.',
        'Improved Blessed Strikes': 'No improved strike damage or vitality target and temporary-HP binding.',
        'Divine Intervention': 'Scene IO can qualify the transaction; no native same-action effect selection, including spells with a replaced casting time.',
        'Greater Divine Intervention': 'Explicit prior-use history required. Scene payment/recovery does not implement general Wish effects; native dispatch cannot duplicate spells through Wish.',
    },
    'Warlock': {
        'Pact Magic': 'Only selected actor-owned Pact Magic grants and native slot recovery; no general Hex, Armor of Agathys or other dynamic effect handler.',
        'Eldritch Invocations': 'The legacy blast formula assumes a damage bonus from level 2 without verifying the invocation choice. No tome free casts or live familiar/companion initiative and actions; native mastery/task flags are not grants.',
        'Magical Cunning': 'No one-minute rite, selection of Pact Magic recovery or once-per-long-rest use binding.',
        'Contact Patron': 'The represented free cast and automatic save are not bound by the native dispatcher.',
        'Mystic Arcanum': 'Selected arcanum transaction and long-rest use only; no general target, duration, effect or level-up replacement binding; no automatic Foresight.',
        'Eldritch Master': 'Full Pact Magic recovery through Magical Cunning needs its own elapsed rite and use binding.',
    },
    'Rogue': {
        'Sneak Attack': 'Native damage and simplified ally/advantage eligibility only; not a full finesse, proximity or off-turn target test.',
        'Weapon Mastery': 'No choice or mastery rider binding for native weapons.',
        'Cunning Action': 'No geometry-aware Dash, Disengage or Hide in the own-turn dispatcher.',
        'Steady Aim': 'Legacy ranged bonus-action approximation only; no full movement, next-attack or speed-zero binding.',
        'Uncanny Dodge': 'Verified for native attack-roll hits only with arena-adjudicated sight; no general sight model or player reaction choice.',
        'Cunning Strike': 'No forgoing Sneak Attack dice for target-specific strike effects.',
        'Evasion': 'Native evasion in the breath path only; not a general Dexterity-save or incapacitation binding.',
        'Reliable Talent': 'Native trained-check floor; no claim that arbitrary scene tools are proficient.',
        'Improved Cunning Strike': 'No two-effect Sneak Attack selection.',
        'Devious Strikes': 'No Daze, Knock Out or Obscure effect binding.',
        'Elusive': 'No general incoming advantage and incapacitation binding.',
        'Stroke of Luck': 'Native Investigation/skill check fallback and short/long-rest reset only, not all failed D20 Tests or discretionary use.',
    },
}


def reviewed(path, start, end, expected):
    b = path.read_bytes().replace(b'\r\n', b'\n')
    if b.count(start) != 1 or b.count(end) != 1:
        raise ValueError(f'unreviewed {path.name} boundaries')
    section = b[b.index(start):b.index(end)]
    if sha(section) != expected:
        raise ValueError(f'unreviewed {path.name} setup effects')
    return section


def level_rules(packet):
    coverage = {}
    for pick, sel in packet['selections'].items():
        cls, lv, p = sel['identity'], sel['level'], sel['profile']
        ref = sel['access']['classRef']
        row = party.read_ref(ref)
        party.require((row['name'], row['source']) == (cls, 'XPHB'), 'unverified battle class source')
        features = [(f, party.read_ref(f)) for f in sel['classFeatures']]
        reasons = dict(FEATURE_GAPS[cls])
        if sel.get('wizardHigh'):
            reasons['Spell Mastery'] = ('Certified choices, Long Rest replacement and transactions are bound; '
                'general spell effects and complete automatic native selection remain unbound.')
            reasons['Signature Spells'] = ('Certified independent free uses and real SR/LR recovery are bound; '
                'reaction triggers, long-cast effects and complete automatic native selection remain unbound.')
        if sel.get('warlockCunning'):
            reasons['Magical Cunning'] = ('The source one-minute rite and real Long Rest recovery are bound. '
                'Native-combat execution, conscious incapacitation and rest-overlap need separate bindings; '
                'initial use history may be unknown and interrupted-use cost remains unresolved.')
            reasons.pop('Eldritch Master', None)  # the same bound rite restores the full Pact pool at 20
        gaps = [dict(resource=f['name'], sourceRef=f, atLevel=r['level'], reason=reasons[f['name']])
                for f, r in features if f['name'] in reasons]
        if p.get('evocation'):
            gaps.append(dict(profileField='evocation', resource='evocation build flag', sourceRef=sel['sourceId'],
                             reason='Only independently qualified feat spell grants count; no automatic evocation effect.'))
        if p.get('flags') or p.get('skillTraits') or p.get('mode') or p.get('gear') or p.get('stored'):
            raise ValueError(f'unreviewed native profile flags, traits or gear for {pick}')
        if p.get('taskPermissions', {}).get('familiar'):
            gaps.append(dict(profileField='taskPermissions.familiar', resource='Find Familiar', sourceRef=sel['sourceId'],
                             reason='Permission flag is not a summoned creature or a companion lifetime/timing binding.'))
        # Pact slots are all one rank; Mystic Arcanum is never an extra slot.
        groups = row['classTableGroups']
        tab = packet['world']['tables'][cls][lv-1]
        if cls == 'Warlock':
            [group] = [t for t in groups if t['colLabels'][-2:] == ['Spell Slots', 'Slot Level']]
            count, rank = group['rows'][lv-1][-2:]
            slots = [count if i == rank else 0 for i in range(1, 6)]
            rows = {s['ref']['name']: s for s in packet['index']['spells']}
            lists = party.document('5etools-src/data/spells/sources.json')[1]['XPHB']
            ranks = []
            for n in p['arcanum']:
                s = rows.get(n)
                party.require(s and {'name': 'Warlock', 'source': 'XPHB'} in lists.get(n, {}).get('class', []),
                              f'unverified Warlock arcanum: {n}')
                ranks.append(s['level'])
            unlocks = [r['level'] for f, r in features if f['name'] == 'Mystic Arcanum']
            party.require(sorted(ranks) == [(l+1)//2 for l in sorted(unlocks)], 'unverified Warlock arcanum rank progression')
        elif cls == 'Rogue':
            slots = []
        else:
            [group] = [t for t in groups if t.get('title') == 'Spell Slots per Spell Level']
            slots = group['rowsSpellProgression'][lv-1]
        party.require(p['slots'] == slots, f'unverified native slot progression for {pick}')
        if cls == 'Cleric':
            [group] = [t for t in groups if t['colLabels'][0] == 'Channel Divinity']
            party.require(group['rows'][lv-1][0] == tab.get('Channel Divinity', 0), 'unverified Channel Divinity progression')
            # At 20 the parent binds ownership from the feature and requires
            # interventionHistory. Don't infer intervention readiness there.
            party.require(p['readyDI'] == any(f['name'] == 'Divine Intervention' for f, _ in features),
                          'unverified Divine Intervention profile')
        coverage[pick] = dict(profileRef=sel['sourceId'], classRef=ref, level=lv, gaps=gaps)
    return coverage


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
    # Day.check already spends this native key on a failed check. XPHB
    # restores it on either rest, not only on reconstruction.
    b = once(b, b'    this.shortCount++;this.rageOn=', b'''    if(this.p.cls==='Rogue'&&this.p.level===20)this.used.delete('luck');
    this.shortCount++;this.rageOn=''')
    b = once(b, b'  can(n,min=0,options={}) {', b'''  can(n,min=0,options={}) {
    const price=this.#nativeCan(n,min,options);
    if(!price || combatPrice(this,n,price,false)!==false)return price;
    // Unsupported free/signature or mastery routes don't also lock a legal
    // prepared slot cast. Re-quote the same spell through source IO.
    if(!options.adventureFamily && ['free','mastery'].includes(price[0])){
      const slot=this.#nativeCan(n,min,{...options,adventureFamily:'slot'});
      if(slot && combatPrice(this,n,slot,false)===true)return slot;
    }
    return null;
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
    [luck] = [f['ref'] for f in party.feature_rows('Rogue') if f['ref']['name'] == 'Stroke of Luck' and f['level'] == 20]
    if not any("until you finish a {@variantrule Short Rest|XPHB|Short} or {@variantrule Long Rest|XPHB}" in t
               for t in party.read_ref(luck)['entries']):
        raise ValueError('changed Stroke of Luck recovery rule')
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
  permitsRest(id){return !this.#closed && !this.currentTurn(id) && !this.#occupiedBy(id,'exclusive');}''')
    b = once(b,b'    if(this.#nativeLane)return true;',b'    if(this.#nativeLane || this.#nativeClock.resting(actorId))return true;')
    b = once(b,b'    if(nativeClock){nativeClock.attach',b"    requireThat(nativeClock,'source Day clock required');\n    if(nativeClock){nativeClock.attach")
    b = once(b,b'      this.#clockTo(to);',b'      to=Math.min(to,this.#deadline?.at??Infinity);this.#clockTo(to);')
    return turn_rules.session(b, native=True)


def scene_binding(b):
    # Authority composition after enrollment and before the one Session. The
    # existing constructor still owns the roster, native IO, clock and snapshot.
    b = once(b, b'seed,scene,operations=[]', b'seed,scene,bindScene=null,operations=[]')
    b = once(b, b'  check(scene && ', b'''  check(bindScene===null || (!scene && typeof bindScene==='function'),'choose one scene binding');
  check((scene || bindScene) && ''')
    b = once(b, b'Object.hasOwn(scene,k)', b'Object.hasOwn(scene??{},k)')
    b = once(b, b'  session=new AdventureSession({...scene', b'''  let facts;
  if(bindScene){
    ({scene,facts}=bindScene({party,day,session:()=>session}));
    check(scene && !['actors','sourceSnapshot','nativeClock','knowledgeView','turnAuthority'].some(k=>Object.hasOwn(scene,k)) &&
      (facts===undefined || typeof facts==='function'),'competing session or invalid fact projection');
  }
  session=new AdventureSession({...scene''')
    return once(b,b'knowledgeView:id=>party.information.projectDecision(id).facts,',
                b'knowledgeView:id=>[...party.information.projectDecision(id).facts,...(facts?.(id)??[])],')


def build(work, picks, *, variant='same', paid=False, growth_choices=None, cantrip_choices=None, invocation_choices=None):
    work = Path(work).resolve()
    if work.is_relative_to(ROOT):
        raise ValueError('external work directory required')
    for pick in picks:
        cls, level, window, stock, _, _ = pick.split(':')
        if cls not in BASE or level not in {str(l) for l in range(1, 21)} or (window, stock) != ('0', '0'):
            raise ValueError('only levels 1–20, zero-window, zero-stock base selections reviewed')
    base = party.build(work, picks, variant=variant, paid=paid, growth_choices=growth_choices,
                       cantrip_choices=cantrip_choices, invocation_choices=invocation_choices)
    frozen = tree(base)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)/'edition'
        shutil.copytree(base,dest)
        (dest/'manifest.json').unlink()
        packet = json.loads((dest/'packet.json').read_bytes())
        actors = dest/packet['nativePath']
        trial, adv = actors.parent, dest/'adventure'
        actions, combat = trial/'actions.mjs', trial/'combat.mjs'
        for name, expected in NATIVE.items():
            if sha((trial/name).read_bytes().replace(b'\r\n', b'\n')) != expected:
                raise ValueError(f'unreviewed generated native battle module: {name}')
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
                      originalCombat=sha(combat.read_bytes()), bridgeProducer=sha(Path(__file__).read_bytes()),
                      reactionRules=battle.REACTION_EVIDENCE, combatHorizon=combat_horizon.EVIDENCE)
        horizon_paths = {name: combat if name == 'combat.mjs' else trial.parent.parent/'published-coverage'/name
                         for name in combat_horizon.MODULES}
        horizon_bytes, horizon_evidence = combat_horizon.transform({name: path.read_bytes()
                                                                   for name, path in horizon_paths.items()})
        for name, path in horizon_paths.items():
            path.write_bytes(horizon_bytes[name])
        # A bundle may contain several levels of selections; each enrolled Day
        # must have exactly four actors of one level.
        write(adv/'battle-levels.json', encode(level_rules(packet)))
        actions_bytes, skill_evidence = skill_checks(adopt(actions,bridge))
        actions.write_bytes(actions_bytes)
        write(adv/'skill-check-rules.json', encode(skill_evidence))
        actors.write_bytes(guarded_actor(actors.read_bytes(),bridge))
        packet['ownTurns'] = turn_rules.install_battle(dest, adv, packet['nativePath'])
        corrected, reaction_evidence = battle.reaction_rules(combat.read_bytes())
        packet['incapacitationRule'] = reaction_evidence['rules']['Incapacitated']
        b = turn_rules.battle_dispatch(battle.combat_steps(corrected))
        b = once(b, setup, b"export function setup(){throw Error('legacy setup cannot debit enrolled Actors');}\n")
        # Generic cantrips keep the explicitly bounded native formula. The
        # component check creates neither a grant nor a native payment.
        anchor = b"  if(e.m.name==='Vecna the Archlich'&&e.reactions&&e.sight&&!e.reacted)"
        b = once(b,anchor,b'  checkGenericComponents(a);\n'+anchor)
        b, damage_evidence = damage_selection.combat(b, damage_selection.bridge(combat, adv))
        combat.write_bytes(b + f'import {{checkGenericComponents}} from {json.dumps(bridge)};\n'.encode())
        packet['damageSelection'] = damage_selection.EVIDENCE
        damage_evidence['installedCombat'] = dict(path=packet['combatPath'], sha256=sha(combat.read_bytes()))
        damage_selection.assets(dest, adv, packet)
        horizon_evidence['installationScope'] = 'party_battle_edition before downstream scene-specific ports'
        horizon_evidence['installedFiles'] = {name: dict(path=path.relative_to(dest).as_posix(),
                                                        sha256=sha(path.read_bytes()))
                                             for name, path in horizon_paths.items()}
        write(dest/combat_horizon.EVIDENCE, encode(horizon_evidence))
        battle.write_reaction_evidence(dest, combat, reaction_evidence)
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
        b = once(b, b'        sameParty();must(day.hours', b'        certifyParty(day,now);sameParty();must(day.hours')
        write(adv/'battle_clock.mjs', damage_selection.clock(turn_rules.battle_clock(b)) + b"\nconst clocked=new WeakSet();\nimport {certifyParty} from './party_battle.mjs';\n")
        session_bytes, session_evidence = damage_selection.session(common_session())
        write(adv/'session.mjs',session_bytes)
        damage_evidence['session'] = session_evidence
        damage_evidence['installedSession'] = dict(path='adventure/session.mjs',sha256=sha(session_bytes))
        write(dest/damage_selection.EVIDENCE, encode(damage_evidence))
        write(adv/'party_battle.mjs', damage_selection.party(scene_binding(turn_rules.battle_entry((HERE/'party_battle.mjs').read_bytes()))))
        for n in ('battle_operations','visible_arena'):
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
