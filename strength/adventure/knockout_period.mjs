// The KO and any later cause of unconsciousness are separate. Use the
// real short-rest authority, never a guessed elapsed time or a Hit Die gate.
import assert from 'node:assert/strict';

export function earlyEnd({ hp, dead, restored = 0, medicine = null }) {
  assert.ok(
    Number.isSafeInteger(hp) &&
      hp >= 0 &&
      Number.isSafeInteger(restored) &&
      restored >= 0 &&
      typeof dead === 'boolean',
  );
  if (dead || !hp) return null;
  if (restored > 0) {
    assert.ok(restored <= hp);
    return 'regained-hit-points';
  }
  if (medicine !== null) {
    assert.ok(
      medicine.reached === true && medicine.paid === true && Number.isSafeInteger(medicine.total),
    );
    if (medicine.total >= 10) return 'first-aid';
  }
  return null;
}

export function complete(rest, id, from, body) {
  assert.ok(Number.isSafeInteger(from) && from >= 0 && typeof body === 'function');
  const pending = rest.state(id).active;
  if (!pending || pending.startedAt !== from || pending.kind !== 'short') return null;
  const before = { ...body() };
  if (before.hp !== 1 || before.dead) return null;
  const check = rest.finish(id);
  if (check.status !== 'finished') return null;
  const payment = rest.apply(check.recovery);
  assert.ok(payment.status === 'applied');
  const event = payment.event;
  assert.ok(
    event.actorId === id &&
      event.kind === 'short-rest' &&
      event.origin === 'physical-period' &&
      event.completed &&
      event.at >= from + 3600,
  );
  const next = { ...body() };
  assert.ok(!next.dead && next.hp >= 1 && next.hd >= 0 && next.hd <= before.hd);
  return {
    reason: next.hp === 1 ? 'completed-knockout-rest' : 'regained-hit-points',
    spent: before.hd - next.hd,
    gain: next.hp - before.hp,
    event,
  };
}
