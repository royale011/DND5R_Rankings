"""Edition-local corrections to the reviewed Cold Actor and casting IO."""
from . import life_rules
from .live_pilot import sha
from .native_edition import once

PINS = {
    'Actor': 'b6e79d74daae674ab6ecad6deea60b9ff8d76ed6fab73b3955b8412d9a13376a',
    'payment': '69cfa3d9c3b5db7fe57bae8cc7e3f34b4808f094e98a14813219ff92a6d29fc0',
    'healing': 'a612fe03dba5967c8621b93d25a7abd7b57936d1015e134835c28a769e92e48a',
}

# Private bridge; nothing from a declaration can create a trigger. Cast
# enumeration and commit both consult this same synchronous scope. The scope is
# not a substitute for range, sight, components or an available reaction.
HOOK = b'''const active = new WeakMap();
export function atTrigger(actor, context, operation) {
  if (active.has(actor)) throw Error('nested controlled trigger');
  active.set(actor, context);
  try { return operation(); } finally { active.delete(actor); }
}
export function allowsReaction(actor, spell) {
  return active.get(actor)?.spell === spell && actor.react && !actor.dead && actor.hp > 0 &&
    !actor.incapacitated && !actor.special?.incapacitated;
}
export const concentration = (actor, amount) => active.get(actor)?.concentration?.(amount);
'''


def transform(actor, payment, healing):
    for name, raw in zip(PINS, (actor, payment, healing), strict=True):
        if sha(raw) != PINS[name]:
            raise ValueError(f'unreviewed controlled {name} input: {sha(raw)}')
    actor = life_rules.actor(actor)
    save = b'barbsTest(this,dice,Math.min(30,Math.max(10,Math.floor(amount/2))),this.p.save[2])'
    actor = once(actor, save, b'(controlledCon(this,amount) ?? ' + save + b')')
    actor = b"import {concentration as controlledCon} from '../../../../adventure/controlled-trigger.mjs';\n" + actor
    payment = once(payment, b'      if(!unit){', b'''      const reacting=base.unit==='reaction'&&base.number===1&&route==='slot'&&allowsReaction(a,spell);
      const offTurn=reacting&&!a.special.onTurn;
      if(!unit&&!reacting){''')
    payment = once(payment, b'const duration=base.number*unit+extraSeconds;',
                   b'const duration=reacting?0:base.number*unit+extraSeconds;')
    payment = once(payment, b"const channel=cast.timing", b"const channel=reacting?'reaction':cast.timing")
    payment = once(payment, b"ritual:route==='ritual',material:true", b"ritual:route==='ritual',material:true,offTurn")
    payment = once(payment, b'      if(!a.pay(c.spell,[c.route,c.rank]))return false;', b'''      const priorOwnSlot=a.slotTurn;
      if(c.channel==='reaction'&&!allowsReaction(a,c.spell))return false;
      if(!a.pay(c.spell,[c.route,c.rank]))return false;
      if(c.channel==='reaction'){
        a.react=false;
        if(!a.special.onTurn)a.slotTurn=priorOwnSlot;
      }''')
    payment = b"import {allowsReaction} from './controlled-trigger.mjs';\n" + payment
    return actor, payment
