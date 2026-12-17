// Lower level of B2. The passage outside the kitchen stays walkable.
// Door closed, the room's footprint blocks a ray. No transmission of a target cell.
import { readFileSync } from 'node:fs';
const map = JSON.parse(readFileSync(new URL('./treasury_approach.json', import.meta.url)));
const walls = [map.hut, [47, 71, 49, 77], [50, 73, 54, 77]];
function cut(a, b, rect) {
  let lo = 0,
    hi = 1;
  for (const j of [0, 1]) {
    const x = 5 * rect[j] - 2.5,
      y = 5 * rect[j + 2] + 2.5;
    const d = b[j] - a[j];
    if (!d) {
      if (a[j] < x || a[j] > y) return false;
      continue;
    }
    const start = (x - a[j]) / d,
      end = (y - a[j]) / d;
    lo = Math.max(lo, Math.min(start, end));
    hi = Math.min(hi, Math.max(start, end));
  }
  return lo <= hi;
}
export function lane(a, b, i) {
  return i >= 80 && i < 111 && !walls.some((r) => cut(a, b, r));
}
