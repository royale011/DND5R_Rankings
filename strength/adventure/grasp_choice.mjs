// Only a first-hand account, the crew's own condition and promises are
// admissible. No tie-break, hidden custody, hostile recharge or dice.
import assert from 'node:assert/strict';
export function decide(x) {
  assert.deepEqual(Object.keys(x).sort(), [
    'backup',
    'canPay',
    'fit',
    'known',
    'loss',
    'pilot',
    'room',
    'time',
  ]);
  const { pilot, loss, backup, room, known, time, fit, canPay } = x;
  assert.ok([pilot, loss, time].every(Number.isSafeInteger) && pilot >= 0 && loss >= 0);
  assert.ok([backup, room, known, fit, canPay].every((v) => typeof v === 'boolean'));
  const can = known && time >= 24 && fit && canPay && room && pilot > 0;
  const survives = pilot > loss;
  return { careful: can && survives && backup, usual: can && (survives || backup), urgent: can };
}
export function formation(crew) {
  const escorts = crew.filter((x) => x.canGo);
  if (!escorts.length) return null;
  // Return magic first, then the strongest carrier. No lookup of the enemy.
  return escorts.sort(
    (a, b) => Number(b.portal) - Number(a.portal) || b.athletics - a.athletics || b.hp - a.hp,
  )[0].who;
}
export function sidestep(b, pilot, ally, t, mode) {
  if (
    !mode ||
    !pilot.hp ||
    !ally.hp ||
    pilot.escaped ||
    ally.escaped ||
    !b.eyes(pilot, b.boss) ||
    !b.eyes(pilot, ally) ||
    b.attached(pilot).length ||
    t.movement - t.moved < 5 ||
    pilot.point.join() !== '150,110,0' ||
    b.distance(b.boss, ally) > 5
  )
    return null;
  // One orthogonal step, still adjacent to the passenger and in reach.
  // The decision neither knows nor tests the referee's target preference.
  const to = [150, 115, 0],
    from = pilot.point;
  if (
    !b.geometry.valid(
      pilot,
      to,
      b.units.filter((v) => !v.escaped),
    ) ||
    b.dark(to) ||
    b.rule.distance(to, ally.point) > 5 ||
    b.gap(b.boss, to) <= b.distance(b.boss, pilot)
  )
    return null;
  for (const enemy of b.foes.filter((v) => v.hp && !v.on)) {
    const reach = enemy === b.boss ? 10 : 5;
    if (b.gap(enemy, from) <= reach && b.gap(enemy, to) > reach) return null;
  }
  return to;
}
