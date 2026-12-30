// Keep the dragon on the observed floor. No assumed aerial clearance.
// A legendary Pounce needs to reach a legal target within its own budget.
import assert from 'node:assert/strict';
export function stride({ walk, body, real, at, retired, dist, D }) {
  function valid(p) {
    if (p.w !== 3 || p.x < -4 || p.x + 2 > 4 || p.y < 1 || p.y + 2 > 13 || (p.y === 1 && p.x !== -1))
      return false;
    return [...at].every(([name, t]) => t.zone !== real || retired.has(name) || dist(p, t) > 0);
  }
  return function stepToward(targets, left, pounce) {
    const start = body[real];
    assert.ok(start.w === 3 && valid(start));
    const ready = (p) => targets.some((q) => dist(p, q) <= 15);
    if (!targets.length || ready(start)) return [];
    const todo = [{ p: start, c: walk.initial(D), path: [], cost: 0 }],
      done = new Set();
    while (todo.length) {
      todo.sort((a, b) => a.cost - b.cost);
      const u = todo.shift(),
        k = [u.p.x, u.p.y, u.c].join(',');
      if (done.has(k)) continue;
      done.add(k);
      if (ready(u.p)) {
        if (pounce && u.cost > left) return [];
        const moved = [];
        for (const dest of u.path) {
          const src = body[real];
          if (!walk.move(D, src, dest, left, valid)) break;
          body[real] = dest;
          left -= walk.spent(D);
          moved.push({ to: { ...dest, zone: real }, left });
        }
        return moved;
      }
      for (const x of [0, -1, 1])
        for (const y of [-1, 0, 1]) {
          if (!x && !y) continue;
          const p = { x: u.p.x + x, y: u.p.y + y, w: 3 };
          if (!valid(p) || !valid({ ...u.p, x: p.x }) || !valid({ ...u.p, y: p.y })) continue;
          const [fee, c] = walk.price(u.p, p, u.c);
          if (pounce && u.cost + fee > left) continue;
          todo.push({ p, c, cost: u.cost + fee, path: [...u.path, p] });
        }
    }
    return [];
  };
}
