// A last available attack this turn. No private HP, initiative, clocks,
// clearance check, future positions or knowledge of an observation cutoff.
export function rangeStep(view, moveOffer) {
  if (!view.canAct || !view.main || view.prone || view.movement <= 0) return null;
  const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const attack = ['Magic Missile', 'Ray of Frost', 'Sacred Flame', 'Eldritch Blast'];
  const spell = view.spells
    .filter((s) => attack.includes(s.name) && s.ready && s.eligible)
    .sort((a, b) => b.range - a.range)[0];
  if (!spell || !view.foes.length) return null;
  const origin = view.point;
  const target = [...view.foes].sort(
    (a, b) => distance(origin, a.point) - distance(origin, b.point) || a.id.localeCompare(b.id)
  )[0];
  const gap = distance(origin, target.point),
    excess = gap - spell.range;
  if (excess <= 1e-8 || excess > view.movement) return null;
  // Prefer whole 5-foot steps. Keep the current point model for this
  // non-gridded room. Other paths remain subject to the same space checks.
  const unit = target.point.map((x, i) => (x - origin[i]) / gap);
  const first = Math.ceil(excess / 5) * 5;
  for (let step = first; step < first + 15; step += 5) {
    const feet = Math.min(step, view.movement);
    for (const slope of [0, 1, -1]) {
      const forward = feet / Math.hypot(1, slope);
      const to = [
        origin[0] + forward * (unit[0] - slope * unit[1]),
        origin[1] + forward * (unit[1] + slope * unit[0]),
      ];
      if (distance(to, target.point) > spell.range) continue;
      if (distance(origin, view.vent.point) <= 5 + 1e-8 && distance(to, view.vent.point) > 5 + 1e-8) continue;
      const offer = moveOffer(view, to);
      if (offer?.status === 'ready' && distance(offer.to, target.point) <= spell.range)
        return { ...offer, purpose: 'enter-range', target: target.id, spell: spell.name };
    }
    if (feet === view.movement) break;
  }
  return null;
}
