// The last turn at the spire is still a single bonus action. The vector
// is measured by the scout. The swept cells and observers belong to the DM.
import assert from 'node:assert/strict';
import { line, occupied } from './grid_geometry.mjs';
import { clear, solid } from './dens_board.mjs';
export function path(a, b, rule) {
  const leg =
    String(a) === '175,80,5' && String(b) === '160,90,5'
      ? [a, [170, 85, 5], [165, 90, 5], b]
      : line(a, b);
  if (a[2] === 5 && b[2] === 5) assert.ok(rule.walk(leg, { blocked: solid }), 'unsafe northern corner');
  return leg;
}
export function sentries(step, condition, rule, watchers) {
  const area = step.cells.filter(([x, y]) => x >= 205 && x <= 285 && y <= 170);
  return Object.entries(watchers).flatMap(([name, [x, y]]) => {
    const cells = occupied([5 * x, 5 * y, 0], 2);
    const sight = area.flatMap((p) => cells.filter((t) => clear(t, p)).map((t) => rule.distance(t, p)));
    const feet = Math.min(...sight);
    return feet > 60
      ? []
      : [
          {
            name,
            feet,
            sight: true,
            response: condition === 'investigate' ? 'unresolved' : 'hold-ambush',
          },
        ];
  });
}
