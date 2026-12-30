// A public event may motivate a response. It never supplies the destination.
import assert from 'node:assert/strict';

export const styles = Object.freeze({
  standard: ['B', 'normal', false],
  private: ['A', 'normal', false],
  open: ['C', 'normal', false],
  extended: ['B', 'normal', true],
  careful: ['B', 'careful', false],
  bold: ['B', 'bold', false],
});
export function setting(name) {
  if (['loud', 'silent', 'alarmOnly'].includes(name)) name = 'standard';
  assert.ok(Object.hasOwn(styles, name));
  const [table, risk, spotlight] = styles[name];
  return { table, risk, spotlight };
}

// The DM decides how much attention this scene deserves before the mission.
// One uninterrupted success can prompt closer scrutiny of the next intrusion.
export function emphasis(style, first) {
  const attempts = (verb) => first.receipts.filter((x) => x[3] === verb).length;
  return (
    setting(style).spotlight &&
    first.stop === 'returned' &&
    !first.log.alarm &&
    attempts('hide') === 1 &&
    attempts('unlock') === 1
  );
}

export function decide(style, now, limit, observations, resources) {
  const { table, risk } = setting(style);
  const seen = observations.filter((e) => e.at <= now && (e.public ? table !== 'A' : true));
  const fact = (kind) => seen.some((e) => e.kind === kind);
  const key = seen.filter((e) => !e.public || table === 'C');
  const start = Math.min(limit, ...key.map((e) => e.at + 6));
  const canGo = now >= start;
  const emergency =
    canGo && (fact('request') || now >= limit || (table !== 'A' && (fact('battle') || fact('fall'))));
  const { slots, door, veil, word, consent, spareTime } = resources;
  // Before using a slot to approach check that a second is available
  // for extraction. A later cast must pay again from the same inventory.
  const reserve = slots.slice(3).reduce((a, b) => a + b, 0);
  const urgent = emergency || risk === 'bold';
  const jump = canGo && door && slots[3] >= 2 && urgent;
  const protect =
    canGo &&
    risk !== 'careful' &&
    veil &&
    door &&
    word &&
    consent &&
    slots[0] >= 1 &&
    slots[1] >= 2 &&
    slots[3] >= 1 &&
    reserve >= 3 &&
    spareTime &&
    (fact('fall') || now >= limit || risk === 'bold');
  // Only the bold arm searches beyond the first view with no protection.
  return { start, canGo, emergency, jump, protect, reckless: canGo && risk === 'bold' };
}
