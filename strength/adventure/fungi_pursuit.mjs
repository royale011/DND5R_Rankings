// Same flat room. The first legal step may increase range. Only add a
// two-segment route when the existing one-segment search found nothing.
// No target selection, HP, advantage, attack reach bonus or barrier removal.
const gap = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
function clear(a, b, points) {
  const [x, y] = [b[0] - a[0], b[1] - a[1]],
    d = x * x + y * y;
  if (d < 1e-10) return false;
  return points.every((p) => {
    const u = Math.min(1, Math.max(0, ((p[0] - a[0]) * x + (p[1] - a[1]) * y) / d));
    return gap(b, p) >= 5 - 1e-7 && gap([a[0] + x * u, a[1] + y * u], p) >= Math.min(5, gap(a, p)) - 1e-7;
  });
}
export function detour(start, target, points, limit, reach) {
  const range = gap(start, target);
  if (!Number.isFinite(limit) || limit <= 5 || range <= reach || reach < 5) return null;
  const theta = Math.atan2(target[1] - start[1], target[0] - start[0]);
  const step = (from, a, d) => [from[0] + d * Math.cos(a), from[1] + d * Math.sin(a)];
  const paths = [];
  for (const hand of [-1, 1])
    for (const side of [5, 10, 15]) {
      if (side >= limit) continue;
      const via = step(start, theta + (hand * Math.PI) / 2, side);
      if (!clear(start, via, points)) continue;
      const aim = Math.atan2(target[1] - via[1], target[0] - via[0]);
      for (const heading of [aim, theta]) {
        const along = Math.min(limit - side, heading === aim ? gap(via, target) - reach : range);
        if (along <= 0) continue;
        const to = step(via, heading, along);
        if (gap(to, target) >= range - 1e-7 || !clear(via, to, points)) continue;
        paths.push({ via, to, feet: side + along });
      }
    }
  return paths.sort((a, b) => gap(a.to, target) - gap(b.to, target) || a.feet - b.feet)[0] ?? null;
}
