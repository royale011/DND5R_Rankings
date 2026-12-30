// Coordinates are cell centres in feet. The third axis and multi-cell
// horizontal footprints are explicit table conventions (see grid.md).
import assert from 'node:assert/strict';
export const modes = Object.freeze(['square', 'alternating']);

const cell = (p) =>
  Array.isArray(p) && p.length === 3 && p.every((x) => Number.isSafeInteger(x) && x % 5 === 0);
export function anchor(p) {
  // The containing square of a physical point. A tie goes east / south / up.
  assert.ok(Array.isArray(p) && p.length === 3 && p.every(Number.isFinite));
  return p.map((x) => Math.floor(x / 5 + 0.5) * 5 || 0);
}
export function occupied(first, width = 1) {
  // first is the north-west square, *not* the body centre of an even width.
  assert.ok(cell(first) && [1, 2, 3, 4].includes(width));
  return Array.from({ length: width * width }, (_, i) => [
    first[0] + 5 * (i % width),
    first[1] + 5 * Math.floor(i / width),
    first[2],
  ]);
}
function delta(a, b) {
  assert.ok(cell(a) && cell(b), 'grid requires five-foot cell centres');
  const d = b.map((x, i) => (x - a[i]) / 5);
  assert.ok(d.every((x) => Number.isSafeInteger(x) && Math.abs(x) <= 1000000));
  return d;
}
// Rasterize exactly once. Every change to the least-varying coordinate
// coincides with a change to the second. This also fixes the edge count on
// stairs. Reversing travel visits the same cells, including at ties.
export function line(a, b) {
  const d = delta(a, b);
  if (d.find((x) => x) < 0) return line(b, a).reverse();
  const axes = [0, 1, 2].sort((i, j) => Math.abs(d[j]) - Math.abs(d[i]));
  return Array.from({ length: Math.abs(d[axes[0]]) + 1 }, (_, i) => {
    const p = [...a];
    let last = i;
    for (const [k, axis] of axes.entries()) {
      const n = Math.abs(d[axis]);
      if (k) last = n ? Math.round((last * n) / Math.abs(d[axes[k - 1]])) : 0;
      p[axis] += 5 * last * Math.sign(d[axis]);
    }
    return p;
  });
}

export function grid(mode = 'square') {
  assert.ok(modes.includes(mode), 'unknown grid');
  const alternating = mode === 'alternating';
  function cost(a, b, carry = 0) {
    assert.ok(carry === 0 || carry === 1);
    const [long, diagonals] = delta(a, b)
      .map(Math.abs)
      .sort((x, y) => y - x);
    return {
      feet: 5 * (long + (alternating ? Math.floor((diagonals + carry) / 2) : 0)),
      carry: alternating ? (diagonals + carry) % 2 : 0,
    };
  }
  const distance = (a, b) => cost(a, b).feet;
  const span = (v) => distance([0, 0, 0], v);
  function between(from, to) {
    assert.ok(from.length > 0 && to.length > 0);
    return Math.min(...from.flatMap((a) => to.map((b) => distance(a, b))));
  }
  // A range query never inherits movement debt. For a walk, test every
  // adjacent step, including the faces and edges of an obstructed corner.
  function walk(cells, { carry = 0, blocked = () => false } = {}) {
    assert.ok(cells.length && cell(cells[0]) && (carry === 0 || carry === 1));
    let feet = 0;
    for (let i = 1; i < cells.length; i++) {
      const a = cells[i - 1],
        b = cells[i],
        d = delta(a, b);
      assert.ok(Math.max(...d.map(Math.abs)) === 1, 'non-adjacent step');
      const axes = d.map((v, j) => (v ? j : null)).filter((j) => j !== null);
      for (let mask = 1; mask < 2 ** axes.length; mask++) {
        const p = [...a];
        axes.forEach((axis, j) => {
          if (mask & (1 << j)) p[axis] = b[axis];
        });
        if (blocked(p)) return null;
      }
      const next = cost(a, b, carry);
      feet += next.feet;
      carry = next.carry;
    }
    return { feet, carry };
  }
  // Every cut is a NEW movement allowance, e.g. the next bonus action.
  // A named waypoint within one allowance uses walk(...,{carry}) instead.
  function actions(cells, budget) {
    assert.ok(Number.isSafeInteger(budget) && budget >= 5 && cells.length && cell(cells[0]));
    const parts = [];
    let start = 0,
      carry = 0,
      spent = 0;
    for (let i = 1; i < cells.length; i++) {
      let step = walk(cells.slice(i - 1, i + 1), { carry });
      if (spent + step.feet > budget) {
        parts.push(cells.slice(start, i));
        start = i - 1;
        spent = 0;
        step = walk(cells.slice(start, i + 1));
      }
      spent += step.feet;
      carry = step.carry;
    }
    if (start < cells.length - 1) parts.push(cells.slice(start));
    return parts;
  }
  return Object.freeze({ mode, cost, distance, span, between, walk, actions });
}
