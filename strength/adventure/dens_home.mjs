// The Bard is returning to the square personally vacated on the shore.
// No one has acquired a bearing, a gem, or fresh knowledge of the dragon.
import assert from 'node:assert/strict';
import { isDeepStrictEqual as same } from 'node:util';
import { stream } from './contest_rounds.mjs';
import { track, zones, source, data, toFeet, footprint, near } from './dens_board.mjs';
import { pointAt, early } from './dens_inbound.mjs';
import { chase } from './dens_foes.mjs';
const B = 'warlock',
  home = 'cove',
  spell = 'Dimension Door';
const ref = '5etools-src/data/spells/spells-xphb.json#/spell/99';
export const backEdges = [17, 30].map((i) => ({
  id: zones[i] + '>' + home,
  from: zones[i],
  to: home,
  sourceRef: source,
}));
export function rescue(h, world) {
  const { member, at, able, clock, leaseFor, channelFree, rule, seed } = h;
  const a = () => member(B).actor,
    die = stream(seed);
  let ready = false,
    jump = null,
    i = null;
  const moves = [];
  const glance = h.action(
    'dens-glance',
    source,
    (o) => {
      if (
        o.actorId !== B ||
        h.situation.response !== 'look' ||
        moves.length >= 2 ||
        a().con !== 'Polymorph' ||
        !leaseFor(B)
      )
        return [];
      const from = 17 - moves.length,
        to = 33 - from;
      const t = leaseFor(B);
      if (at(B) !== zones[from] || t.moved + 5 > t.movement) return [];
      return [{ channel: 'movement', to: zones[to] }];
    },
    (ctx) => ({ ok: true, apply: true, effects: [h.moveEffect([B], at(B), ctx.attempt.to)] }),
    (ctx) => {
      const t = leaseFor(B),
        from = 17 - moves.length,
        to = 33 - from;
      assert.equal(rule.cost(pointAt(from, true), pointAt(to, true), t.diagonal ?? 0).feet, 5);
      assert.deepEqual(early(rule, to), []);
      t.moved += 5;
      moves.push([from, to, clock(), ctx.actionId, t.moved, t.movement]);
    },
  );
  function offer(o) {
    if (
      !ready ||
      jump ||
      o.actorId !== B ||
      !leaseFor(B) ||
      !channelFree(B, 'main') ||
      !able(B) ||
      at(B) !== zones[i] ||
      a().con ||
      a().temp ||
      !a().prepared.has(spell)
    )
      return [];
    const m = member(B);
    const grant = m.sourceInventory.find(
      (t) =>
        t.resource === spell &&
        t.families?.includes('slot') &&
        t.printRef?.path + '#' + t.printRef?.pointer === ref,
    );
    if (!grant) return [];
    const claim = { spell, route: 'slot', grantId: grant.grantId };
    const choices = m.io
      .enumerate({ actorId: B, claim }, m.io.snapshot())
      .filter((x) => x.cost.channel === 'main' && x.cost.duration === 6)
      .sort((x, y) => x.cost.rank - y.cost.rank);
    if (!choices.length || rule.distance(track[i], track.at(-1)) > 500) return [];
    return [{ to: home, claim: { ...claim, rank: choices[0].cost.rank } }];
  }
  const leave = h.operation('dens-return', ref, {
    propose: offer,
    precheck(o, d) {
      assert.ok(offer(o).some((v) => same(v.claim, d.claim) && d.to === home));
      return {
        channel: 'main',
        duration: 0,
        occupancy: 0,
        turn: leaseFor(B).token,
        payment: { timing: 'start', claim: d.claim },
      };
    },
    resolve(ctx) {
      assert.ok(ctx.paid);
      return { ok: true, apply: true, effects: [{ ...h.moveEffect([B], at(B), home), mode: 'teleport' }] };
    },
    apply(ctx) {
      jump = {
        at: clock(),
        id: ctx.actionId,
        rank: ctx.attempt.claim.rank,
        start: track[i],
        to: track.at(-1),
        feet: rule.distance(track[i], track.at(-1)),
      };
    },
  });
  function run(s, probe) {
    const log = [],
      pos = data.sentries.map(toFeet);
    i = probe.i;
    assert.ok(probe.join && [17, 30].includes(i) && at(B) === zones[i] && a().hp === probe.hp);
    if (probe.join.first) {
      for (const [k, start] of pos.entries()) {
        if (!a().hp) break;
        const last = track.findIndex((_, j) => j >= i && j <= probe.join.i && early(rule, j).includes(k));
        if (last < 0) continue;
        const vacant = new Set(footprint(pos[1 - k], 2).map(String));
        const trail =
          h.situation.response !== 'stay'
            ? chase(rule, start, 2, pointAt(last, true), 5, 40, vacant, 'plant')
            : null;
        if (trail) {
          assert.ok(!trail.cut);
          pos[k] = trail.cells.at(-1);
        }
        const p = pointAt(i, !!a().temp);
        const row = { k, last, trail, p, at: clock(), hit: null };
        log.push(row);
        if (!near(rule, pos[k], 2, p, 60)) continue;
        const mod = a().temp ? -1 : a().p.save[2];
        const d = die('owl/reply/' + k + '/save', 20);
        const ds = Array.from({ length: 8 }, () => die('owl/reply/' + k + '/damage', 6));
        const poison = d + mod < 15,
          amount = Math.floor(ds.reduce((a, b) => a + b, 0) / (poison ? 1 : 2));
        row.hit = { d, ds, mod, amount, poison, before: a().hp, temp: a().temp };
        world(() => {
          a().con = null;
          a().hit(amount, { die: (n) => die('owl/reply/' + k + '/hit', n) });
        });
        row.hit.after = a().hp;
      }
    }
    const seen = probe.outcome === 'view';
    if (able(B)) {
      // End the form deliberately only if the blows have not done so.
      if (a().temp)
        world(() => {
          assert.equal(a().con, 'Polymorph');
          a().temp = 0;
          a().con = null;
        });
      ready = true;
      s.sceneTurn(B, (v) => v.attempts.find((x) => x.adapterId === leave.id));
      assert.ok(jump && at(B) === home);
    }
    assert.deepEqual(s.session.assessment().executionFaults, []);
    return {
      moves,
      seen,
      log,
      jump,
      at: clock(),
      hp: a().hp,
      where: at(B),
      after: [...a().slots],
      rankEligible: false,
    };
  }
  return {
    adapters: [leave, glance],
    run,
    inspect: (v) => v.attempts.find((x) => x.adapterId === glance.id),
  };
}
