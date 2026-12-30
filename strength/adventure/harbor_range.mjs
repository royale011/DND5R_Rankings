// A sensitivity study of one passive sense only. The actual travel and
// spell distances, cover, hearing and observer positions remain unchanged.
import assert from 'node:assert/strict';

export function sightRange(a, b, mode) {
  assert.ok([a, b].every((v) => Array.isArray(v) && v.length === 3 && v.every(Number.isFinite)));
  const d = a.map((x, i) => Math.abs(x - b[i]));
  if (mode === 'center') return Math.hypot(...d);
  // A Huge creature occupies a 3 by 3 horizontal square. Use the nearest
  // occupied square center. The authored altitude stays at the ledge plane.
  const edge = d.map((v, i) => (i === 2 ? v : Math.max(0, v - 5)));
  if (mode === 'edge') return Math.hypot(...edge);
  const [long, middle] = edge.map((v) => Math.ceil(v / 5)).sort((x, y) => y - x);
  if (mode === 'square') return 5 * long;
  if (mode === 'alternating') return 5 * (long + Math.floor(middle / 2));
  throw Error('unknown range convention');
}
