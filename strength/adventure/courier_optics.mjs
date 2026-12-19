// From a footprint corner to a point of an exposed square, in whole feet.
// Walls include the two stalagmites below 10 feet. Tangency blocks sight.
import { solid } from './dens_board.mjs';
import { footprint } from './contest_space.mjs';

const corners = ([x, y, z], r) =>
  [
    [-r, -r],
    [-r, r],
    [r, -r],
    [r, r],
  ].map(([a, b]) => [x + a, y + b, z]);
export function segment(a, b) {
  const cuts = [0, 1];
  for (let j = 0; j < 2; j++) {
    const d = b[j] - a[j];
    if (!d) continue;
    for (let x = 2.5; x <= 300; x += 5) {
      const k = (x - a[j]) / d;
      if (k > 0 && k < 1) cuts.push(k);
    }
  }
  if (a[2] !== b[2])
    for (const z of [10, 35]) {
      const t = (z - a[2]) / (b[2] - a[2]);
      if (t > 0 && t < 1) cuts.push(t);
    }
  cuts.sort((x, y) => x - y);
  function cells(q) {
    const v = Math.round(q / 5) * 5;
    if (Math.abs(q - v) < 2.5 - 1e-7) return [v];
    return [v, v + (q > v ? 5 : -5)];
  }
  for (let i = 0; i < cuts.length - 1; i++) {
    const low = cuts[i],
      high = cuts[i + 1];
    for (const u of [low, (low + high) / 2]) {
      if (u <= 0 || u >= 1) continue;
      const [x, y, z] = a.map((v, j) => v + u * (b[j] - v));
      for (const i of cells(x)) for (const j of cells(y)) if (solid([i, j, z])) return false;
    }
  }
  return true;
}
const cache = new Map();
export function view(u, v) {
  const width = u.id === 'Sablewing' ? 3 : 1;
  const k = [width, ...u.point, ...v.point].join('/');
  if (cache.has(k)) return cache.get(k);
  const options = corners(u.point, 2.5 * width).map((from) => {
    const x = Math.sign(from[0] - u.point[0]),
      y = Math.sign(from[1] - u.point[1]);
    const start = footprint(u).find((p) => p[0] === from[0] - 2.5 * x && p[1] === from[1] - 2.5 * y);
    const center = segment(from, v.point);
    const lines = corners(v.point, 2.5).filter((pt) => segment(from, pt)).length;
    const through = center || lines > 0;
    const bonus = lines === 4 ? 0 : lines >= 2 ? 2 : through ? 5 : null;
    return { from, start, center, lines, through, bonus };
  });
  options.sort((a, b) => Number(b.center) - Number(a.center) || b.lines - a.lines);
  const result = options[0];
  cache.set(k, result);
  return result;
}
