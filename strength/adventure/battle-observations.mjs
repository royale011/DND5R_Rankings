// Observations are scoped to a synchronous native dispatch, NOT the time a
// generator is parked. An interleaved world cast must not be billed as combat.
const listeners = new WeakMap();
export function observeDuring(members, records, fn) {
  if (members.some(m => listeners.has(m.actor))) throw Error('nested native payment scope');
  try {
    for (const m of members) listeners.set(m.actor, {m, records});
    return fn();
  } finally {
    for (const m of members) listeners.delete(m.actor);
  }
}
export function observedPayment(actor, spell, payment) {
  const l = listeners.get(actor);
  if (l) l.records.push(Object.freeze({kind:'Actor.pay', actorId:l.m.id, actorSource:l.m.sourceRef,
    sourceRef:l.m.payRef, spell, family:payment[0], rank:payment[1]}));
}
