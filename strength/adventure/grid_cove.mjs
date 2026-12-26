// Child of the measured map only. Store each subpath, not just its endpoints.
// Re-rasterizing a short piece could take a different side of a bend.
import assert from 'node:assert/strict';
import { line, occupied } from './grid_geometry.mjs';

export function corridor(rule) {
  const tracks = new Map();
  const pair = (a, b) => JSON.stringify([a, b]);
  const points = (a, b) => tracks.get(pair(a, b));
  function lanes(route) {
    const expand = ([name, x, y, z = 0]) => [name, x * 5, y * 5, z];
    const rows = [expand(route[0])];
    for (const next of route.slice(1)) {
      const target = expand(next);
      const pieces = rule.actions(line(rows.at(-1).slice(1), target.slice(1)), 30);
      assert.ok(pieces.length);
      for (const [i, cells] of pieces.entries()) {
        const from = rows.at(-1)[0];
        const to = target[0] + (i + 1 === pieces.length ? '' : '~' + (i + 1));
        assert.ok(!points(from, to) && !points(to, from));
        tracks.set(pair(from, to), cells);
        tracks.set(pair(to, from), [...cells].reverse());
        rows.push([to, ...cells.at(-1)]);
      }
    }
    return rows;
  }
  const watchers = { west: occupied([215, 50, 0], 2), east: occupied([275, 105, 0], 2) };
  const sensorDistance = (a, b, name) => rule.between(points(a, b), watchers[name]);
  const ranges = new Map();
  function passage(from, to, carry = 0) {
    const trail = points(from, to);
    if (!trail) return null;
    const key = pair(from, to) + carry;
    if (!ranges.has(key)) {
      const paid = rule.walk(trail, { carry });
      assert.deepEqual(paid, rule.cost(trail[0], trail.at(-1), carry));
      ranges.set(key, Object.freeze(paid));
    }
    return ranges.get(key);
  }
  const report = () =>
    [...tracks].map(([key, cells]) => {
      const [from, to] = JSON.parse(key);
      return { from, to, cells, feet: passage(from, to).feet };
    });
  return { lanes, sensorDistance, passage, points, report };
}

export function observer(g, row) {
  if (row.size.includes('H')) {
    assert.equal(g.kind, 'Adult Black Dragon');
    return occupied([g.point[0] - 5, g.point[1] - 5, g.point[2]], 3);
  }
  assert.ok(row.size.length && row.size.every((x) => ['S', 'M'].includes(x)));
  return occupied(g.point);
}
