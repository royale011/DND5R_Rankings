import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { line, occupied } from './grid_geometry.mjs';

export const data = JSON.parse(readFileSync(new URL('./dens_board.json', import.meta.url)));
export const toFeet = ([x, y, z = 0]) => [x * 5, y * 5, z * 5];
const lookup = (rows) =>
  new Set(
    rows.flatMap(([y, ...pairs]) =>
      pairs.flatMap((lo, i) =>
        i % 2 ? [] : Array.from({ length: pairs[i + 1] - lo + 1 }, (_, k) => (lo + k) * 1000 + y),
      ),
    ),
  );
const free = lookup(data.rows),
  wet = lookup(data.acid);
// The ledge over the pool is open above the water.
for (let y = 16; y <= 21; y++) free.add(27000 + y);
const tile = ([x, y]) => x * 200 + y / 5;
export const acid = (p) => !p[2] && wet.has(tile(p));
export const solid = (p) =>
  (p[0] === 135 && p[2] < 5) ||
  !free.has(tile(p)) ||
  p[2] < 0 ||
  p[2] > (p[0] <= 175 && p[1] >= 80 ? 80 : 35) ||
  (p[0] === 160 && [85, 95].includes(p[1]) && p[2] < 10);
export const footprint = (p, size = 1) =>
  size === 1 ? [p] : occupied(size === 3 ? [p[0] - 5, p[1] - 5, p[2]] : p, size);
export const track = [toFeet(data.shelf[0])];
for (const point of data.shelf.slice(1)) track.push(...line(track.at(-1), toFeet(point)).slice(1));
export const atIndex = (pt) => track.findIndex((p) => String(p) === String(toFeet(pt)));
export const watch = atIndex(data.watch),
  beyond = atIndex(data.exit),
  mouth = atIndex(data.entry);
// The return uses the previously checked west door below the plank.
// No diagonal through B3 and no automatic transport between rooms.
const west = JSON.parse(readFileSync(new URL('./treasury_approach.json', import.meta.url)));
const original = JSON.parse(readFileSync(new URL('./cove_routes.json', import.meta.url)));
const vaultCells = track.length - 1;
for (const next of [...west.west]
  .reverse()
  .slice(1)
  .concat([...original.paths.shore].reverse().slice(1))) {
  track.push(...line(track.at(-1), toFeet(next)).slice(1));
}
export const vault = vaultCells,
  door = atIndex([48, 49]),
  cove = track.length - 1;
export const zones = track.map((p, i) =>
  i === cove ? 'cove' : (['B13-turn', 'stop/B13-entry>B13-turn/1', 'B13-entry'][i] ?? 'dens/' + i),
);
export const places = Object.fromEntries(zones.slice(3, -1).map((name, i) => [name, track[i + 3]]));
export const source = 'project:2D-physical-return';
export const edges = zones.slice(3).flatMap((z, i) =>
  [
    [z, zones[i + 2]],
    [zones[i + 2], z],
  ].map(([from, to]) => ({ from, to, id: from + '>' + to, sourceRef: source })),
);
// A corner of the source square must have a line to part of the destination
// square with no intervening rock. Coordinates are in tenths of a foot.
const corners = [
  [-1, -1],
  [-1, 1],
  [1, -1],
  [1, 1],
];
function ray(a, b, u, v) {
  const x0 = a[0] * 10 + 25 * u[0],
    y0 = a[1] * 10 + 25 * u[1],
    x1 = b[0] * 10 + 24 * v[0],
    y1 = b[1] * 10 + 24 * v[1];
  const dx = x1 - x0,
    dy = y1 - y0;
  const cuts = [0, 1];
  for (const [lo, hi] of [
    [x0, x1],
    [y0, y1],
  ]) {
    for (let n = Math.ceil((Math.min(lo, hi) - 25) / 50) * 50 + 25; n < Math.max(lo, hi); n += 50) {
      const f = (n - lo) / (hi - lo);
      if (f > 0 && f < 1) cuts.push(f);
    }
  }
  cuts.sort((x, y) => x - y);
  for (let i = 1; i < cuts.length; i++) {
    const l = cuts[i - 1],
      r = cuts[i];
    const f = (l + r) / 2;
    const col = (x0 + dx * f) / 50,
      row = (y0 + dy * f) / 50;
    const x = Math.round(col),
      y = Math.round(row),
      z = a[2] + (b[2] - a[2]) * f;
    if (!free.has(x * 1000 + y) || (x === 32 && (y === 17 || y === 19) && z < 10)) return false;
    if (l === r) {
      // A wall corner touched in transit also blocks.
      for (const i of [Math.floor(col), Math.ceil(col)])
        for (const j of [Math.floor(row), Math.ceil(row)]) if (!free.has(i * 1000 + j)) return false;
    }
  }
  return true;
}
const cache = new Map();
export function clear(a, b) {
  const k = a + '>' + b;
  if (!cache.has(k)) {
    const ok = corners.some((u) => [[0, 0], ...corners].some((v) => ray(a, b, u, v)));
    cache.set(k, ok);
  }
  return cache.get(k);
}
export function near(rule, p, size, q, range) {
  return footprint(p, size).some((x) => rule.distance(x, q) <= range && clear(x, q));
}
export function lane(rule) {
  for (const p of track.slice(0, door + 1)) assert.ok(!solid(p), 'invalid passage at ' + p);
  const whole = rule.walk(track.slice(0, door + 1), { blocked: solid });
  assert.ok(whole, 'blocked corner');
  return whole;
}
