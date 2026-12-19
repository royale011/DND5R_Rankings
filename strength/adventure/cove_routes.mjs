// Referee-side candidates. Cost a route, never grant access or reveal a target.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import { grid, line, occupied, modes } from './grid_geometry.mjs';
const data = JSON.parse(readFileSync(new URL('./cove_routes.json', import.meta.url)));
const feet = ([x, y]) => [x * 5, y * 5, 0];
const wall = (v) => data.blocked.some((p) => p[0] * 5 === v[0] && p[1] * 5 === v[1]);
const plank = (a, b) =>
  data.closedEdge.every((p) => [a, b].some((t) => t[0] === 5 * p[0] && t[1] === 5 * p[1]));

export function passable(rule, cells) {
  return (
    !wall(cells[0]) &&
    cells
      .slice(1)
      .every((v, i) => !plank(cells[i], v) && rule.walk([cells[i], v], { blocked: wall }) !== null)
  );
}
export function visit(parts) {
  const path = [];
  for (const name of parts) {
    const [start, ...points] = data.paths[name].map(feet);
    if (!path.length) path.push(start);
    else assert.deepEqual(start, path.at(-1));
    for (const pt of points) path.push(...line(path.at(-1), pt).slice(1));
  }
  return path;
}
export function route(mode, name) {
  const rule = grid(mode);
  const parts = name.split('-');
  const path = visit(parts);
  const costs = path.map((_, i) => rule.walk(path.slice(0, i + 1)).feet);
  const pirates = [
    [52, 53],
    [52, 54],
    [53, 54],
    [54, 54],
    [54, 53],
    [55, 53],
    [54, 52],
  ].map(feet);
  return {
    mode,
    name,
    path,
    costs,
    clearOfListedRocks: passable(rule, path),
    pirateCells: path.filter((p) => rule.between([p], pirates) === 0),
  };
}

export function check() {
  const rows = [],
    observations = [];
  for (const mode of modes) {
    const rule = grid(mode);
    for (const arm of ['kitchen', 'west'])
      for (const end of ['vault', 'north']) {
        const v = route(mode, 'shore-' + arm + '-' + end);
        assert.ok(v.clearOfListedRocks);
        rows.push(v);
      }
    const path = visit(['north']);
    const trail = path.slice(path.findIndex((p) => p[0] === 250 && p[1] === 100));
    const west = occupied(feet(data.watchers.west), 2),
      east = occupied(feet(data.watchers.east), 2);
    for (let z = 5; z <= 35; z += 5) {
      const cells = trail.map(([x, y]) => [x, y, z]);
      for (const [i, p] of cells.entries())
        observations.push({
          mode,
          z,
          i,
          p,
          distance: rule.walk(cells.slice(0, i + 1)).feet,
          west: rule.between([p], west),
          east: rule.between([p], east),
        });
    }
  }
  return { rows, observations };
}
if (process.argv[1] === fileURLToPath(import.meta.url)) console.log(JSON.stringify(check()));
