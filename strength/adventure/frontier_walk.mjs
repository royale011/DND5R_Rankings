// A stationary, cleared chamber only. Find the cheapest route to a free
// contact cell. End this turn at the last affordable free cell on that route.
import assert from 'node:assert/strict';
const steps = [
  [0, 1],
  [-1, 1],
  [1, 1],
  [-1, 0],
  [1, 0],
  [0, -1],
  [-1, -1],
  [1, -1],
];
export function approach({ start, goal, canPass, canStop, price, debt, left }) {
  assert.ok(start.w === 1 && canStop(start) && left >= 0 && [0, 1].includes(debt));
  const queue = [{ p: start, spent: 0, c: debt, trail: [] }],
    visited = new Set();
  while (queue.length) {
    queue.sort((a, b) => a.spent - b.spent);
    const u = queue.shift(),
      key = [u.p.x, u.p.y, u.c].join(',');
    if (visited.has(key)) continue;
    visited.add(key);
    if (canStop(u.p) && goal(u.p)) {
      let end = 0;
      for (const [i, v] of u.trail.entries()) if (v.spent <= left && canStop(v.p)) end = i + 1;
      return u.trail.slice(0, end).map((e) => e.p);
    }
    for (const [dx, dy] of steps) {
      const p = { x: u.p.x + dx, y: u.p.y + dy, w: 1 };
      if (!canPass(p) || (dx && dy && (!canPass({ ...p, x: u.p.x }) || !canPass({ ...p, y: u.p.y }))))
        continue;
      const [cost, c] = price(u.p, p, u.c),
        spent = u.spent + cost;
      assert.ok([5, 10].includes(cost));
      queue.push({ p, c, spent, trail: [...u.trail, { p, spent }] });
    }
  }
  return [];
}

// No knowledge of the score, future saves, stabilisation or creature HP totals.
export function priority(style, { clear, adjacent, otherJob, ready }) {
  assert.ok(['regular', 'bold', 'cautious'].includes(style));
  if (!clear) return style === 'cautious' && adjacent && !otherJob ? 'aid-in-place' : 'normal';
  return style === 'bold' && ready ? 'deliver' : 'care';
}
