// CM 7.2 T16. Local grid indices increase east and south, starting at zero.
// These are unopposed snapshots with other creatures behind total cover,
// not claims that the NPC stays put throughout the fight.
import assert from 'node:assert/strict';
import { toVertex, covers } from './triboar_templates.mjs';
import { pathToFileURL } from 'node:url';
const south = [20, 8],
  landing = [21, 7],
  desk = [22, 7],
  east = [23, 6];
export const snapshots = [
  ['approach', [landing], [south]],
  ['beside', [desk, landing], [south]],
  ['across', [desk, [20, 7]], [south]],
  ['advance', [desk, south], [landing]],
  ['both', [desk, east], [south, landing]],
  ['between', [desk, south], [landing, east]],
  ['far', [east], [south]],
  ['behind', [[24, 6]], [south]],
];
export function cov(x, y, r) {
  assert.ok(Number.isInteger(x - 0.5) && Number.isInteger(y - 0.5) && x > 0 && y > 0);
  if (r === 20) return covers({ kind: 'fire', centre: [0, 0] }, { xy: [5 * x, 5 * y], width: 5 });
  assert.equal(r, 10);
  // Precomputed by a separate area integration at five-foot intersections.
  return x * x + y * y + 0.25 <= 4;
}
function clear(start, end) {
  const u = start[0] - 21.5,
    v = start[1] - 5.5,
    dx = end[0] - start[0],
    dy = end[1] - start[1];
  const t = Math.max(0, Math.min(1, -(u * dx + v * dy) / (dx * dx + dy * dy)));
  return (u + t * dx) ** 2 + (v + t * dy) ** 2 > 1;
}
export function placements(mode, allies, foes, victim, r, slack = 0) {
  const cells = [...allies, ...foes, victim];
  assert.equal(new Set(cells.map(String)).size, cells.length);
  const words = [];
  for (let x = 18.5; x <= 25.5; x++)
    for (let y = 2.5; y <= 9.5; y++) {
      const c = [x, y],
        rad = (x - 21.5) ** 2 + (y - 5.5) ** 2;
      if (rad > (3.75 + slack) ** 2 || rad <= 1.01 || x + y < 28) continue;
      const distance = toVertex(
        allies[0].map((q) => 5 * q),
        c.map((q) => 5 * q),
        mode,
      );
      if (distance > (r === 10 ? 60 : 150) || !clear(allies[0], c)) continue;
      const within = ([a, b]) => cov(Math.abs(x - a), Math.abs(y - b), r);
      // Avoid possible exposure when a protected square is within the circle.
      // A guessed spiral screen is never credited with saving a bystander.
      const protectedCount = [...allies, victim].filter(within).length;
      const targets = foes.filter((t) => within(t) && clear(t, c)).length;
      words.push({ x, y, distance, protectedCount, targets });
    }
  return words;
}
export function check() {
  const out = [];
  for (const mode of ['square', 'alternating'])
    for (const [scene, allies, foes] of snapshots)
      for (const victim of [
        [23, 7],
        [24, 7],
      ])
        for (const radius of [10, 20])
          for (const slack of [0, -0.25]) {
            const points = placements(mode, allies, foes, victim, radius, slack);
            out.push({ mode, scene, allies, foes, victim, radius, slack, points });
          }
  return out;
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href)
  console.log(JSON.stringify(check()));
