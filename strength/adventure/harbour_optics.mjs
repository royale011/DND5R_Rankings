// The same closed kitchen as the conservative centre-ray comparison.
// Check corners separately for sight and for the best available cover.
import { cut } from './bearing_lane.mjs';
import { readFileSync } from 'node:fs';
const map = JSON.parse(readFileSync(new URL('./treasury_approach.json', import.meta.url)));
const wall = [map.hut, [47, 71, 49, 77], [50, 73, 54, 77]];
function corners([x, y]) {
  return [-2.5, 2.5].flatMap((dx) => [-2.5, 2.5].map((dy) => [x + dx, y + dy]));
}
export function count(a, b, i) {
  if (i < 80 || i >= 111) return 0;
  return Math.max(
    ...corners(a).map((src) => corners(b).filter((to) => !wall.some((rect) => cut(src, to, rect))).length),
  );
}
export function lane(a, b, i) {
  return count(a, b, i) > 0;
}
export function shield(a, b, i) {
  const n = count(a, b, i);
  return n === 4 ? 0 : n >= 2 ? 2 : n === 1 ? 5 : null;
}
