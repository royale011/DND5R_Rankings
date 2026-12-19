// A living scout cannot borrow the Wizard's view or time. End at the
// first glimpse of the far doorway, interruption, or loss of the form.
import assert from 'node:assert/strict';
import { stream } from './contest_rounds.mjs';
import { approach } from './treasury_approach.mjs';
import { way, hearing } from './treasury_track.mjs';
import { source, zones, track, data, toFeet, cove, door, beyond, near, clear } from './dens_board.mjs';
const B = 'warlock',
  G = 'rogue';
const posts = [
  [52, 53],
  [52, 54],
  [53, 54],
  [54, 54],
  [54, 53],
  [55, 53],
  [54, 52],
].map(toFeet);
const fungus = data.sentries.map(toFeet);
const ledge = [160, 90, 0];
export const pointAt = (i, owl) => [...track[i].slice(0, 2), owl && i < 51 ? 5 : 0];
export function early(rule, i) {
  const p = pointAt(i, true);
  return fungus.map((v, k) => (near(rule, v, 2, p, 60) ? k : -1)).filter((k) => k >= 0);
}
export function order(faces, enemy, mode) {
  const hero = (mode === 'surprise' ? Math.min(...faces) : faces[0]) + 1;
  return { hero, foe: enemy + 4, first: hero > enemy + 4 };
}
export function explore(h, world, recon) {
  const { clock, at, member, leaseFor, rule, seed, channelFree } = h;
  const arm = h.situation.probe,
    owl = arm !== 'invisible',
    die = stream(seed);
  const a = () => member(B).actor,
    t = () => leaseFor(B);
  let active = false,
    dc = null,
    i = cove,
    outcome = null,
    join = null,
    bomb = null,
    heard = null,
    signal = null;
  const lives = approach(rule, seed, track.slice(door - 1).reverse(), cove - door);
  const hides = [],
    legs = [],
    turns = [];
  const hide = h.action(
    'dens-cover',
    source,
    (o) =>
      active &&
      o.actorId === B &&
      t() &&
      channelFree(B, 'main') &&
      at(B) === 'cove' &&
      !dc &&
      hides.length < 2
        ? [{}]
        : [],
    () => ({ ok: true, apply: true }),
    (ctx) => {
      const roll = die('inbound/cover', 20),
        mod = owl ? 5 : a().p.mod.Stealth;
      if (roll + mod >= 15) dc = roll + mod;
      hides.push([ctx.actionId, clock(), roll, mod, dc]);
    },
  );
  const step = () => rule.cost(pointAt(i, owl), pointAt(i - 1, owl), t().diagonal ?? 0);
  const walk = h.action(
    'dens-explore',
    source,
    (o) => {
      if (
        !active ||
        o.actorId !== B ||
        !t() ||
        !dc ||
        outcome ||
        i <= 2 ||
        at(B) !== zones[i] ||
        step().feet > t().movement - t().moved
      )
        return [];
      return [{ channel: 'movement', to: zones[i - 1] }];
    },
    () => ({ ok: true, apply: true, effects: [h.moveEffect([B], zones[i], zones[i - 1])] }),
    (ctx) => {
      const cost = step();
      t().moved += cost.feet;
      t().diagonal = cost.carry;
      i--;
      legs.push([i, clock(), ctx.actionId, cost.feet, cost.carry, t().moved]);
      if (i > door) outcome = lives.visit(cove - i, clock(), true, dc, !owl);
      if (i <= door && i >= 51) {
        const p = pointAt(i, owl);
        const radius = 5 * (die('inbound/hear/' + i, 6) + die('inbound/hear/' + i, 6));
        for (const [j, g] of posts.entries()) {
          if (!clear(g, p)) continue;
          const heard = rule.distance(g, p) <= radius;
          const watching = arm === 'lookout' && j === 6 && owl;
          if (watching || ((owl || heard) && dc <= (j === 6 ? 16 : j >= 4 ? 14 : 11))) {
            signal = { i, j, radius, heard, watching };
            outcome = 'B6';
            break;
          }
        }
        if (!outcome && !owl && i === 51) outcome = 'no-light';
      }
      if (owl && i <= beyond && !join) {
        const seen = early(rule, i);
        if (seen.length) {
          const faces = [die('inbound/hero', 20), die('inbound/hero', 20)],
            enemy = die('inbound/foe', 20);
          join = { i, at: clock(), seen, faces, enemy, ...order(faces, enemy, arm) };
        }
      }
      if (owl && i < beyond && clear(pointAt(i, owl), ledge) && rule.distance(pointAt(i, owl), ledge) <= 120)
        outcome = 'view';
    },
  );
  function intercept() {
    const seen = early(rule, i);
    if (!seen.length) return;
    const save = die('inbound/save', 20),
      damage = Array.from({ length: 8 }, () => die('inbound/damage', 6));
    const value = Math.floor(damage.reduce((r, v) => r + v, 0) / (save - 1 >= 15 ? 2 : 1));
    const u = a();
    assert.ok(u.temp === 1 && u.con === 'Polymorph' && value > 1);
    bomb = { at: clock(), i, who: seen[0], save, damage, value, before: u.hp, poison: save - 1 < 15 };
    world(() => {
      // All possible hits exhaust the form. No extra concentration save
      // can preserve it and we never carry the Owl forward into another turn.
      u.con = null;
      u.hit(value, { die: (n) => die('inbound/hit', n) });
    });
    assert.equal(u.temp, 0);
    outcome = 'reverted';
  }
  function run(s, first) {
    assert.ok(!active && first.stop === 'returned' && first.log.opened);
    const start = s.session.audit().length,
      before = [...a().slots];
    const use = (id, ok = () => true) => {
      let used = false;
      s.sceneTurn(B, (v) => {
        if (used) return;
        const d = v.attempts.find((x) => x.adapterId === id && ok(x));
        if (d) used = true;
        return d;
      });
      assert.ok(used, id);
    };
    s.session.advanceTo(Math.max(clock(), s.session.nextOwnTurnAt(G)));
    s.execute(G, 'show-approach');
    world(() => {
      a().con = null;
      h.hidden.delete(G);
    });
    for (const site of way.slice(1)) use('move', (v) => v.to === site);
    use('prepare-reconnaissance', (q) => q.claim.spell === (owl ? 'Polymorph' : 'Invisibility'));
    heard = hearing(seed, at(B), 'probe');
    assert.ok(!heard.heard);
    for (const site of [...way].reverse().slice(1)) use('move', (v) => v.to === site);
    active = true;
    while (!dc && hides.length < 2) use('dens-cover');
    if (!dc) outcome = 'declined';
    while (!outcome) {
      const from = i,
        combat = !!join;
      s.sceneTurn(B, (v) => {
        if (outcome || (!combat && join)) return;
        return (
          v.attempts.find((d) => d.adapterId === walk.id) ?? v.attempts.find((d) => d.adapterId === 'dash')
        );
      });
      const record = s.turns().at(-1);
      turns.push([clock(), from, i, record.moved, record.movementBudget]);
      assert.ok(i < from && clock() < recon.read().cast.until);
      if (join && !outcome && (!join.first || combat)) {
        if (!join.first) s.session.advanceTo(s.session.nextOwnTurnAt(B));
        intercept();
      }
    }
    assert.deepEqual(s.session.assessment().executionFaults, []);
    const actions = s.session
      .audit()
      .slice(start)
      .filter((e) => e.type === 'completion' && [G, B].includes(e.actorId))
      .map((e) => [e.at, e.actionId, e.adapterId, e.declaration.to ?? null]);
    return {
      outcome,
      i,
      at: clock(),
      where: at(B),
      after: [...a().slots],
      hp: a().hp,
      temp: a().temp,
      con: a().con || null,
      before,
      reported: recon.read(),
      heard,
      join,
      bomb,
      signal,
      dc,
      hides,
      legs,
      turns,
      actions,
      rankEligible: false,
    };
  }
  return { adapters: [hide, walk], run };
}
