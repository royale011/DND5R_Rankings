// B13 lower-room scenario. The map fixes neither landing squares nor
// flight paths. Coordinates use grid centres, east, south and elevation.
import assert from 'node:assert/strict';
import { occupied, line } from './grid_geometry.mjs';

export const PAD = Object.freeze({
  pilot: [160, 90, 0],
  guide: [165, 90, 0],
  second: [165, 85, 0],
  guard: [160, 85, 0],
});
export const mount = [100, 50, 40],
  ceiling = [
    [135, 75, 80],
    [150, 85, 80],
    [160, 95, 80],
  ];
export const ring = [150, 110, 0];
export const close = (a, b) => a.every((v, i) => b[i] === v);
export function footprint(u, p = u.point) {
  if (u.form === 'ape') return occupied([p[0] - 10, p[1] - 10, p[2]], 3);
  return u.id === 'Sablewing' ? occupied([p[0] - 5, p[1] - 5, p[2]], 3) : [p];
}
export function space(rule) {
  const distance = (a, b) => rule.between(footprint(a), footprint(b));
  const gap = (u, point) => rule.between(footprint(u), [point]);
  function valid(u, point, others) {
    const cells = footprint(u, point);
    return cells.every(
      (p) =>
        p[0] >= 75 &&
        p[0] <= 175 &&
        p[1] >= 35 &&
        p[1] <= 135 &&
        p[2] >= 0 &&
        p[2] <= 80 &&
        !others.some((v) => v !== u && v.hp > 0 && !v.on && footprint(v).some((q) => close(p, q))),
    );
  }
  // The entrance is screened from the high perch, in both directions.
  // This is conditional cover, not protection from a flier on this side.
  const screens = (u, v) => {
    const high = u.pc ? v : u,
      ground = u.pc ? u : v;
    return !!(
      ground.pc &&
      !high.pc &&
      ((high.point[0] <= 130 && high.point[2] >= 30) || high.point[2] >= 60) &&
      ground.sheltered
    );
  };
  // Advance on a declared goal. Never spend unaffordable points, walk
  // through another space, or reset the diagonal phase at an intermediate cell.
  function advance(u, goal, others, budget, reach, elevated = false) {
    const start = [...u.point],
      visited = [start];
    let remaining = budget,
      phase = 0;
    const score = (p) => rule.between(footprint(u, p), footprint(goal));
    const metric = (p) => p.reduce((s, x, i) => s + Math.abs(x - goal.point[i]), 0);
    for (let step = 0; step < budget / 5; step++) {
      const distance = score(u.point);
      if (distance <= reach) break;
      const opts = [];
      for (let i = 0; i < 27; i++) {
        if (i === 13) continue;
        const p = u.point.map((v, j) => v + 5 * ((Math.floor(i / 3 ** j) % 3) - 1));
        if (!elevated && p[2] !== u.point[2]) continue;
        if (!valid(u, p, others) || visited.some((q) => close(p, q))) continue;
        const charge = rule.cost(u.point, p, phase);
        if (
          charge.feet > remaining ||
          score(p) > distance ||
          (metric(p) >= metric(u.point) && score(p) === distance)
        )
          continue;
        opts.push({ p, charge, d: score(p), m: metric(p) });
      }
      if (!opts.length) break;
      opts.sort((a, b) => a.d - b.d || a.m - b.m || a.charge.feet - b.charge.feet);
      const { p, charge } = opts[0];
      u.point = p;
      visited.push(p);
      remaining -= charge.feet;
      phase = charge.carry;
    }
    const feet = budget - remaining;
    assert.equal(rule.walk(visited).feet, feet);
    return { cells: visited, feet, budget };
  }
  // A 5-ft wide line is a contiguous row of cells, extended through the
  // target along the same heading. Count each body at most once.
  function ray(origin, target, feet) {
    const start = footprint(origin).sort((a, b) => gap(target, a) - gap(target, b))[0];
    const end = footprint(target).sort((a, b) => rule.distance(start, a) - rule.distance(start, b))[0];
    const far = end.map((v, i) => start[i] + (v - start[i]) * (feet / 5));
    const path = line(start, far);
    const result = [];
    for (const p of path.slice(1)) {
      if (rule.distance(start, p) > feet || p[2] < 0 || p[2] > 80) break;
      result.push(p);
    }
    return { start, cells: result };
  }
  function lineHits(ray, u) {
    return footprint(u).some((p) => ray.cells.some((v) => close(p, v)));
  }
  return { distance, gap, advance, valid, ray, lineHits, screens };
}
