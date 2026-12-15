// The lower level is ten feet below the plank. No terminal in the hut,
// no climbing a ledge and no free sight into the room beyond the west door.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { occupied } from './grid_geometry.mjs';
import { quiet } from './cove_attention.mjs';
const map = JSON.parse(readFileSync(new URL('./treasury_approach.json', import.meta.url)));
const feet = (q) => q.map((v) => v * 5);
const parrots = map.parrots.map(feet);
const pirates = map.pirates.map(feet);
const pier = map.pier.map(feet);
const crocodile = occupied(feet(map.crocodile), 3);
const watchers = [...parrots, ...pirates, ...pier, ...crocodile];
const inside = ([x, y], [l, b, r, u]) => x >= 5 * l && x <= 5 * r && y >= 5 * b && y <= 5 * u;
export function verifyGround(rule, points) {
  const hit = (p) =>
    inside(p, map.hut) || inside(p, map.steps) || watchers.some((v) => rule.distance(v, p) === 0);
  assert.ok(rule.walk(points, { blocked: hit }), 'not a floor route');
}
export function approach(rule, seed, points, limit) {
  verifyGround(rule, points);
  const channels = [];
  let song = null;
  function visit(i, at, inbound, dc, magic) {
    if (i < 0 || i >= limit) return null;
    const point = points[i];
    if (!song && inbound && rule.distance(point, points[limit + 1]) <= 30) {
      song = { at, point, range: rule.distance(point, points[limit + 1]), source: 'DrDe-BtS:2d4' };
    }
    const [x, y] = point;
    const zone = x >= 270 ? 'B1' : y >= 290 ? 'B2' : null;
    if (!zone || !i) return null;
    const kinds =
      zone === 'B1'
        ? [['Raven', parrots, 13]]
        : [
            ['Pirate', pirates, 11],
            ['Giant Crocodile', crocodile, 10],
            ['Pirate Captain', pier, 15],
          ];
    const dice = quiet(seed, 'approach/' + zone + (inbound ? '/in' : '/out'));
    const radius = 5 * (dice[0] + dice[1]);
    const group = kinds.map(([who, cells, passive]) => {
      const distance = rule.between([point], cells);
      const audible = distance <= radius;
      // Even the strongest passive score -5 cannot reach a successful
      // Hide. A potential ordinary sight line is only an upper bound.
      assert.ok(dc >= 15 && passive - 5 < dc);
      return [who, distance, audible, audible && passive >= dc];
    });
    channels.push([at, i, zone, inbound, dc, magic, radius, group]);
    return group.some((row) => row[3]) ? zone : null;
  }
  return { visit, report: () => structuredClone({ song, channels }) };
}
