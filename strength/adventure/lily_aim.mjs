// This projection is limited to level 5 and the tower's reported hostile contacts.
// Area opportunity is an external condition, not read from creature hit points.
import assert from 'node:assert/strict';
import { DAMAGE_PRIOR } from './damage_policy.mjs';

export const areas = new Set([
  'Fireball',
  'Lightning Bolt',
  'Shatter',
  'Burning Hands',
  'Conjure Barrage',
  'Magnify Gravity',
  'Astral Flood',
]);
export const arms = {
  previous: null,
  public: 'all',
  one: 'one',
  protect: 'none',
  stove: 'small',
  edge: 'double',
};
export function aim(spell, rule, policy) {
  assert.ok(Object.hasOwn(arms, policy));
  if (!areas.has(spell)) return rule;
  if (arms[policy] === 'none') return null;
  if (['stove', 'edge'].includes(policy) && spell !== 'Shatter') return null;
  if (!['stove', 'edge', 'one'].includes(policy)) return rule;
  const alt = rule.slice();
  alt[8] = Math.min(rule[8], policy === 'edge' ? 2 : 1);
  return alt;
}
// Plain prospective damage. No monster, target statistics, HP, dice or task score.
export function estimate(base, opportunities, cost) {
  const p = DAMAGE_PRIOR;
  const { test, average, half } = base;
  assert.ok(['auto', 'attack', 'save'].includes(test) && Number.isFinite(average) && average >= 0);
  assert.ok(
    Number.isInteger(opportunities) &&
      opportunities >= 1 &&
      opportunities <= 3 &&
      Number.isFinite(cost) &&
      cost >= 0,
  );
  const chance =
    test === 'auto' ? 1 : test === 'attack' ? p.attackHitProbability : p.saveFailureProbability;
  return (
    average *
      (chance + (half ? 0.5 : 0) * (1 - chance)) *
      p.unknownDamageMultiplier *
      opportunities -
    cost
  );
}

export function comparison(p, near, weapon, cantrip) {
  const [mod, sides] = weapon;
  let weaponValue = p.atts * (sides / 2 + 0.5 + mod) * DAMAGE_PRIOR.attackHitProbability;
  if (p.cls === 'Rogue') weaponValue += 3.5 * Math.ceil(p.level / 2) * 0.7;
  if (p.cls === 'Monk' && near) weaponValue += sides / 2 + mod;
  if (cantrip) {
    const [n, k, s, f] = cantrip;
    weaponValue = Math.max(
      weaponValue,
      DAMAGE_PRIOR.attackHitProbability * n * ((k * (s + 1)) / 2 + f),
    );
  }
  return weaponValue;
}
export function pick(a, visible, near, desperate, reach, base, policy) {
  assert.ok(arms[policy] && Number.isInteger(visible) && visible > 0 && visible <= 3);
  const p = a.p;
  assert.equal(p.level, 5);
  const limit = a.policy === 2 && !desperate ? Math.max(1, Math.floor(p.level / 4)) : 9;
  let best = null,
    value = base * 1.04;
  for (const [name, raw] of p.offense) {
    const rule = aim(name, raw, policy);
    if (!rule) continue;
    const [min, dice, sides, up, flat, stat, , half, cap] = rule;
    if (name === 'Magnify Gravity' && (p.short !== 'Graviturgy' || !a.prepared.has(name))) continue;
    if (rule[9] !== undefined && rule[9] < (a.windowTargetGap ?? (near ? 5 : (reach ?? 60))))
      continue;
    if ((name === 'Astral Flood' && !near) || min > limit) continue;
    const pay = a.can(name);
    if (!pay) continue;
    assert.ok(!p.publication?.magusSurge && !rule[11]?.length && min <= 3, 'unsupported source');
    if (['wish', 'wishArcanum', 'grand'].includes(pay[0]) && !desperate) continue;
    const average =
      ((dice + up * Math.floor((pay[1] - min) / (rule[10] || 1))) * (sides + 1)) / 2 + flat;
    const price =
      DAMAGE_PRIOR.slotPrice *
      pay[1] *
      (desperate ? DAMAGE_PRIOR.urgentPriceFactor : a.policy === 1 ? 0.5 : 1);
    const score = estimate(
      { test: stat === 'attack' || stat === 'auto' ? stat : 'save', average, half },
      Math.min(visible, cap),
      price,
    );
    if (score > value) {
      best = [name, rule, pay];
      value = score;
    }
  }
  return best;
}

const record = {};
let scene;
export function begin(seed, cards, accepted) {
  scene = { seed, used: new Set(), qualified: new Set() };
  cards.forEach((card, i) => {
    if (card.proof !== accepted) return;
    assert.ok(
      card.levels.Artificer === 5 && card.dice.length === 5 && card.dice.every((x) => x === 8),
    );
    scene.qualified.add(i);
  });
  for (const k of [
    'cast',
    'actor',
    'shatter',
    'fireball',
    'zone',
    'focus',
    'splash',
    'wide',
    'shatterSelf',
    'boosts',
    'selfBoosts',
    'bonus',
    'fuel',
    'arrived',
    'healingDice',
    'burn',
  ])
    record[k] = 0;
}
export function paid(name, i, n, eligible, policy) {
  assert.ok(n >= 1 && n <= eligible);
  record.cast++;
  if (!areas.has(name)) return;
  record.zone++;
  record.actor += Number(!i);
  record.shatter += Number(name === 'Shatter');
  record.shatterSelf += Number(name === 'Shatter' && !i);
  record.fireball += Number(name === 'Fireball');
  record.focus += n;
  record.splash += Math.max(0, n - 1);
  record.wide += Number(n > 1);
  if (policy === 'one' || policy === 'stove') assert.equal(n, 1);
  if (['edge', 'stove'].includes(policy)) assert.ok(name === 'Shatter' && n <= 2);
  if (policy === 'protect') assert.fail('area cast without safe point');
}
// A single shared Shatter damage roll. Only the first qualifying spell is
// considered, so Action Surge or several targets cannot grant an extra use.
export function fuel(a, i, name, count, amount, draw) {
  if (!amount || name !== 'Shatter' || !scene.qualified.has(i) || scene.used.has(i)) return 0;
  assert.ok(
    [1, 2].includes(amount) &&
      count >= 1 &&
      a.hd >= amount &&
      a.p.cls === 'Artificer' &&
      a.p.level === 5 &&
      a.prepared.has(name),
  );
  let increase = 0;
  for (let j = 0; j < amount; j++) increase += draw(scene.seed, 8, 'T16-fuel', i, j);
  a.hd -= amount;
  a.fueled = amount;
  scene.used.add(i);
  record.boosts++;
  record.selfBoosts += Number(i === 0);
  record.bonus += increase;
  record.fuel += amount;
  return increase;
}
export function settle(a, c, q) {
  if (!a.fueled) return;
  assert.ok(
    c.levels.Artificer === 5 && q.dice.every((s) => s === 8) && q.dice.length === a.hd + a.fueled,
  );
  q.dice.splice(0, a.fueled);
  record.arrived += a.fueled;
}
export function report(trail) {
  record.healingDice = trail?.hitDice ?? 0;
  record.burn = trail?.injury ?? 0;
  assert.ok(record.arrived <= record.fuel);
}

export function finish(t) {
  for (const [k, n] of Object.entries(record)) t[k] = (t[k] ?? 0) + n;
}
