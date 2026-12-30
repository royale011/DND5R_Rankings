// The ruler prices a turn. A vector instead records the individual signed
// changes in position; two diagonals are never ten or fifteen feet north.
import assert from 'node:assert/strict';
import { cove, solid, track, source } from './dens_board.mjs';
import { pointAt } from './dens_inbound.mjs';
import { gate } from './wing_memory.mjs';
const W = 'wizard';
export function trace(legs, cells, skip) {
  if (cells.length !== 4 || skip) return null;
  const count = legs.findIndex((v) => v[0] === 2);
  if (count !== cove - 3 || legs.slice(0, count + 1).some((x, j) => x[0] !== cove - 1 - j)) return null;
  const path = [
    track[cove],
    ...legs.slice(0, count + 1).map((x) => pointAt(x[0], true)),
    ...cells.slice(0, 2).map((x) => x.to),
  ];
  const dist = [0, 0, 0];
  for (let j = 1; j < path.length; j++) {
    const delta = path[j].map((x, k) => x - path[j - 1][k]);
    assert.equal(Math.max(...delta.map(Math.abs)), 5);
    delta.forEach((x, k) => {
      dist[k] += x;
    });
  }
  return dist;
}
export function mark(h, active, index) {
  const cells = [];
  const path = [pointAt(2, true), track[2], gate, track[2], pointAt(2, true)];
  const step = h.action(
    'wing-mark',
    source,
    (o) => {
      if (o.actorId !== W || !active() || index() !== 2 || cells.length === 4 || h.at(W) !== 'B13-entry')
        return [];
      const t = h.leaseFor(W);
      if (!t || t.moved + 5 > t.movement) return [];
      return [{ channel: 'movement', to: path[cells.length + 1] }];
    },
    () => ({ ok: true, apply: true }),
    (ctx) => {
      const t = h.leaseFor(W),
        from = path[cells.length],
        to = path[cells.length + 1];
      const price = h.rule.cost(from, to, t.diagonal ?? 0);
      assert.ok(!solid(to) && price.feet === 5 && t.moved + 5 <= t.movement);
      t.moved += 5;
      cells.push({ at: h.clock(), id: ctx.actionId, from, to, paid: t.moved, budget: t.movement });
    },
  );
  return { step, cells };
}
