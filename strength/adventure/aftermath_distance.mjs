// For an even-width body the centre lies between cells. Measure the
// smallest coordinate gaps between its occupied cell centres in feet.
import assert from 'node:assert/strict';
import { mode } from './aftermath_config.mjs';

const seen = new Map();
export function reset() {
  seen.clear();
}
export function counts() {
  return [...seen.values()];
}
export function span(x, y, z, rule = mode) {
  const a = Math.max(x, y, z);
  const b = x + y + z - a - Math.min(x, y, z);
  return a + (rule === 'alternating' ? 5 * Math.floor(b / 10) : 0);
}
export function gap(a, b) {
  const extra = (a.width + b.width) / 2 - 5;
  return [
    Math.max(0, Math.abs(a.xy[0] - b.xy[0]) - extra),
    Math.max(0, Math.abs(a.xy[1] - b.xy[1]) - extra),
    Math.abs((a.z ?? 0) - (b.z ?? 0)),
  ];
}
export function range(a, b) {
  const [x, y, z] = gap(a, b);
  assert.ok(
    x % 5 === 0 && y % 5 === 0 && z % 5 === 0,
    'unaligned cell or footprint ' + JSON.stringify([a.id, a.xy, a.width, b.id, b.xy, b.width]),
  );
  const feet = span(x, y, z),
    key = (x * 4096 + y) * 4096 + z;
  const row = seen.get(key);
  if (row) row[4]++;
  else seen.set(key, [x, y, z, feet, 1]);
  return feet;
}
export function step(a, b, prior, slow, rule = mode) {
  const diagonal = a[0] !== b[0] && a[1] !== b[1];
  const charged = rule === 'alternating' && diagonal;
  return [(charged && prior ? 10 : 5) * (slow ? 2 : 1), charged ? 1 - prior : prior];
}
