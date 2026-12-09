"""Build a sibling of the native-payment edition; never patch an installed tree.

python -m strength.adventure.battle_edition --work /tmp/battle --pick Fighter:5:0:0:0:0
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import tempfile
from pathlib import Path

from . import native_edition as parent
from .live_pilot import HERE, ROOT, encode, sha, tree, write, refresh_runtime_manifests
from .native_edition import once
from .reaction_rules import transform as reaction_rules
from .skill_check_rules import transform as skill_checks

EDITION = 'adventure-native-battle-steps-v1'
REACTION_EVIDENCE = 'adventure/reaction-rules.json'


def combat_steps(source: bytes) -> bytes:
    source = source.replace(b"\r\n", b"\n")
    start = b'export function battle(day,names,options={}){'
    end = b'\nimport {rawAttack,beforeStrikes,'
    if source.count(start) != 1 or source.count(end) != 1:
        raise ValueError('unreviewed combat module')
    prefix, body = source.split(start)
    body, suffix = body.split(end)
    if not body.endswith(b'\n}') and not body.endswith(b'\n}\n'):
        raise ValueError('unreviewed battle tail')
    # Do not factor out either initiative or the dispatch loop. In particular all
    # continue/break targets and the actor-turn finally belong to the original loop.
    body = once(body, b'  day.battleIds=o.ids;', b'  try {\n  day.battleIds=o.ids;')
    body = once(body, b'  if(day.canDunamancy)for', b'  if(!commonClock&&day.canDunamancy)for')
    body = once(body, b'    wl.beginEncounter(day,o.ids);\n    for', b'    wl.beginEncounter(day,o.ids);\n    if(!commonClock)for')
    body = once(body, b'const a=day.party[i];a.rageOn=false;a.twilight=0;', b'const a=day.party[i];if(!commonClock){a.rageOn=false;a.twilight=0;}')
    body = once(body, b"    if(a.con==='Bless'||a.con==='Spirit Guardians')", b"    if(!commonClock&&(a.con==='Bless'||a.con==='Spirit Guardians'))")
    body = once(body, b'''    if(a.con==="Hunter's Mark")''', b'''    if(!commonClock&&a.con==="Hunter's Mark")''')
    body = once(body, b'  for(let r=1;r<=o.rounds;r++){', b'''  for(let r=1;r<=o.rounds;r++){
    yield {kind:'round',round:r};''')
    body = once(body, b'    day.tick(true);turns=r;', b'''    if(commonClock){day.at++;day.parityLastTickSeconds=6;}else day.tick(true);
    turns=r;''')
    body = once(body, b'    for(const [index] of order){\n      o.phase', b'''    let ordinal=0;
    for(const [index] of order){
      // No deferred end-of-foe effects across a common-clock suspension. The
      // common-clock port does not accept legacy phase/onTurn callbacks.
      if(commonClock&&day.parityActive)parity.finishFoe(day,parityHooks(day));
      if(commonClock&&!foes.some(e=>e.hp>(o.until??0)))break;
      yield {kind:'turn',round:r,index,ordinal:ordinal++,count:order.length};
      if(commonClock&&!foes.some(e=>e.hp>(o.until??0)))break;
      o.phase''')
    body = once(body, b'        parity.finishFoe(day,parityHooks(day));day.parityRound=r;', b'        if(!commonClock)parity.finishFoe(day,parityHooks(day));day.parityRound=r;')
    body = once(body, b'    if(!activeEnemies)safeRounds++;first=false;', b'''    if(!activeEnemies)safeRounds++;first=false;
    yield {kind:'round-end',round:r};''')
    cleanup = b'  day.battleIds=null;day.combatReach=null;day.canBarb=false;day.sccTurn=undefined;day.sccNext=null;day.sccDistances=null;'
    # Keep normal cleanup in its original place (even relative to result getters).
    body = once(body, cleanup, cleanup + b' closed=true;')
    body = body.rstrip()[:-1] + b'  } finally { if(!closed){\n' + cleanup + b'\n  }}\n}\n'
    sync = start + b'''
  const it=battleSteps(day,names,options);
  for(let q=it.next();;q=it.next())if(q.done)return q.value;
}
// Authority-only. The yielded index is the native dispatch index, not a player menu.
export function* battleSteps(day,names,options={},commonClock=false){
  let closed=false;'''
    return prefix + sync + body + end + suffix


def write_reaction_evidence(dest, combat, evidence):
    write(dest/REACTION_EVIDENCE, encode(dict(evidence, combatPath=combat.relative_to(dest).as_posix(),
                                             installedCombatSha256=sha(combat.read_bytes()))))


def observed_actor(source: bytes) -> bytes:
    source = source.replace(b"\r\n", b"\n")
    decl = b'  pay(n,payment) {\n    if(!payment)return false;'
    return once(source, decl, b'''  pay(n,payment) {
    const result=this.#nativePay(n,payment);
    if(result)observedPayment(this,n,payment);
    return result;
  }
  #nativePay(n,payment) {
    if(!payment)return false;''') + b"\nimport {observedPayment} from './battle-observations.mjs';\n"


def session_clock(source: bytes) -> bytes:
    source = once(source, b'  #now = 0;', (HERE/'battle_session.inc').read_bytes() + b'\n  #now = 0;')
    source = once(source, b'opportunities = [], worldEvents = []})', b'nativeClock = null, opportunities = [], worldEvents = []})')
    source = once(source, b'    for (const o of opportunities)', b'''    if(nativeClock){nativeClock.attach([...this.#actors.values()]);this.#nativeClock=nativeClock;}
    for (const o of opportunities)''')
    source = once(source, b'    const conflict = other =>', b'    if(this.#nativeLane)return true; // full-party exclusive lease\n    const conflict = other =>')
    source = once(source, b'    for (const w of this.#world) t =', b'    if(this.#nativeLane)t=Math.min(t,this.#nativeLane.due);\n    for (const w of this.#world) t =')
    source = once(source, b'        this.#now = t;', b'        this.#clockTo(t);')
    source = once(source, b'      this.#now = to;', b'      this.#clockTo(to);')
    source = once(source, b'          this.#closed = true;', b"          this.#closed = true;\n          if(this.#nativeLane)this.#closeNative('deadline');")
    return once(source, b'        for (const w of due) this.#runWorld(w);', b'''        for (const w of due) this.#runWorld(w);
        // Authored world events win ties. Native steps run before completions.
        // No callbacks schedule an event or re-enter advanceTo.
        while(this.#nativeLane?.due===t)this.#runNative();''')


def build(work, picks, *, variant='same', paid=False):
    work = Path(work).resolve()
    if work == ROOT or work.is_relative_to(ROOT):
        raise ValueError('work must be outside the source tree')
    base = parent.build(work, picks, variant=variant, paid=paid)
    frozen = tree(base)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)/'edition'
        shutil.copytree(base, dest)
        (dest/'manifest.json').unlink()
        packet = json.loads((dest/'packet.json').read_bytes())
        actors = dest/packet['nativePath']
        combat = actors.with_name('combat.mjs')
        trial = combat.parent
        original = combat.read_bytes()
        combat_path = combat.relative_to(dest).as_posix()
        if sha(original) != json.loads((base/'manifest.json').read_bytes())[combat_path]:
            raise ValueError('changed parent combat module')
        corrected, reaction_evidence = reaction_rules(original)
        adv = dest/'adventure'
        actions = trial/'actions.mjs'
        actions_bytes, skill_evidence = skill_checks(actions.read_bytes())
        actions.write_bytes(actions_bytes)
        write(adv/'skill-check-rules.json', encode(skill_evidence))
        combat.write_bytes(combat_steps(corrected))
        write_reaction_evidence(dest, combat, reaction_evidence)
        actors.write_bytes(observed_actor(actors.read_bytes()))
        shutil.copyfile(HERE/'battle-observations.mjs', trial/'battle-observations.mjs')
        for name in ('battle_clock.mjs', 'battle_operations.mjs', 'visible_arena.mjs'):
            shutil.copyfile(HERE/name, adv/name)
        # Bind the operation to this exact rule record, not an unverified label.
        rules = list(parent.source_rows('5etools-src/data/actions.json', 'action', lambda r: r['name']=='Study'))
        if len(rules)!=1 or rules[0]['time'] != [dict(number=1,unit='action')]:
            raise ValueError('unreviewed Study action rule')
        raw_rules=json.loads((ROOT/'5etools-src/data/actions.json').read_bytes())['action']
        study=raw_rules[int(rules[0]['ref']['pointer'].split('/')[-1])]
        if not any('Investigation|XPHB' in json.dumps(e) and 'ciphers' in json.dumps(e) for e in study['entries']):
            raise ValueError('unreviewed cipher check rule')
        write(adv/'operation_rules.mjs', ('export const studyRule=Object.freeze('+json.dumps(rules[0]['ref'])+');\n').encode())
        write(adv/'session.mjs', session_clock((HERE/'session.mjs').read_bytes()))
        rel = os.path.relpath(trial, adv).replace(os.sep, '/')
        modules = [('Actor', 'actors'), ('Day', 'actions'), ('advanceBarbs', 'barbs'),
                   ('battle,battleSteps,enemy,readyCombat', 'combat'), ('observeDuring', 'battle-observations')]
        write(adv/'native-battle.mjs', ''.join(f'export {{{names}}} from "{rel}/{module}.mjs";\n' for names,module in modules).encode())
        packet.update(edition=EDITION, paymentEdition=base.name, originalCombat=sha(original),
                      combatPath=combat_path, battleProducer=sha(Path(__file__).read_bytes()), reactionRules=REACTION_EVIDENCE)
        (dest/'packet.json').write_bytes(encode(packet))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        address = sha(manifest)
        write(dest/'manifest.json', manifest)
        if tree(base) != frozen:
            raise RuntimeError('modified parent edition')
        out = work/address
        if out.exists():
            if tree(out) != tree(dest):
                raise ValueError('damaged edition or address collision')
        else:
            dest.rename(out)
        return out


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--work', type=Path, required=True)
    cli.add_argument('--pick', action='append', required=True)
    cli.add_argument('--variant', choices=['same','related','selective'], default='same')
    cli.add_argument('--paid', action='store_true')
    args = cli.parse_args()
    print(build(args.work, args.pick, variant=args.variant, paid=args.paid))
