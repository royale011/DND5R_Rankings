// Local search within the supported, unobstructed western arm of F1.
// Use visible creatures only. Prefer more hostile bodies, then less range.
// Never inspect HP, saves, resources or the results of either arm.
export function safeCentre(space, caster, enemies, allies, includes, fallback) {
  let aim = fallback,
    best = 0,
    nearest = Infinity;
  for (let y = -14; y <= -8; y++)
    for (let x = -23; x <= 2; x++) {
      const p = { x, y, w: 1, zone: 'F1' };
      const feet = space.dist(space.copy(caster), p);
      if (feet > 120 || allies.some((a) => includes(p, a, 20))) continue;
      const n = enemies.filter((e) => includes(p, e, 20)).length;
      if (n && (n > best || (n === best && feet < nearest))) {
        aim = p;
        best = n;
        nearest = feet;
      }
    }
  return aim;
}
