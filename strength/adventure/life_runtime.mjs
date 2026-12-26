// One terminal operation, not a damage listener. Caller owns the event:
// pass positive post-mitigation, pre-THP damage to an already-down PC once.
// No HP setters, callbacks, hit re-entry, or independent death-save ledger.
export function injureAtZero(actor, damage, critical = false) {
  if (actor.dead || damage === 0) return;
  if (actor.hp !== 0 || !Number.isSafeInteger(damage) || damage < 0 || typeof critical !== 'boolean')
    throw Error('expected applied damage to a living PC at zero HP');
  actor.temp -= Math.min(actor.temp, damage);
  if (actor.stable) actor.successes = actor.failures = 0;
  actor.stable = false;
  actor.failures += critical ? 2 : 1;
  actor.dead = actor.failures >= 3 || damage >= actor.p.hp;
}

// Bound condition source in this edition: an enrolled ordinary PC at zero
// actual HP, including Stable. No authority for sleep/knockout at positive HP.
export function automaticFailure(actor, attribute) {
  return (attribute === 0 || attribute === 1) && actor.hp === 0 && !actor.dead;
}
