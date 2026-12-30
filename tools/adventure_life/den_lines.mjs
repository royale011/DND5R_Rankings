// XDMG p.45. Keep an optical path separate from the four rays used
// for cover. Interior rank positions are project choices, not new map data.
import assert from "node:assert/strict";
const key = (p) => p.join(",");
const corners = [
  [-1, -1],
  [-1, 1],
  [1, -1],
  [1, 1],
];
const targets = [...corners, [0, 0], [0, -1], [0, 1], [-1, 0], [1, 0]];
// Grazing the border between two occupied five-foot squares does not
// pass through a standing actor. A stone corner strictly inside a line
// blocks it. Sample just inside a wall at the source and target ends.
const end = (p, t) => [
  100 * p[0] + 49 * t[0],
  100 * p[1] + 49 * t[1],
  100 * p[2] + 90,
];
function crosses(a, b, x, y, half, base, top) {
  let enter = 0,
    leave = 1;
  for (const [i, lo, hi] of [
    [0, 100 * x - half, 100 * x + half],
    [1, 100 * y - half, 100 * y + half],
    [2, base, top],
  ]) {
    const span = b[i] - a[i];
    if (!span) {
      if (a[i] < lo || a[i] > hi) return false;
    } else {
      const u = (lo - a[i]) / span,
        v = (hi - a[i]) / span;
      enter = Math.max(enter, Math.min(u, v));
      leave = Math.min(leave, Math.max(u, v));
    }
    if (enter > leave) return false;
  }
  return true;
}
export function lines(area) {
  const cells = new Map(area.map((q) => [q[0] + "," + q[1], q]));
  const masks = new Map(area.map((q, i) => [key(q), 1n << BigInt(i)]));
  const memo = new Map();
  const trace = (p, q, corner, to) => {
    const a = end(p, corner),
      b = to ? end(q, to) : [q[0] * 100 + 50, q[1] * 100 + 50, q[2] * 100 + 90];
    let bodies = 0n;
    for (let y = Math.min(p[1], q[1]); y <= Math.max(p[1], q[1]); y++)
      for (let x = Math.min(p[0], q[0]); x <= Math.max(p[0], q[0]); x++) {
        const z = cells.get(x + "," + y);
        if (!z) {
          if (crosses(a, b, x, y, 50, -1000, 1000)) return null;
        } else if (z[2] && crosses(a, b, x, y, 50, -1000, 100 * z[2]))
          return null;
        else if (
          (x !== p[0] || y !== p[1]) &&
          (x !== q[0] || y !== q[1]) &&
          crosses(a, b, x, y, 48, z[2] * 100, 100 * z[2] + 100)
        )
          bodies |= masks.get(key(z));
      }
    return bodies;
  };
  function rays(p, q) {
    const k = key(p) + "|" + key(q);
    if (memo.has(k)) return memo.get(k);
    assert.ok(masks.has(key(p)) && masks.has(key(q)), k);
    const shape = corners
      .map((a) => targets.map((t) => trace(p, q, a, t)))
      .filter((path) => path.some((q) => q !== null))
      .map((path) => path.slice(0, 4));
    memo.set(k, shape);
    return shape;
  }
  const visible = (p, q) => !!rays(p, q).length;
  function cover(p, q, occupied) {
    const paths = rays(p, q);
    assert.ok(
      paths.length,
      "attack passes through total cover " + key(p) + "/" + key(q),
    );
    let mask = 0n;
    for (const v of occupied) mask |= masks.get(key(v));
    const count = Math.min(
      ...paths.map(
        (bundle) =>
          bundle.filter((r) => r === null || (r & mask) !== 0n).length,
      ),
    );
    return [count, count > 2 ? 5 : count > 0 ? 2 : 0];
  }
  function canAim(p, aim) {
    const q = [Math.floor(aim[0]), Math.floor(aim[1]), aim[2]];
    return corners.some((from) => trace(p, q, from, null) !== null);
  }
  return { visible, cover, canAim };
}
