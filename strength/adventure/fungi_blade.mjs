// A bounded option, not an order to attack. Only available after the archer's
// last arrow, with their own blade and a visible target. Existing attacks,
// healing and team jobs still have priority. No result or enemy HP input.
export function bladeStep(v, moveOffer) {
  if (!v.canAct || !v.main || v.prone || v.movement < 1e-5 || !v.foes.length) return null;
  const bow = v.weapons.find((w) => w.name === 'Shortbow'),
    blade = v.weapons.find((w) => w.name === 'Rapier');
  const item = v.items.find((w) => w.id === blade?.id);
  if (
    !blade?.ready ||
    item?.holder !== v.actorId ||
    !item.accessible ||
    (item.placement !== 'held' && v.freeHands < 1) ||
    bow?.ammunition?.count !== 0 ||
    !bow.ammunition.onPerson
  )
    return null;
  const gap = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const here = v.point;
  const foe = [...v.foes].sort(
    (a, b) => gap(here, a.point) - gap(here, b.point) || a.id.localeCompare(b.id)
  )[0];
  const d = gap(here, foe.point);
  if (d <= 5 + 1e-8) return null;
  // Use the near-side approach and eight fixed contact points around the foe.
  const toward = Math.atan2(here[1] - foe.point[1], here[0] - foe.point[0]);
  const paths = [];
  for (const angle of [toward, ...Array.from({ length: 8 }, (_, i) => (i * Math.PI) / 4)]) {
    const point = [foe.point[0] + 5 * Math.cos(angle), foe.point[1] + 5 * Math.sin(angle)];
    if (v.allies.some((a) => a.id !== v.actorId && gap(point, a.point) < 5 - 1e-7)) continue;
    if (v.foes.some((a) => a.id !== foe.id && gap(point, a.point) < 5 - 1e-7)) continue;
    const offer = moveOffer(v, point);
    if (offer?.status !== 'ready' || gap(offer.to, foe.point) > d - 1e-6) continue;
    if (gap(here, v.vent.point) <= 5 + 1e-8 && gap(offer.to, v.vent.point) > 5 + 1e-8) continue;
    paths.push({ ...offer, purpose: 'blade-approach', target: foe.id });
  }
  // A downed ally can occupy the direct endpoint without blocking the
  // lateral approach. Test two points on the near side and, after an
  // actual move, recompute the next legal segment from the new position.
  if (!paths.length && d > 10) {
    const u = here.map((v, i) => (v - foe.point[i]) / d);
    for (const side of [-1, 1]) {
      const to = [foe.point[0] + 10 * u[0] - 5 * side * u[1], foe.point[1] + 10 * u[1] + 5 * side * u[0]];
      const offer = moveOffer(v, to);
      if (offer?.status !== 'ready' || gap(offer.to, foe.point) > d - 1e-6) continue;
      if (gap(here, v.vent.point) <= 5 + 1e-8 && gap(offer.to, v.vent.point) > 5 + 1e-8) continue;
      paths.push({ ...offer, purpose: 'blade-approach', target: foe.id });
    }
  }
  return paths.sort((a, b) => gap(a.to, foe.point) - gap(b.to, foe.point) || a.cost - b.cost)[0] ?? null;
}
