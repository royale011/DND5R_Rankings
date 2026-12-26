// A table decision, not a resolver. No hit point totals, target numbers,
// spell slots on another sheet, dice, scenario names, or future events.
import assert from 'node:assert/strict';
function exact(v, names) {
  assert.equal(Object.getPrototypeOf(v), Object.prototype);
  assert.deepEqual(Object.keys(v).sort(), names.split(' ').sort());
}
export function choice(style, v) {
  exact(v, 'strikes distress warning injured fallen promise window failed');
  assert.ok(['regular', 'cautious', 'bold'].includes(style));
  assert.ok(['clear', 'first', 'later', 'unknown', 'absent'].includes(v.window));
  assert.ok([v.distress, v.warning, v.injured, v.promise, v.failed].every((x) => typeof x === 'boolean'));
  assert.ok([v.strikes, v.fallen].every((x) => Number.isInteger(x) && x >= 0 && x <= 3));
  assert.ok(v.promise || !v.failed);
  assert.ok(v.promise || !['first', 'later', 'unknown'].includes(v.window));
  if (!v.distress || v.window === 'clear') return 'reserve';
  // The other healer can still retry after an interruption. A blocked
  // attempt by itself never means the healer has spent a slot.
  if (v.window === 'first') return 'volunteer';
  if (v.window === 'unknown' && !v.failed && v.fallen < 2) return 'volunteer';
  const crisis = v.fallen >= 2 || (v.injured && (v.warning || v.strikes > 0));
  if (style === 'cautious' && !(v.fallen >= 2 || v.strikes >= 2)) return 'reserve';
  if (style === 'bold' || crisis) return 'commit';
  return 'reserve';
}
export function forethought(facts) {
  exact(facts, 'threat grave verified consent rest seconds');
  assert.ok(['none', 'force', 'lightning'].includes(facts.threat));
  assert.ok(Number.isSafeInteger(facts.seconds) && facts.seconds >= 0);
  assert.ok([facts.grave, facts.verified, facts.consent, facts.rest].every((x) => typeof x === 'boolean'));
  return facts.grave && facts.verified && facts.consent && facts.rest && facts.seconds >= 28806
    ? facts.threat
    : 'none';
}
