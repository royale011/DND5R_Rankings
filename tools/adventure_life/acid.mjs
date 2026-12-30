// XDMG ch.2, areas on a square grid. Each quadrant of a five-foot
// circle covers pi/4 of its square. Every other coplanar square has
// zero area in it. Range to the point is a separate measurement.
import assert from "node:assert/strict";
const offsets = [
  [-1, -1],
  [-1, 1],
  [1, -1],
  [1, 1],
];
const uid = (p) => p.join(",");
const tiles = (xy, unit) =>
  xy.map((n) => n / unit).concat(xy.length === 2 ? [0] : []);
const unitPosition = (a, unit) => [a.id, tiles(a.pos, unit)];
export function corners({
  source,
  foes,
  protectedActors,
  grid,
  unit = 1,
  initial,
  clear = () => true,
}) {
  assert.ok(
    (unit === 1 || unit === 5) && ["square", "alternating"].includes(grid),
  );
  const origin = tiles(source.pos, unit),
    enemies = foes.map((w) => unitPosition(w, unit)),
    avoid = protectedActors.map((w) => unitPosition(w, unit));
  assert.ok(
    [...enemies, ...avoid].every(
      (e) => e[1].length === 3 && e[1].every(Number.isInteger),
    ),
  );
  const all = new Map();
  for (const [, xy] of enemies) {
    for (const [a, b] of offsets) {
      const aim = [xy[0] + a / 2, xy[1] + b / 2, xy[2]];
      if (all.has(uid(aim))) continue;
      const footprint = offsets.map(([x, y]) => [
        aim[0] + x / 2,
        aim[1] + y / 2,
        aim[2],
      ]);
      const inPlan = ([, p]) =>
        Math.abs(p[0] - aim[0]) === 0.5 && Math.abs(p[1] - aim[1]) === 0.5;
      if (avoid.some(inPlan)) continue;
      const area = enemies.filter(inPlan);
      if (!area.length || area.some(([, p]) => p[2] !== aim[2])) continue;
      const [hi, lo] = origin
        .map((n, i) => Math.abs(n - aim[i]))
        .sort((x, y) => y - x);
      const range =
        5 * (hi + (grid === "alternating" ? Math.floor(lo / 2) : 0));
      if (range > 60 || !clear(aim, area)) continue;
      const targets = area.map(([k]) => k);
      all.set(uid(aim), { aim, footprint, range, targets });
    }
  }
  const sorted = [...all.values()].sort(
    (a, b) =>
      b.targets.length - a.targets.length ||
      Number(b.targets.includes(initial)) -
        Number(a.targets.includes(initial)) ||
      a.range - b.range ||
      a.aim[1] - b.aim[1] ||
      a.aim[0] - b.aim[0],
  );
  if (!sorted.length) return null;
  const choice = sorted[0];
  return {
    ...choice,
    initial,
    actor: source.id,
    origin,
    unit,
    grid,
    enemies,
    avoid,
    count: sorted.length,
  };
}
