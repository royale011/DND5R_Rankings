// All F2 coordinates are cell indices. Express measurement in feet at
// the shared boundary. These trials never take the optional F1 route.
import assert from 'node:assert/strict';
import { range, step } from './aftermath_distance.mjs';
import { plan } from './aftermath_config.mjs';
const shape = (p) => ({ xy: [5 * (p.x + (p.w - 1) / 2), 5 * (p.y + (p.w - 1) / 2)], width: p.w * 5 });
export const distance = (a, b) => range(shape(a), shape(b));
const asCell = (p) => [p.x * 5, p.y * 5];
export function walks() {
  const debt = new Map(),
    costs = new Map(),
    records = [];
  let serial = 0;
  function price(a, b, c) {
    return step(asCell(a), asCell(b), c, false);
  }
  function allowed(a, b, free) {
    if (!free(b)) return false;
    if (a.x === b.x || a.y === b.y) return true;
    return free({ ...b, x: a.x }) && free({ ...b, y: a.y });
  }
  function move(id, p, q, left, free) {
    if (Math.max(Math.abs(p.x - q.x), Math.abs(p.y - q.y)) !== 1 || !allowed(p, q, free)) return false;
    const c = debt.get(id) ?? 0;
    const [n, after] = price(p, q, c);
    if (n > left) return false;
    records.push([serial, id, asCell(p), asCell(q), c, after, n, left]);
    costs.set(id, n);
    debt.set(id, after);
    return true;
  }
  function next(id, p, goal, free) {
    const queue = [{ p, c: debt.get(id) ?? 0, first: null, spent: 0 }];
    const visited = new Set();
    while (queue.length) {
      queue.sort((a, b) => a.spent - b.spent);
      const u = queue.shift(),
        tag = [u.p.x, u.p.y, u.c].join(',');
      if (visited.has(tag)) continue;
      visited.add(tag);
      if (goal(u.p)) return u.first;
      for (const [dx, dy] of [
        [0, 1],
        [-1, 1],
        [1, 1],
        [-1, 0],
        [1, 0],
        [0, -1],
        [-1, -1],
        [1, -1],
      ]) {
        const q = { x: u.p.x + dx, y: u.p.y + dy, w: p.w };
        if (!allowed(u.p, q, free)) continue;
        const [n, c] = price(u.p, q, u.c);
        queue.push({ p: q, first: u.first ?? q, c, spent: u.spent + n });
      }
    }
    return null;
  }
  return {
    next,
    move,
    spent: (id) => costs.get(id),
    begin(id) {
      debt.delete(id);
      serial++;
    },
    records,
  };
}

// No new aid until the chamber is clear. Living conscious members
// may see an unconscious ally. Stability and future saves stay private.
export function tend({ ids, unit, day, able, visible, space, log, castPcHeal }) {
  const attempts = new Map();
  const needsDecision = () => ids.some((id) => !unit(id).dead && !unit(id).hp && !unit(id).stable);
  function help(id, ctx) {
    if (plan === 'usual' || !able(id)) return false;
    const prior = attempts.get(id) ?? new Set();
    attempts.set(id, prior);
    const others = ids.filter((t) => t !== id && visible(id, t, 60) && !unit(t).dead);
    for (const t of others) if (unit(t).hp > 0) prior.delete(t);
    const seen = others
      .filter((t) => unit(t).hp === 0)
      .sort((a, b) => space.distance(id, a) - space.distance(id, b));
    if (!seen.length) return false;
    if (plan === 'care' && unit(id).bonus && unit(id).prepared.has('Healing Word')) {
      const target = seen[0],
        before = unit(target).hp;
      if (castPcHeal(id, target)) {
        const after = unit(target).hp;
        log('after-heal', { id, target, before, after, feet: space.distance(id, target) });
        if (after > 0) return true;
      }
    }
    const target = seen.find((t) => !prior.has(t));
    if (!ctx.main() || !target) return false;
    ctx.walk((self) => space.next(self, (p) => space.dist(p, space.copy(target)) <= 5));
    const feet = space.distance(id, target);
    if (feet > 5 || !visible(id, target, 5)) return false;
    const a = unit(id),
      t = unit(target);
    const die = day.rd[a.sccIndex].die(20),
      mod = a.p.mod.Medicine;
    assert.ok(Number.isFinite(mod) && !t.dead && !t.hp);
    ctx.spendMain('Help');
    prior.add(target);
    const success = die + mod >= 10;
    if (success) {
      t.stable = true;
      t.failures = t.successes = 0;
    }
    log('after-check', { id, target, feet, die, mod, success });
    return true;
  }
  return { help, needsDecision };
}
