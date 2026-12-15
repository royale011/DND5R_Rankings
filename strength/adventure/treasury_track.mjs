// One declared northern exploration, not a route disclosed by the town.
import { readFileSync } from 'node:fs';
import { line, occupied } from './grid_geometry.mjs';
import { face } from './cove_attention.mjs';
import { rule } from './grid_rule.mjs';
import { lane } from './cove_west.mjs';
const load = (n) => JSON.parse(readFileSync(new URL(n, import.meta.url)));
const ground = load('./cove_routes.json'),
  entrance = load('./treasury_approach.json');
export const way = ['cove', 'trail-30', 'trail-60', 'trail-65'];
export const outside = [
  [375, 470, 0],
  [405, 470, 0],
  [435, 470, 0],
  [440, 470, 0],
];
export function pathEvidence(log) {
  const door = lane.indexOf('west-opening');
  if (!log.west || !log.opened) return null;
  const steps = log.mapLog.filter((v) => v[2] === 'move');
  const nodes = steps.slice(0, door).map((v) => v[1]);
  return nodes.length === door && nodes.every((v, i) => v === i + 1) && steps.at(-1)[1] === 0
    ? ['cove', ...nodes.map((i) => lane[i])]
    : null;
}
// Subtract only the measured trail leg, in the same frame as the handoff.
export function anchor(offset, place) {
  const drift = outside[way.indexOf(place)].map((x, j) => x - outside[0][j]);
  const vector = offset.map((x, j) => x - drift[j]);
  return { place, drift, vector, feet: rule.span(vector) };
}
export function hearing(seed, place, act) {
  const site = outside[way.indexOf(place)],
    birds = entrance.parrots.map((pt) => pt.map((x) => x * 5));
  const distance = rule.between([site], birds);
  const dice = [1, 2].map((i) => face(seed, 'voice/' + act, i, 6));
  return { distance, dice, heard: distance <= 10 * (dice[0] + dice[1]) };
}
export function track(far) {
  const marks = [
    ...(far ? [...outside].reverse().slice(0, -1) : []),
    ...[...ground.paths.shore, ...ground.paths.west].map(([x, y]) => [5 * x, 5 * y, 0]),
    ...ground.paths.north.map(([x, y]) => [5 * x, 5 * y, 5]),
    [160, 90, 0],
  ];
  const portions = [];
  for (let i = 1; i < marks.length; i++) {
    const a = marks[i - 1],
      b = marks[i];
    if (a.every((v, t) => b[t] === v)) continue;
    for (const cells of rule.actions(line(a, b), 30)) {
      const u = cells[0],
        v = cells.at(-1);
      const atEnd = v[0] === 160 && v[1] === 90 && !v[2];
      portions.push({
        cells,
        from: u,
        to: atEnd ? 'B13-entry' : v,
        vector: v.map((x, n) => x - u[n]),
        feet: rule.walk(cells).feet,
        approach: far && u[0] > 375,
      });
    }
  }
  return portions;
}
export function look(step, condition) {
  const sample = step.cells.filter(([x, y]) => x >= 210 && y <= 110);
  if (!sample.length) return [];
  return Object.entries(ground.watchers).flatMap(([name, p]) => {
    const d = rule.between(sample, occupied([p[0] * 5, p[1] * 5, 0], 2));
    if (d > 60) return [];
    return [
      {
        name,
        feet: d,
        sight: true,
        response: condition === 'investigate' ? 'unresolved' : 'hold-ambush',
      },
    ];
  });
}
