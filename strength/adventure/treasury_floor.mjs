// B6 only. Cells in feet. Separate the guide's familiar lane from the
// floor available to its inhabitants. Northern wall, door and barrel
// positions are manual conditions, not inferred from a creature's location.
import assert from 'node:assert/strict';

export const vault = [305, 230, 0],
  west = [240, 245, 0],
  outer = [235, 245, 0];
export const equal = (a, b) => a.every((v, i) => v === b[i]);
export const packed = (p) => p[0] * 1000 + p[1];
const unpack = (x) => [Math.floor(x / 1000), x % 1000, 0];
const rows = [
  [46, 52, 63],
  [47, 52, 60],
  [48, 51, 57],
  [49, 48, 56],
  [50, 50, 55],
  [51, 50, 55],
  [52, 50, 55],
  [53, 50, 55],
  [54, 51, 55],
];
const cells = new Set(
  rows.flatMap(([y, l, r]) => Array.from({ length: r - l + 1 }, (_, i) => packed([(l + i) * 5, 5 * y]))),
);
const barrels = new Set(
  [
    [54, 48],
    [55, 48],
    [54, 49],
    [55, 49],
    [57, 48],
  ].map(([x, y]) => packed([5 * x, 5 * y])),
);
const isOpen = (p, floor) => cells.has(packed(p)) && (floor !== 'around' || !barrels.has(packed(p)));
const rim = (p) => p[1] <= 245 && isOpen(p, 'around');
const distinct = (a, b) => !equal(a, b);
export function cost(rule, a, b, carry, floor) {
  const raw = rule.walk([a, b], { carry, blocked: (p) => !isOpen(p, floor) });
  if (!raw) return null;
  return { feet: raw.feet + (floor === 'climb' && barrels.has(packed(b)) ? 5 : 0), carry: raw.carry };
}
export function edges(p, guide = false) {
  const out = [];
  for (const dx of [-5, 0, 5])
    for (const dy of [-5, 0, 5]) {
      if (!dx && !dy) continue;
      const q = [p[0] + dx, p[1] + dy, 0];
      if (guide ? !rim(q) : !cells.has(packed(q))) continue;
      if ((p[0] >= vault[0] || q[0] >= vault[0]) && dy) continue;
      out.push(q);
    }
  return out;
}

export function graph(lane, points, coords, links, rule) {
  const name = new Map();
  for (const [i, p] of points.entries()) if (rim(p)) name.set(packed(p), lane[i]);
  for (const cell of cells) {
    const p = unpack(cell);
    if (name.has(cell) || !rim(p)) continue;
    const z = 'floor-' + cell;
    name.set(cell, z);
    coords[z] = p;
  }
  for (const [k, id] of name) {
    const p = unpack(k);
    for (const q of edges(p, true)) {
      const b = name.get(packed(q));
      if (k >= packed(q) || !b || (!id.startsWith('floor-') && !b.startsWith('floor-'))) continue;
      const step = cost(rule, p, q, 0, 'around');
      if (step) links.push([id, b, step.feet]);
    }
  }
}

function cmp(a, b) {
  return (
    a.distance - b.distance || a.steps - b.steps || a.bends - b.bends || a.key - b.key || a.odd - b.odd
  );
}

// The moving investigator plans from the sound, never the intruder's
// location. The guide can go around a visible occupant of the aisle.
export function route(
  rule,
  start,
  target,
  { floor = 'around', guide = false, occupied = [], carry = 0 } = {},
) {
  if (equal(start, target)) return [start];
  const avoid = new Set(occupied.map(packed));
  if (avoid.has(packed(target))) return null;
  const init = { key: packed(start), odd: carry, distance: 0, steps: 0, bends: 0, dir: 0, prev: null };
  const heap = [init],
    best = new Map();
  while (heap.length) {
    heap.sort(cmp);
    const u = heap.shift();
    const token = u.key * 2 + u.odd;
    if (best.has(token)) continue;
    best.set(token, u);
    const p = unpack(u.key);
    if (equal(p, target)) {
      const plan = [];
      for (let v = u; v; v = v.prev) plan.push(unpack(v.key));
      return plan.reverse();
    }
    for (const q of edges(p, guide)) {
      const key = packed(q);
      if (avoid.has(key)) continue;
      const price = cost(rule, p, q, u.odd, floor);
      if (!price || best.has(2 * key + price.carry)) continue;
      heap.push({
        key,
        odd: price.carry,
        distance: u.distance + price.feet,
        steps: u.steps + 1,
        bends: u.bends + Number(!!u.dir && key - u.key !== u.dir),
        dir: key - u.key,
        prev: u,
      });
    }
  }
  return null;
}

export function guideStep(rule, position, order, occupants, carry) {
  const ahead = order.slice().reverse();
  const ix = ahead.findIndex((p) => equal(p, position));
  const occupied = occupants.filter((q) => rim(q) && q[0] < vault[0] && distinct(position, q));
  if (position[0] >= vault[0] + 5) {
    // Inside the side room only its open threshold is relevant.
    const next = ahead[ix + 1];
    return occupants.some((q) => equal(q, next)) ? null : next;
  }
  if (ix >= 0 && !ahead.slice(ix + 1).some((p) => occupied.some((q) => equal(p, q))))
    return ahead[ix + 1];
  const plan = route(rule, position, west, { guide: true, occupied, carry });
  return plan?.[1] ?? null;
}

export function segment(rule, path, budget, floor, friends) {
  assert.ok([30, 60].includes(budget) && path.length);
  let carry = 0,
    spent = 0,
    last = 0,
    paid = 0;
  for (let i = 1; i < path.length; i++) {
    const step = cost(rule, path[i - 1], path[i], carry, floor);
    assert.ok(step);
    if (spent + step.feet > budget) break;
    spent += step.feet;
    carry = step.carry;
    if (!friends.some((p) => equal(p, path[i]))) {
      last = i;
      paid = spent;
    }
  }
  return { cells: path.slice(0, last + 1), feet: paid };
}

export const cellOf = (z) => unpack(Number(z.slice(6)));
export function nextZone(turn, zone, lane, points, visit, rule, t, wait) {
  const idx = lane.indexOf(zone);
  const point = idx < 0 ? cellOf(zone) : points[idx];
  const carry = turn.diagonal ?? 0;
  const step = idx >= 0 ? points[idx - 1] : route(rule, point, west, { guide: true, carry })[1];
  const to = visit.choose({ t, position: point, ordinary: step, path: points, carry, wait });
  if (!to) return null;
  const i = points.findIndex((v) => equal(v, to));
  return i < 0 ? 'floor-' + packed(to) : lane[i];
}
