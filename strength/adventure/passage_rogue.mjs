// One fixed 17th-level member in the 11c lane. Keep added dice off the
// old tape. A choice to spend dice on Cunning Strike is not modelled here.
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';

export function extraDice(seed, round, count) {
  const rolls = [];
  for (let block = 0; rolls.length < count; ++block) {
    const hash = createHash('sha256').update(`4D/11c/${seed}/${round}/${block}`).digest();
    for (const n of hash) {
      if (n < 252) rolls.push((n % 6) + 1);
      if (rolls.length === count) break;
    }
  }
  return rolls;
}

export function feature(seed, dieCount) {
  assert.ok(Number.isSafeInteger(seed) && seed >= 0 && seed <= 0xffffffff);
  assert.equal(dieCount, 9);
  const spent = new Set();
  return function bonus({ round, rogue, finesse, hit, advantage, disadvantage, ally, critical }) {
    if (!rogue || !finesse || !hit || spent.has(round)) return [];
    if (!advantage && (!ally || disadvantage)) return [];
    spent.add(round);
    return extraDice(seed, round, critical ? 2 * dieCount : dieCount);
  };
}
