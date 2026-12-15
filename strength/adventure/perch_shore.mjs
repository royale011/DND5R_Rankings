// A fallen passenger arrives at a separate safe square. Spend real turns
// on Death Saves, Medicine, Healing Word and any transfer of the gem.
import assert from 'node:assert/strict';
import { stream } from './contest_rounds.mjs';
import { faces } from './reach_contact.mjs';
import { payments } from './contest_actions.mjs';
const bard = 'warlock',
  guide = 'rogue',
  guard = 'cleric',
  wizard = 'wizard',
  room = 'cove',
  gem = 'B13-gem';
const ref = 'XPHB:stabilizing-a-character';
export function dock(h, world, current) {
  const { at, member, holder, able, channelFree, clock, leaseFor } = h;
  const roll = stream(h.seed),
    patient = member(guide).actor;
  const care = [];
  let active = null;
  const read = () => [patient.hp, !!patient.dead, !!patient.stable, patient.successes, patient.failures];
  const danger = () => !patient.hp && !patient.dead && !patient.stable;
  const here = (id) => active === id && able(id) && at(id) === room && at(guide) === room;
  const treat = h.action(
    'perch-aid',
    ref,
    (o) => (here(o.actorId) && danger() && channelFree(o.actorId, 'main') ? [{}] : []),
    (ctx) => ({
      ok: true,
      apply: true,
      payload: {
        die: roll('shore/medicine/' + ctx.actorId + '/' + guide, 20),
        mod: member(ctx.actorId).actor.p.mod.Medicine,
      },
    }),
    (ctx, r) => {
      const { die, mod } = r.payload;
      assert.ok(Number.isInteger(mod));
      const before = read();
      if (die + mod >= 10) {
        patient.stable = true;
        patient.failures = 0;
        patient.successes = 0;
      }
      care.push([clock(), ctx.actorId, 'medicine', die, mod, before, read(), ctx.actionId]);
    },
  );
  const transfer = h.action(
    'perch-cargo',
    ref,
    (o) =>
      o.actorId === wizard &&
      here(wizard) &&
      channelFree(wizard, 'main') &&
      !patient.hp &&
      !danger() &&
      holder(gem) === guide &&
      h.freeHand(wizard) &&
      h.day.canLoad(wizard, gem)
        ? [{ item: gem }]
        : [],
    () => ({
      ok: true,
      apply: true,
      effects: [{ kind: 'custody', entityId: gem, fromHolder: guide, toHolder: wizard, at: room }],
    }),
    (ctx) => {
      h.refresh();
      care.push([clock(), wizard, 'cargo', gem, ctx.actionId]);
    },
  );
  const spells = () =>
    here(bard) &&
    channelFree(bard, 'bonus') &&
    !patient.hp &&
    !patient.dead &&
    member(bard).actor.con !== 'Invisibility'
      ? payments(member(bard))
          .filter((o) => o.claim.spell === 'Healing Word')
          .sort((a, b) => a.claim.rank - b.claim.rank)
      : [];
  const spell = h.operation('perch-word', 'XPHB:healing-word', {
    propose: (o) => (o.actorId === bard ? spells() : []),
    precheck(o, d) {
      const choice = spells().find(
        (t) => t.claim.rank === d.claim.rank && t.claim.grantId === d.claim.grantId,
      );
      assert.ok(choice && o.actorId === bard);
      return {
        channel: 'bonus',
        duration: 0,
        occupancy: 0,
        turn: leaseFor(bard).token,
        payment: { timing: 'start', claim: choice.claim },
      };
    },
    resolve(ctx) {
      assert.ok(ctx.paid && here(bard) && !patient.hp && !patient.dead);
      return {
        ok: true,
        apply: true,
        payload: {
          dice: Array.from({ length: ctx.attempt.claim.rank * 2 }, () => roll('perch/word', 4)),
        },
      };
    },
    apply(ctx, { payload }) {
      const m = member(bard).actor;
      m.bonus = false;
      const before = read();
      const amount = h.heal(
        patient,
        payload.dice.reduce((a, x) => a + x, m.p.prime),
      );
      assert.ok(amount === patient.hp && patient.hp > 0);
      care.push([clock(), bard, 'word', payload.dice, m.p.prime, before, read(), ctx.actionId]);
    },
  });
  function resolve(s) {
    if (patient.hp) return care;
    assert.ok(!patient.dead && [guide, bard, guard, wizard].every((id) => at(id) === room));
    const b = current();
    const order = b.order
      .filter((o) => ['guide', 'pilot'].includes(o.role))
      .map((o) => ({ ...o, id: o.role === 'guide' ? guide : bard }));
    for (const id of [wizard, guard]) {
      const face = faces(h.seed, id === guard ? 'guard' : 'second');
      order.push({ id, face, total: face + member(id).actor.p.stat[1], index: order.length + 2 });
    }
    order.sort((a, b) => b.total - a.total || a.index - b.index);
    care.push([clock(), 'arrival', order.map((x) => [x.id, x.total]), read()]);
    for (let i = 0; i <= 7; i++) {
      if (i) s.session.advanceTo(clock() + 6);
      const todo = i ? order : order.slice(order.findIndex((q) => q.id === bard) + 1);
      for (const { id } of todo) {
        if (id === guide) {
          if (danger()) {
            const n = b.round + i,
              die = roll(n + '/' + id + '/' + id + '/death', 20);
            world(() => {
              const before = read();
              patient.deathSave({ die: () => die });
              care.push([clock(), id, 'save', die, n, before, read()]);
            });
          }
          continue;
        }
        if (!able(id) || s.session.nextOwnTurnAt(id) > clock()) continue;
        if (patient.hp) break;
        active = id;
        if (id === bard && !patient.dead && member(bard).actor.con === 'Invisibility')
          world(() => {
            member(bard).actor.con = '';
            care.push([clock(), bard, 'release']);
          });
        if (danger() || (id === bard && !patient.dead) || (id === wizard && holder(gem) === guide)) {
          s.sceneTurn(id, (v) =>
            ['perch-word', 'perch-aid', 'perch-cargo']
              .map((k) => v.attempts.find((x) => x.adapterId === k))
              .find(Boolean),
          );
        }
        active = null;
      }
      if (patient.hp || (!danger() && holder(gem) !== guide && (patient.dead || i >= 1))) break;
    }
    assert.ok(!danger());
    return care;
  }
  return { adapters: [treat, spell, transfer], resolve };
}
