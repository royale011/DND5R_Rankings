// An opaque yard cannot supply a target. A body there could still block
// another ray. Use exactly the 8-foot broad phase of creatureCover, plus
// the largest possible observer radius, before omitting any coordinate.
// Light sources and invisibility are still part of the live key.
const checkYard = process.env.STEADING_CROSSCHECK === 'on';
function beyondSight() {
  if (pcs.some((p) => p.area === 'yard')) return false;
  let far = -Infinity,
    nearby = Infinity,
    half = 0;
  for (const p of pcs) half = Math.max(half, p.width / 2);
  for (const r of allRows) {
    if (r.kind === 'Dire Wolf') {
      if (r.area !== 'yard' || r.pc !== undefined) return false;
      nearby = Math.min(nearby, r.xy[1]);
    } else far = Math.max(far, r.xy[1]);
  }
  return nearby - 8 > far + half;
}
function checkVisible(known) {
  for (const p of pcs) {
    const direct = rows.filter((r) => visible(p, r)),
      before = known.get(p)?.targets ?? [];
    if (before.length !== direct.length || before.some((r, i) => r !== direct[i]))
      throw Error('changed sight across yard');
  }
}
