// Landing is a pair of cells. Only the Guide takes the path round the rock.
// Every internal stop is a real registered destination in this session.
import assert from 'node:assert/strict';
import { footprint, PAD, close } from './contest_space.mjs';
import { spot, loot, scout, gem } from './reach_contact.mjs';
export const nodes = [
  spot,
  'stop/B13-entry>B13-turn/1',
  'B13-turn',
  'stop/B13-turn>B13-cover/1',
  'B13-cover',
  'stop/B13-cover>B13-hoard/1',
  loot,
];
export const cells = [
  PAD.guide,
  [165, 95, 0],
  [165, 100, 0],
  [160, 100, 0],
  [155, 100, 0],
  [155, 105, 0],
  [150, 110, 0],
];
const ref = 'project:2D-guide-retreat';
export function extraEdges(cuts) {
  const items = [];
  for (const x of nodes.filter((n) => n.startsWith('stop/'))) {
    const cut = cuts.lookup(x),
      i = nodes.indexOf(x);
    assert.ok(cut && close(cut.point, cells[i]) && cut.from === nodes[i - 1] && cut.to === nodes[i + 1]);
    for (const to of [cut.from, cut.to]) items.push({ from: x, to, id: x + '>' + to, sourceRef: ref });
    items.push({ from: cut.to, to: x, id: cut.to + '>' + x, sourceRef: ref });
  }
  return items;
}
export function bindSteps(h, battle, who, transport) {
  const { at, holder, clock, day, leaseFor, channelFree, rule, action } = h;
  let aliveTurn = null,
    stepped = 0,
    protectedTurn = null,
    agreed = false;
  const inTurn = () => who() === scout && leaseFor(scout) && battle()?.by(scout).hp > 0;
  function location() {
    const i = nodes.indexOf(at(scout));
    assert.ok(i >= 0 && close(cells[i], battle().by(scout).point));
    return i;
  }
  function blocked(b, p) {
    return b.foes.some((v) => v.hp > 0 && !v.on && footprint(v).some((q) => close(q, p)));
  }
  function threatens(b, p) {
    return b.foes.some((v) => v.hp > 0 && !v.on && b.gap(v, p) <= (v === b.boss ? 10 : 5));
  }
  const dodge = action(
    'perch-dodge',
    ref,
    (o) => (o.actorId === scout && inTurn() && channelFree(scout, 'main') ? [{}] : []),
    () => ({ ok: true, apply: true }),
    (ctx) => {
      battle().by(scout).dodge = true;
      battle().record('dodge', ctx.actionId);
    },
  );
  const avoid = action(
    'perch-disengage',
    ref,
    (o) => (o.actorId === scout && inTurn() && channelFree(scout, 'main') ? [{}] : []),
    () => ({ ok: true, apply: true }),
    (ctx) => {
      protectedTurn = leaseFor(scout).token;
      battle().record('disengage', ctx.actionId);
    },
  );
  // A short call at the landing is possible on the speaker's turn. It
  // does not retroactively supply willingness for an earlier teleport.
  const signal = action(
    'perch-agree',
    ref,
    (o) =>
      o.actorId === scout &&
      inTurn() &&
      !agreed &&
      at(scout) === spot &&
      at(transport()) === spot &&
      battle().by(transport()).hp &&
      battle().breathing(battle().by(scout)) &&
      !day.reach.agreed(transport())
        ? [{ channel: 'free', to: transport() }]
        : [],
    () => ({ ok: true, apply: true }),
    (ctx) => {
      day.reach.signal(transport());
      agreed = true;
      battle().record('agreement', clock(), ctx.actionId);
    },
  );
  function options(o) {
    if (o.actorId !== scout || !inTurn()) return [];
    const b = battle(),
      i = location(),
      t = leaseFor(scout);
    if (b.attached(b.by(scout)).length) return [];
    return [i - 1, i + 1].flatMap((j) => {
      if (!nodes[j] || blocked(b, cells[j])) return [];
      const price = rule.cost(cells[i], cells[j], t.diagonal ?? 0);
      if (t.moved + price.feet > t.movement) return [];
      if (protectedTurn !== t.token && threatens(b, cells[i])) return [];
      return [{ channel: 'movement', to: nodes[j] }];
    });
  }
  const walk = action(
    'perch-step',
    ref,
    options,
    (ctx) => {
      const i = location(),
        j = nodes.indexOf(ctx.attempt.to);
      assert.equal(Math.abs(i - j), 1);
      return {
        ok: true,
        apply: true,
        effects: [h.moveEffect([scout], nodes[i], nodes[j])],
        payload: { i, j },
      };
    },
    (ctx, { payload: { i, j } }) => {
      const t = leaseFor(scout),
        b = battle(),
        u = b.by(scout);
      const debt = t.diagonal ?? 0;
      const cost = rule.cost(cells[i], cells[j], debt);
      assert.ok(!blocked(b, cells[j]) && t.moved + cost.feet <= t.movement);
      t.moved += cost.feet;
      t.diagonal = cost.carry;
      u.point = [...cells[j]];
      u.sheltered = h.situation.covered || (j === 0 && !h.situation.entryOpen);
      b.record(
        'step',
        ctx.actionId,
        i,
        j,
        cost.feet,
        debt,
        cost.carry,
        t.moved,
        t.movement,
        protectedTurn === t.token,
      );
      stepped++;
    },
  );
  function decide(v, wants, plan) {
    const b = battle(),
      u = b.by(scout),
      t = leaseFor(scout);
    if (aliveTurn !== t.token) {
      aliveTurn = t.token;
      stepped = 0;
    }
    const i = location(),
      find = (k, match = () => true) => v.attempts.find((x) => x.adapterId === k && match(x));
    const signal = find('perch-agree');
    if (signal) return signal;
    if (b.attached(u).length) return null;
    const prize = [scout, transport()].includes(holder(gem));
    // The hand, location, return cue and prior description are the only
    // sources of the direction. A newly arrived party knows no loot square.
    const knows = day.reach.report().discovery?.finding === 'loose';
    const mayTake = knows && plan === 'recover' && !prize;
    if (mayTake) {
      const take = find('take', (d) => d.item === gem && d.channel === 'free');
      if (take) return take;
    }
    const goingBack = prize || wants || !knows || plan !== 'recover';
    if (goingBack && i === 0) return null;
    if (!goingBack && (i === 6 || b.attached(u).length || day.reach.report().hand)) return null;
    if (stepped >= 12) return null;
    if (t.moved >= t.movement)
      return goingBack && i > 0 && !cells.slice(0, i + 1).some((p) => threatens(b, p))
        ? find('dash')
        : null;
    const j = i + (goingBack ? -1 : 1);
    const threat = threatens(b, cells[i]);
    if (threat && protectedTurn !== t.token) return find('perch-disengage');
    const desired = find('perch-step', (x) => x.to === nodes[j]);
    if (!desired)
      return goingBack && !blocked(b, cells[j]) && !threat && t.moved > 0 ? find('dash') : null;
    // Reserve the action when a visible enemy guards the way out.
    if (!stepped && plan === 'recover' && !goingBack && cells.slice(i).some((p) => threatens(b, p)))
      return find('perch-disengage') ?? desired;
    return desired;
  }
  return { adapters: [avoid, signal, walk, dodge], decide };
}
