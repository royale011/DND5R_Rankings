// A sighting does not tell us whether the scout will take damage later.
// This policy receives neither the combat log nor a roll or an opponent's sheet.
import assert from 'node:assert/strict';

export function observe({ moving, past, freshRequest, exposed, observedAttack, able, lastWatch, now }) {
  if (!able) return 'unavailable';
  if (moving && past) return 'clear-post';
  if (moving && exposed && (observedAttack || (freshRequest && lastWatch === null))) {
    if (lastWatch === null || (observedAttack && lastWatch < now)) return 'observe';
  }
  return 'unconfirmed';
}

export function reach({
  path,
  pace,
  hasWord,
  first,
  canDash,
  canAct,
  canSpeak,
  freeHand,
  burden,
  consent,
  fourth,
  door,
  canLand,
}) {
  assert.ok(Number.isInteger(pace) && pace >= 0 && first >= 0 && fourth >= 0);
  const moves = pace * (canDash ? 2 : 1);
  let effort = 0;
  for (const p of path) {
    assert.ok(p.step >= 0 && p.gap >= 0);
    if (!p.observed) break;
    effort += p.step;
    if (effort > moves) break;
    if (!p.visible) continue;
    // Prefer immediate extraction if it is available at this point.
    if (p.gap <= 5 && canAct && effort <= pace) {
      if (consent && canSpeak && door && fourth && canLand) return { mode: 'door', effort };
      if (!(canSpeak && first && hasWord) && freeHand && burden) return { mode: 'aid', effort };
    }
    if (p.gap <= 60 && canSpeak && first && hasWord) return { mode: 'word', effort };
  }
  return { mode: 'withdraw', effort: null };
}
