// Departure orders are agreed before the pilot leaves. The caller never
// passes hidden health, combat status, score or future dice to the order.
import assert from 'node:assert/strict';

export const orders = ['stay', 'observe', 'overdue', 'standard', 'cover', 'follow'];
export const plan = Object.freeze([
  'consent', 'inspect', 'cast-hand', 'control-and-receive', 'return',
]);

export function appointment(departed) {
  assert.ok(Number.isSafeInteger(departed) && departed >= 0);
  // Sharing the first passenger's turn is allowed. Each of the four
  // other actions needs a distinct Magic or main action after that.
  return departed + (plan.length - 1) * 6;
}

export function dispatch({order, now, departed, firstBack, sawHarm, route, ready, slots}) {
  assert.ok(orders.includes(order) && Number.isInteger(slots) && slots >= 0);
  if (order === 'stay' || order === 'follow') return 'separate';
  if (firstBack) return 'met';
  if (!(ready && route && slots >= 2)) return 'not-funded';
  // A scheduled entry at the planned pickup, without consulting combat.
  if (order === 'cover' && now >= appointment(departed) - 6) return 'advance';
  if (sawHarm && ['standard', 'observe'].includes(order)) return 'signal';
  if (now > appointment(departed) && ['standard', 'overdue'].includes(order)) return 'missed';
  return 'waiting';
}

export function watch(order) {
  return order === 'observe' || order === 'standard';
}
