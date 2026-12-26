// Paired shore care. Take the same walk, allow the same time, and do not
// read the damage that would be suffered on a later visit.
import assert from 'node:assert/strict';
import { isDeepStrictEqual as same } from 'node:util';
import { payments } from './contest_actions.mjs';
import { stream } from './contest_rounds.mjs';
import { way, hearing } from './treasury_track.mjs';
const W = 'wizard',
  B = 'warlock',
  ref = '5etools-src/data/spells/spells-xphb.json#/spell/180';
export function treatment(h) {
  const { clock, member, leaseFor, able, at, channelFree, seed } = h;
  const a = (id) => member(id).actor,
    random = stream(seed);
  let on = false,
    hit = null;
  const offer = (o) => {
    if (
      !on ||
      hit ||
      o.actorId !== B ||
      !leaseFor(B) ||
      !channelFree(B, 'bonus') ||
      a(W).hp >= a(W).p.hp ||
      ![B, W].every((id) => at(id) === 'trail-65' && able(id))
    )
      return [];
    return payments(member(B))
      .filter(
        (x) =>
          x.claim.spell === 'Healing Word' && x.channel === 'bonus' && x.claim.rank === h.situation.treat,
      )
      .map((x) => ({ ...x, target: W }));
  };
  const gift = h.operation('wing-mend', ref, {
    propose: offer,
    precheck(o, d) {
      assert.ok(offer(o).some((x) => same(x, h.clean(d))));
      return {
        channel: 'bonus',
        duration: 0,
        occupancy: 0,
        turn: leaseFor(B).token,
        payment: { timing: 'start', claim: d.claim },
      };
    },
    resolve(ctx) {
      assert.ok(ctx.paid && ctx.attempt.target === W && at(W) === at(B));
      return {
        ok: true,
        apply: true,
        payload: Array.from({ length: 2 * ctx.attempt.claim.rank }, () => random('wing/treat', 4)),
      };
    },
    apply(ctx, { payload: dice }) {
      const before = a(W).hp,
        mod = a(B).p.prime;
      a(B).bonus = false;
      h.heal(
        a(W),
        dice.reduce((v, d) => v + d, mod),
      );
      hit = {
        at: clock(),
        id: ctx.actionId,
        rank: ctx.attempt.claim.rank,
        before,
        after: a(W).hp,
        dice,
        mod,
        voice: hearing(seed, at(B), 'mend'),
      };
      assert.ok(!hit.voice.heard);
    },
  });
  function run(s) {
    const mark = s.session.audit().length;
    const start = clock(),
      before = [...a(B).slots],
      hp = a(W).hp;
    const walk = (path) => {
      for (const site of path)
        for (const id of [W, B]) {
          s.sceneTurn(id, (v) => v.attempts.find((x) => x.adapterId === 'move' && x.to === site));
          assert.equal(at(id), site);
        }
    };
    walk(way.slice(1));
    on = true;
    s.sceneTurn(B, (v) => v.attempts.find((x) => x.adapterId === gift.id));
    on = false;
    assert.equal(!!hit, !!h.situation.treat);
    s.session.advanceTo(s.session.nextOwnTurnAt(B));
    walk([...way].reverse().slice(1));
    s.session.advanceTo(Math.max(...[B, W].map((x) => s.session.nextOwnTurnAt(x))));
    const log = s.session.audit().slice(mark);
    assert.deepEqual(s.session.assessment().executionFaults, []);
    return {
      start,
      before,
      hit,
      hp,
      end: clock(),
      newHP: a(W).hp,
      after: [...a(B).slots],
      focus: a(B).con,
      path: log
        .filter((e) => e.type === 'completion' && e.adapterId === 'move')
        .map((e) => [e.at, e.actorId, e.declaration.to]),
      payments: log
        .filter((e) => e.type === 'payment')
        .map((e) => [
          e.actionId,
          e.at,
          e.actorId,
          e.accepted,
          e.before[e.actorId].state.slots,
          e.after[e.actorId].state.slots,
        ]),
    };
  }
  return { adapters: [gift], run };
}
