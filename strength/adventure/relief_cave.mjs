// Preview only a turn the observer can pay for right now. Never reserve a
// later turn, an ally's action or a particular enemy response.
import { across, path, range } from './fungi_retreat.mjs';

const eps = 1e-7;

function preview(v, patient, load, legs, detached) {
  if (!load.pace || load.method === 'blocked' || !v.freeHands || legs >= 4) return null;
  const rate = Math.min(0.5, load.pace / v.speed);
  const approach = range(v.point, patient.point) > 5 + eps;
  let start = v.point,
    budget = v.movement,
    withdraw = detached;
  let cunning = v.actorId === 'rogue' && v.bonus;
  if (approach) {
    if (legs >= 3) return null;
    // Main action is reserved for the grapple. The rogue can still
    // Disengage as a bonus action if the existing route requires it.
    const leg = path(v, { seek: patient, feet: budget, disengaged: withdraw, allowDisengage: true });
    if (!leg || leg.rest > eps || (leg.provoke && !cunning)) return null;
    if (leg.provoke) {
      cunning = false;
      withdraw = true;
    }
    start = leg.paths[0].to;
    budget -= leg.feet;
  }
  if (budget < 1e-5) return null;
  const pick = path(
    { ...v, point: start },
    { patient, feet: budget * rate, disengaged: withdraw, allowDisengage: cunning },
  );
  if (!pick || (pick.provoke && !cunning)) return null;
  const [a, b] = pick.paths;
  return {
    patient: patient.id,
    contact: start,
    from: v.point,
    hp: v.own.hp,
    free: v.freeHands,
    available: v.movement,
    rate,
    pair: [a.to, b.to],
    cost: v.movement - budget + pick.feet / rate,
    clear: across(a.to) && across(b.to),
    disengage: (withdraw && !detached) || pick.provoke,
    approach,
  };
}

export function offer(v, original, tow, options, load) {
  if (
    !v.canAct ||
    !v.main ||
    v.prone ||
    !v.freeHands ||
    original.kind === 'carry' ||
    original.kind === 'reach'
  )
    return null;
  const occupied = new Set(tow.map(([, q]) => q));
  const candidates = [];
  for (const [i, q] of v.allies.entries()) {
    if (!q.down || q.dead || occupied.has(q.id) || across(q.point)) continue;
    const plan = preview(v, q, load(i), options.legs, options.detached);
    if (plan) candidates.push(plan);
  }
  return (
    candidates.sort(
      (a, b) => Number(b.clear) - Number(a.clear) || a.cost - b.cost || a.patient.localeCompare(b.patient),
    )[0] ?? null
  );
}

export function take(plan, policy) {
  if (!['prior', 'line', 'step', 'guard'].includes(policy)) throw new Error('unknown assignment');
  if (!plan || policy === 'prior') return false;
  if (policy === 'line') return plan.clear;
  if (policy === 'guard') return plan.clear || plan.hp > 6;
  return true;
}
