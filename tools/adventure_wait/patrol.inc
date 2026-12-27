// No turn is lost when the party changes position. Re-check the full
// length of a single unopposed four-foot patrol before taking the shortcut.
function freePatrol(r, to) {
  if (
    r.width !== 10 ||
    r.area !== 'yard' ||
    r.team !== 'steading' ||
    r.pc !== undefined ||
    !able(r.actor) ||
    r.actor.prone ||
    r.sleep ||
    hypnotized(r) ||
    gaps.size ||
    r.xy[0] !== to[0] ||
    r.xy[2] !== to[2] ||
    Math.abs(r.xy[1] - to[1]) !== 4 ||
    r.m.speed < 4 ||
    frame.pausedFor === r ||
    r.restingOn ||
    r.surface
  )
    return false;
  for (const o of bodies()) {
    if (r === o) continue;
    if (
      Math.abs(o.xy[0] - r.xy[0]) < (o.width + r.width) / 2 + EPS &&
      o.xy[1] + (r.width + o.width) / 2 >= Math.min(to[1], r.xy[1]) - EPS &&
      o.xy[1] - (r.width + o.width) / 2 <= Math.max(to[1], r.xy[1]) + EPS
    )
      return false;
  }
  const from = [...r.xy];
  r.xy = to;
  surface(r, bodies(), placement, contactLog, clock());
  r.steps += 4;
  note({
    action: 'movement',
    id: r.id,
    from,
    to: [...to],
    feet: 4,
    cost: 4,
    budget: r.m.speed,
    disengage: false,
    area: r.area,
  });
  return true;
}
