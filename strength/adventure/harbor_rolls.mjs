// Private referee stream. Keys contain the job and physical check number,
// never an identity, score, result, DC, or the other party's decisions.
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';

export function face(seed, place, skill, attempt, die) {
  assert.ok(Number.isSafeInteger(seed) && seed >= 0 && seed <= 0xffffffff);
  assert.ok(Number.isSafeInteger(attempt) && attempt >= 1 && [0, 1].includes(die));
  // Rejection sampling avoids the 2^32 mod 20 imbalance.
  for (let retry = 0; retry < 32; retry++) {
    const key = JSON.stringify(['2D/guide/v1', seed, place, skill, attempt, die, retry]);
    const word = createHash('sha256').update(key).digest().readUInt32BE(0);
    if (word < 4294967280) return 1 + (word % 20);
  }
  throw Error('guide stream exhausted');
}

export function guideChecks(seed) {
  const counts = new Map();
  return (place, skill, adv) => {
    assert.ok(
      (skill === 'Stealth' && ['cove', 'B13-entry'].includes(place)) ||
        (skill === 'Tools' && ['B5-lock', 'B6-door'].includes(place)),
    );
    const key = JSON.stringify([place, skill]);
    const index = (counts.get(key) ?? 0) + 1;
    counts.set(key, index);
    return Array.from({ length: adv ? 2 : 1 }, (_, i) => face(seed, place, skill, index, i));
  };
}

export function observed(game, events, actions, hash) {
  const log = game.contacts().filter((x) => x.actorId === 'rogue');
  const detection = log.find((x) => x.seen || x.uncertain);
  const event = detection?.contacts.find((v) => v.found);
  const lair = log
    .filter((x) => x.zone.startsWith('B13'))
    .map((x) => {
      const d = x.contacts.find((y) => y.id === 'Sablewing');
      return [x.at, x.zone, d.distanceFt, d.cover, d.blindsight, d.stealthDC, d.found];
    });
  const moves = events.filter((e) => e.type === 'start');
  const door = moves.findIndex((e) => e.adapterId === 'cast:Dimension Door');
  const rolls = events
    .filter((e) => e.type === 'completion')
    .flatMap((e) =>
      e.information.flatMap((q) => (q.roll?.skill === 'Athletics' ? [q.roll.faces.length] : [])),
    );
  return {
    contact: detection
      ? [detection.zone, event?.id ?? null, event?.passive ?? null, event?.stealthDC ?? null]
      : null,
    lair,
    fireDice: rolls.reduce((a, b) => a + b, 0),
    prefix: door < 0 ? null : hash(moves.slice(0, door + 1).map((e) => [e.at, e.actorId, e.declaration])),
  };
}
