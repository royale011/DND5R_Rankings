// Only a failed check can spend the die. A later observer's Perception
// is not a second check made by the Guide.
import assert from 'node:assert/strict';
import { face } from './cove_attention.mjs';
const bard = 'warlock',
  recipient = 'rogue',
  ref = 'XPHB:5etools-src/data/class/class-bard.json#/classFeature/28';
export function spendOn(plan, skill, attempt, passed) {
  assert.ok(['first', 'tools', 'reserve'].includes(plan));
  if (passed) return false;
  if (skill === 'Tools') return true;
  if (skill !== 'Stealth') return false;
  return plan === 'first' || (plan === 'reserve' && attempt === 2);
}
export function encouragement({ seed, plan, clock, at, able, member, action, leaseFor, channelFree }) {
  const m = member(bard),
    giver = m.actor;
  const grant = m.sourceInventory.find(
    (g) => g.resource === 'Bardic Inspiration' && g.sourceRef.sourceId === ref,
  );
  let gift = null,
    pending = null;
  const count = { Stealth: 0, Tools: 0 };
  const available = () =>
    !gift &&
    grant &&
    giver.inspire > 0 &&
    giver.p.level === 10 &&
    giver.p.inspire === 10 &&
    at(bard) === 'cove' &&
    at(recipient) === 'cove' &&
    able(bard) &&
    able(recipient);
  // Before the Guide hides, allies at the staging point can see and hear one
  // another. No one in this opening has previously received an inspiration die.
  const encourage = action(
    'west-inspire',
    ref,
    (o) =>
      o.actorId === bard && available() && leaseFor(bard) && channelFree(bard, 'bonus') && giver.bonus
        ? [{ channel: 'bonus', target: recipient }]
        : [],
    (ctx) => {
      assert.ok(available() && ctx.attempt.target === recipient && ctx.actorId === bard);
      return { ok: true, apply: true };
    },
    (ctx) => {
      assert.ok(available() && !giver.bonus);
      const before = giver.inspire;
      giver.inspire--;
      gift = {
        token: ctx.actionId,
        at: clock(),
        until: clock() + 3600,
        who: bard,
        target: recipient,
        before,
        after: giver.inspire,
        die: giver.p.inspire,
        source: grant.sourceRef.sourceId,
        spent: null,
      };
    },
  );
  function modify(roll) {
    if (
      !gift ||
      gift.spent ||
      clock() >= gift.until ||
      roll.actorId !== recipient ||
      !Object.hasOwn(count, roll.skill)
    )
      return roll;
    const n = ++count[roll.skill];
    if (!spendOn(plan, roll.skill, n, roll.passed)) return roll;
    assert.ok(!pending && roll.total < roll.dc);
    const die = face(seed, 'inspiration/' + roll.skill, n, gift.die);
    pending = {
      at: clock(),
      skill: roll.skill,
      attempt: n,
      original: roll.total,
      dc: roll.dc,
      die,
      total: roll.total + die,
    };
    return { ...roll, inspiration: die, total: pending.total, passed: pending.total >= roll.dc };
  }
  function complete(actor, kind, id) {
    if (!pending) return;
    assert.ok(
      actor === recipient &&
        clock() === pending.at &&
        !gift.spent &&
        kind === (pending.skill === 'Tools' ? 'unlock' : 'hide'),
    );
    gift.spent = { ...pending, action: id };
    pending = null;
  }
  return {
    encourage,
    modify,
    complete,
    summary() {
      assert.ok(gift && !pending && giver.inspire === gift.after);
      return structuredClone(gift);
    },
  };
}
