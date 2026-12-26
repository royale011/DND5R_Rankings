import { readFileSync } from 'node:fs';
const map = JSON.parse(readFileSync(new URL('./treasury_approach.json', import.meta.url)));
// The lit B2 lane. Any intersection with the shanty footprint cuts sight.
// The piers have no sight beyond the room under this post-only condition.
export function lane(a, b, i) {
  if (i < 80 || i >= 111) return false;
  let lo = 0,
    hi = 1;
  for (const j of [0, 1]) {
    const left = 5 * map.hut[j] - 2.5,
      right = 5 * map.hut[j + 2] + 2.5;
    const d = b[j] - a[j];
    if (!d) {
      if (a[j] < left || a[j] > right) return true;
      continue;
    }
    const p = (left - a[j]) / d,
      q = (right - a[j]) / d;
    lo = Math.max(lo, Math.min(p, q));
    hi = Math.min(hi, Math.max(p, q));
  }
  return lo > hi;
}
