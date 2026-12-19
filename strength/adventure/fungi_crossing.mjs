// Restrict the comparison to traversing exactly one occupied diameter in
// the continuous room. Oblique clips, overlapping spaces and multiple
// blockers stay with the legal detour. No extra movement or forced stops.
export function crossing(from, target, occupants, limit, reach) {
  const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const d = distance(from, target),
    travel = Math.min(limit - 5, d - reach);
  if (!(travel >= 10) || reach < 5) return null;
  const unit = from.map((x, i) => (target[i] - x) / d);
  const at = (n) => from.map((x, i) => x + unit[i] * n);
  const to = at(travel);
  let through = null;
  for (const { point, id, down } of occupants) {
    if (distance(to, point) < 5 - 1e-7) return null;
    const u = (point[0] - from[0]) * unit[0] + (point[1] - from[1]) * unit[1];
    const offset = distance(at(Math.min(travel, Math.max(u, 0))), point);
    if (offset >= 5 - 1e-7) continue;
    if (through !== null || !down || offset > 1e-7 || u < 5 - 1e-7 || travel - u < 5 - 1e-7) return null;
    through = id;
  }
  return through === null ? null : { to, through, extra: 5, feet: travel + 5 };
}
