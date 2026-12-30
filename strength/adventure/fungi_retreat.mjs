// Local decisions on the authored, ungridded B6 surface. The lip is at
// x=0, old threshold at -10, assembly line at -20 (beyond a 15-foot cone).
// Every tow moves two occupied points, with the same displacement.
export const range = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const eps = 1e-7;
const near = (a, b, n = 5) => range(a, b) <= n + eps;
export const across = (p) => p[0] <= -20 + eps;
export const threshold = (p) => p[0] <= -10 + eps;
const shift = (a, delta) => a.map((x, i) => x + delta[i]);
function closest(a, b, p) {
  const [dx, dy] = [b[0] - a[0], b[1] - a[1]];
  const u = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)));
  return range(p, [a[0] + u * dx, a[1] + u * dy]);
}
export function checkMove(v, patient, to, feet, disengaged) {
  const delta = to.map((x, i) => x - v.point[i]);
  const d = range(v.point, to);
  if (!(d > 1e-5 && d <= feet + eps)) return null;
  const group = [{ id: v.actorId, point: v.point }, ...(patient ? [patient] : [])];
  if (patient && !near(v.point, patient.point)) return null;
  const paths = group.map((a) => ({ id: a.id, from: a.point, to: shift(a.point, delta) }));
  let provoke = false;
  for (const seg of paths) {
    if (seg.to[0] < -45 - eps || seg.to[0] > 75 + eps || Math.abs(seg.to[1]) > 20 + eps) return null;
    if (v.allies.some((a) => !a.dead && !group.some((g) => g.id === a.id) && range(seg.to, a.point) < 5 - eps))
      return null;
    for (const e of v.foes) {
      const min = closest(seg.from, seg.to, e.point);
      if (min < Math.min(5, range(seg.from, e.point)) - eps || range(seg.to, e.point) < 5 - eps) return null;
      // A dragged creature does not use its own movement.
      if (seg.id === v.actorId && !disengaged && min <= 5 + eps && !near(seg.to, e.point)) provoke = true;
    }
  }
  return { paths, feet: d, provoke };
}
const turn = (v, heading, d) => [v.point[0] + Math.cos(heading) * d, v.point[1] + Math.sin(heading) * d];
export function path(v, { patient = null, seek = null, feet, disengaged = false, allowDisengage = false }) {
  if (!(feet > 1e-5)) return null;
  const target = seek?.point ?? [-25, v.point[1]];
  const delta = patient ? Math.max(0, patient.point[0] - v.point[0]) : 0;
  const left = (p) => (seek ? Math.max(0, range(p, target) - 5) : Math.max(0, p[0] + delta + 20));
  const now = left(v.point);
  if (now <= eps) return null;
  const heading = seek ? Math.atan2(target[1] - v.point[1], target[0] - v.point[0]) : Math.PI;
  const plans = [];
  const consider = (p, angle) => {
    const q = checkMove(v, patient, p, feet, disengaged);
    if (!q || (q.provoke && !allowDisengage)) return;
    const rest = left(p);
    if (rest > now - 1e-5) return;
    plans.push({ ...q, rest, angle: Math.abs(angle) });
  };
  if (seek) for (let i = 0; i < 8; i++) consider(turn(seek, (Math.PI * i) / 4, 5), 0);
  for (const off of [0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5]) {
    const a = (off * Math.PI) / 12;
    const cap = Math.min(feet, seek ? range(v.point, target) : now / Math.cos(a));
    const options = new Set([cap, Math.min(feet, now), Math.min(feet, 5)]);
    for (let n = 5; n < cap; n += 5) options.add(n);
    for (const n of options) consider(turn(v, heading + a, n), a);
  }
  return (
    plans.sort(
      (a, b) => a.rest - b.rest || Number(a.provoke) - Number(b.provoke) || a.feet - b.feet || a.angle - b.angle
    )[0] ?? null
  );
}

// A visible casualty gets a rescuer, rather than having all three healthy
// actors independently walk toward them. Reassign on each actual turn.
export function duties(view, tow, strictBlocked = []) {
  const links = new Map(tow);
  const taken = new Set(links.values());
  const pairs = [];
  for (const a of view.allies.filter((q) => q.canAct && !links.has(q.id))) {
    for (const b of view.allies.filter((q) => q.down && !q.dead && !taken.has(q.id) && !across(q.point))) {
      if (strictBlocked.includes(a.id + '/' + b.id)) continue;
      const d = Math.max(0, range(a.point, b.point) - 5);
      const cost = Math.ceil(d / 30) + (a.id === 'rogue' ? 0 : 1) + Number(a.freeHands === 0);
      pairs.push({ a: a.id, b: b.id, cost, d });
    }
  }
  for (const { a, b } of pairs.sort(
    (x, y) => x.cost - y.cost || x.d - y.d || x.a.localeCompare(y.a) || x.b.localeCompare(y.b)
  ))
    if (!links.has(a) && !taken.has(b)) {
      links.set(a, b);
      taken.add(b);
    }
  return links;
}

export function intention(v, { mode, tow, blocked = [] }) {
  const link = duties(v, tow, blocked);
  const patient = tow.find(([id]) => id === v.actorId)?.[1];
  const seek = link.get(v.actorId);
  const hurt = v.allies.filter((q) => q.down && !q.dead && !across(q.point));
  const snake = v.foes.find((q) => q.name === 'Fire Snake');
  const atRisk = v.foes.some((x) => near(v.point, x.point, 5));
  if (patient) return { kind: 'carry', target: patient };
  if (seek) return { kind: 'reach', target: seek };
  // A free ally covers the withdrawal if that removes a threat at hand.
  // No hostile HP, dice, scores or future turns inform this decision.
  const contact = snake && (near(v.point, snake.point, 35) || hurt.some((q) => near(q.point, snake.point, 10)));
  if (across(v.point)) return { kind: 'rear', target: snake?.id ?? null };
  if (mode === 'cover' && (hurt.length || snake)) return { kind: 'cover', target: snake?.id ?? null };
  if (mode === 'normal' && ((contact && (!atRisk || v.own.hp > 6)) || (hurt.length && !atRisk)))
    return { kind: 'screen', target: snake?.id ?? null };
  return { kind: 'pull', target: snake?.id ?? null };
}
