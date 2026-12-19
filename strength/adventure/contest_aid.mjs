// Rescuing an ally consumes the same time and slots as the rest of the day.
// A quiet wait after clearing B13 is not an automatic Short Rest.
import assert from 'node:assert/strict';
import { payments } from './contest_actions.mjs';

export function care(h, access) {
  const { member, channelFree, leaseFor, able, clock, nightAt, action, operation, heal } = h;
  const { current, world, step, charges } = access;
  let aid = null,
    treating = null;
  function patient(id, mode) {
    if (!treating || treating.id !== id || !channelFree(id, mode === 'heal' ? 'bonus' : 'main')) return [];
    const b = current();
    const queue = b
      .present()
      .filter((v) => !v.hp && !v.actor.dead)
      .sort(
        (x, y) =>
          Number(x.actor.stable) - Number(y.actor.stable) ||
          Number(y.actor.slots.length > 0) - Number(x.actor.slots.length > 0),
      );
    if (mode === 'check') {
      const target = queue.find((t) => !t.actor.stable && b.distance(treating, t) <= 5);
      return target ? [{ target: target.id }] : [];
    }
    const target = queue.find((t) => b.distance(treating, t) <= 60 && b.eyes(treating, t));
    if (!target) return [];
    return payments(member(id))
      .filter((o) => o.claim.spell === 'Healing Word')
      .sort((a, c) => a.claim.rank - c.claim.rank)
      .slice(0, 1)
      .map((x) => ({ target: target.id, claim: x.claim }));
  }
  const ledger = [];
  function medicine(id) {
    const m = member(id);
    return m.actor.p.mod.Medicine;
  }
  const help = action(
    'contest-aid',
    'XPHB:stabilizing-a-character',
    (o) => patient(o.actorId, 'check'),
    (ctx) => {
      const b = current(),
        u = b.by(aid.to);
      assert.ok(u.hp === 0 && !u.actor.stable && !u.actor.dead && b.distance(b.by(aid.from), u) <= 5);
      const mod = medicine(aid.from),
        face = b.roll('Medicine/' + aid.from, 20);
      assert.ok(Number.isInteger(mod));
      return { ok: true, apply: true, payload: { mod, face } };
    },
    (ctx, { payload: { mod, face } }) => {
      const a = member(aid.to).actor;
      if (face + mod >= 10) {
        a.stable = true;
        a.failures = a.successes = 0;
      }
      ledger.push([clock(), 'medicine', aid.from, aid.to, face, mod, a.stable, ctx.actionId]);
      aid = null;
    },
  );
  const healing = operation('contest-heal', 'XPHB:healing-word', {
    propose: (o) => patient(o.actorId, 'heal'),
    precheck(o, d) {
      assert.ok(
        o.actorId === aid.from &&
          d.target === aid.to &&
          channelFree(o.actorId, 'bonus') &&
          aid.claim.spell === 'Healing Word',
      );
      return {
        channel: 'bonus',
        duration: 0,
        occupancy: 0,
        turn: leaseFor(o.actorId).token,
        payment: { timing: 'start', claim: aid.claim },
      };
    },
    resolve(ctx) {
      const b = current(),
        a = b.by(aid.to);
      assert.ok(
        ctx.paid &&
          a.hp === 0 &&
          !a.actor.dead &&
          b.eyes(b.by(aid.from), a) &&
          b.distance(b.by(aid.from), a) <= 60,
      );
      return { ok: true, apply: true };
    },
    apply(ctx) {
      const b = current(),
        a = b.by(aid.to),
        m = member(aid.from);
      const ds = b.dice('aid/' + aid.from, 2 * aid.claim.rank, 4);
      m.actor.bonus = false;
      const restored = heal(a.actor, b.sum(ds) + m.actor.p.prime);
      assert.ok(restored > 0 && a.hp === restored);
      ledger.push([clock(), 'heal', aid.from, aid.to, ds, restored, ctx.actionId]);
      charges.push([clock(), aid.from, 'Healing Word', aid.claim.rank, 'bonus', ctx.actionId]);
      aid = null;
    },
  });
  function recover(s, order, remaining) {
    const b = current(),
      waits = new Map();
    const wounded = () => b.present().filter((u) => !u.hp && !u.actor.dead);
    function due() {
      for (const u of wounded())
        if (u.actor.stable && !waits.has(u.id)) {
          const hours = b.roll('recovery/' + u.id, 4);
          const at = clock() + 3600 * hours;
          waits.set(u.id, at);
          ledger.push([clock(), 'stable', u.id, hours, at]);
        }
    }
    due();
    for (let i = 0; i < 9 && wounded().length; i++) {
      if (i && clock() + 6 >= nightAt) return false;
      if (i) s.session.advanceTo(clock() + 6);
      for (const u of i ? order : remaining) {
        if (!u.pc || u.escaped || u.actor.dead || !wounded().length) continue;
        if (!u.hp && !u.actor.stable) {
          world(() => b.start(u));
          due();
        }
        if (!u.hp || s.session.nextOwnTurnAt(u.id) > clock()) continue;
        treating = u;
        step(s, u.id, (v) => {
          const choice =
            v.attempts.find((t) => t.adapterId === healing.id) ??
            v.attempts.find((t) => t.adapterId === help.id);
          if (!choice) return null;
          aid = { from: u.id, to: choice.target, claim: choice.claim };
          return choice;
        });
        treating = null;
        assert.equal(aid, null);
        due();
      }
      if (
        wounded().every((t) => t.actor.stable) &&
        !b
          .alive()
          .some((t) => t.actor.prepared.has('Healing Word') && t.actor.slots.reduce((a, n) => a + n, 0) > 1)
      )
        break;
    }
    if (wounded().some((t) => !t.actor.stable)) return false;
    for (const [id, at] of [...waits].sort((a, c) => a[1] - c[1])) {
      const u = b.by(id);
      if (u.hp || u.actor.dead) continue;
      if (at >= nightAt) return false;
      s.session.advanceTo(at);
      world(() => {
        assert.ok(u.actor.stable);
        assert.equal(heal(u.actor, 1), 1);
        ledger.push([clock(), 'awake', id]);
      });
    }
    return b.present().every((u) => able(u.id));
  }
  return { help, healing, ledger, recover };
}
