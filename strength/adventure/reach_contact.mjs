// Referee only. No thresholds or future responses enter a player's view.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { occupied } from './grid_geometry.mjs';

export const spot = 'B13-entry',
  loot = 'B13-hoard',
  gem = 'B13-gem',
  scout = 'rogue';
export const readyId = 'offer-passage',
  transport = 'cast:Dimension Door';
export const faces = (seed, role) => {
  for (let retry = 0; retry < 32; retry++) {
    const n = createHash('sha256')
      .update(JSON.stringify(['2D/reach/initiative', seed, role, retry]))
      .digest()
      .readUInt32BE(0);
    if (n < 2 ** 32 - (2 ** 32 % 20)) return 1 + (n % 20);
  }
  throw Error('unavailable roll');
};
export function order(seed, caster, actors) {
  // One roll for the three identical Darkmantles. The dragon's +12
  // includes twice its +5 proficiency bonus. Ties go to opponents first.
  const seats = [
    ['Sablewing', 12],
    ['Darkmantles', 3],
    ['pilot', actors[caster]],
    ['guide', actors[scout]],
  ];
  return seats
    .map(([role, mod], index) => {
      const face = faces(seed, role);
      assert.ok(Number.isSafeInteger(mod));
      return { role, index, face, mod, total: face + mod };
    })
    .sort((a, b) => b.total - a.total || a.index - b.index);
}

export function sense(rule, lookouts, actor, item, cover, noise) {
  assert.ok(['total', 'three-quarters'].includes(cover));
  assert.ok(Number.isInteger(noise) && noise >= 2 && noise <= 12);
  const [x, y, z] = lookouts.dragon,
    blocks = cover === 'total';
  const observers = [occupied([x - 5, y - 5, z], 3), ...lookouts.mantles.map((p) => occupied(p))];
  return observers.map((cells, i) => {
    const voice = rule.between(cells, [actor]),
      target = rule.between(cells, [item]);
    // A visible spectral hand at the treasure has no Stealth roll. A
    // creature with only Blindsight still needs to be in range.
    const heard = voice <= noise * 10;
    const blind = !blocks && target <= 60;
    const sight = !blocks && !i && target <= 120;
    return { voice, target, heard, blind, sight };
  });
}

export function response({ signals, contact, reply, first, near, consent }) {
  assert.ok(['contest', 'hail', 'unknown'].includes(reply));
  const exposed = contact || signals.some((v) => v.sight || v.blind);
  const audible = signals.some((v) => v.heard);
  if (!exposed && !audible) return 'undisturbed';
  if (reply === 'unknown') return 'unknown-response';
  if (!near || !consent) return 'separated';
  if (!exposed && reply === 'hail') return 'warning';
  return first === 'pilot' ? 'first-withdrawal' : 'intervention';
}
