// Authority only. A live receipt precedes the end of the observation and can
// outlive a transfer to Tarak. Never use current possession to infer the gift.
import { seagrowContract } from './current_contracts.mjs';
import { evaluateObjectives } from './objectives.mjs';

const main = seagrowContract({ native: true });
const pressure = seagrowContract({ native: true, midnight: true });
const [num, den] = main.parts.find((x) => x.id === 'supplies').weight;
// Trace costs only through the return transaction (or the latest observation
// if it has not happened). Changes are summed event by event so recovery does
// not cancel an earlier payment. Simultaneous walks are not elapsed time.
function onward(audit, party, receipt, tarakAt, now) {
  if (!receipt) return null;
  const end = tarakAt ?? now;
  const cost = {
    tarakAt,
    through: end,
    elapsed: end - receipt.at,
    receiptEvent: receipt.id,
    deliveredBy: null,
    walks: 0,
    hpLost: 0,
    slotsSpent: 0,
    hitDiceSpent: 0,
    payments: 0,
  };
  const loss = (a, b) => Math.max(0, a - b);
  // Payment is nested in begin/completion. Their before snapshots can
  // overlap. Compare successive observed states, not per-event deltas.
  let previous = receipt.after;
  for (const e of audit.slice(audit.indexOf(receipt) + 1)) {
    if (e.at > end) break;
    if (e.type === 'completion' && e.adapterId === 'walk' && party.includes(e.actorId)) cost.walks++;
    if (e.type === 'payment' && e.accepted && party.includes(e.actorId)) cost.payments++;
    if (e.after) {
      for (const id of party) {
        const b = previous[id]?.state,
          a = e.after[id]?.state;
        if (!b || !a) continue;
        cost.hpLost += loss(b.hp, a.hp);
        cost.hitDiceSpent += loss(b.hd, a.hd);
        cost.slotsSpent += b.slots.reduce((v, x, i) => v + loss(x, a.slots[i]), 0);
      }
      previous = e.after;
    }
    if (
      e.type === 'completion' &&
      e.adapterId === 'deliver-morel' &&
      e.at === tarakAt &&
      e.changes.some((c) => c.id === 'supplies' && c.holder === 'Tarak' && c.oldHolder === e.actorId)
    ) {
      cost.deliveredBy = e.actorId;
      break;
    }
  }
  if (tarakAt !== null && !cost.deliveredBy) throw Error('1B: no matching Tarak receipt');
  return cost;
}
const committed = (e) => e.type === 'world' || e.type === 'completion';

export function seagrowResult(
  s,
  { gift, awakeAt, giftAt, giftStatus, tarakAt, window, battle, open, testing, gaps }
) {
  const header = s.verificationHeader(),
    audit = s.audit();
  if (!header) throw Error('missing 1B verification header');
  const sealed = audit.some((e) => e.type === 'deadline');
  const receipts = audit.filter(
    (e) =>
      committed(e) &&
      e.effects.some(
        (x) =>
          x.kind === 'custody' &&
          x.entityId === 'supplies' &&
          x.fromHolder === 'Sinensa' &&
          x.at === 'b5' &&
          header.groups.party.includes(x.toHolder)
      )
  );
  const [event] = receipts;
  const match = event?.effects.find((x) => x.kind === 'custody' && x.entityId === 'supplies');
  const received =
    !!event &&
    receipts.length === 1 &&
    event.changes.some((c) => c.id === 'supplies' && c.oldHolder === 'Sinensa' && c.holder === match.toHolder) &&
    event.at === giftAt &&
    awakeAt !== null &&
    giftStatus === 'received' &&
    ((event.type === 'world' && event.adapterId === 'sinensa-wakes' && event.at === awakeAt) ||
      (gift === 'deferred' &&
        event.type === 'completion' &&
        event.adapterId === 'receive-morel' &&
        event.actorId === match.toHolder &&
        event.at >= awakeAt));
  const invalid = testing || !s.assessment().scorable || (!received && (giftAt !== null || receipts.length > 0));
  const missing = [];
  const gap = (part, reason) => missing.push({ part, sourceRef: main.sourceRef, reason });
  if (invalid) gap('*', 'unverified gift, execution fault or test-only change');
  if (!battle.verifiedFinish || !battle.started) {
    gap('vent-access', 'unresolved B6 approach');
    if (open === null) gap('smoke', 'no final result at the vent');
  }
  // Unresolved rescue, absence and custody are different facts. A confirmed
  // transfer is not revoked because a body has not been brought home.
  if (!received && (gaps.length || giftStatus === 'pending' || giftStatus === 'present-receipt-unbound')) {
    gap('supplies', 'no resolved receipt opportunity');
  }
  const observed = invalid
    ? null
    : received
      ? true
      : sealed && !missing.some((x) => x.part === 'supplies')
        ? false
        : null;
  const atMidnight = invalid ? null : received ? giftAt < window : s.now >= window ? false : null;
  const goals = sealed ? evaluateObjectives(s, main, { missing }) : null;
  const stress = sealed ? evaluateObjectives(s, pressure, { missing }) : null;
  for (const [result, v] of [
    [goals, observed],
    [stress, atMidnight],
  ]) {
    const part = result?.parts.find((x) => x.id === 'supplies');
    if (part && part.value !== null && part.value !== v) throw Error('1B: receipt and objective disagree');
  }
  const pp = (v) => (v === null ? null : v ? num / den : 0);
  return {
    rankEligible: false,
    binding: gift,
    receipt: received && !invalid ? { at: giftAt, actor: match.toHolder, witness: event.id } : null,
    supplies: { value: observed, points: pp(observed) },
    midnight: { value: atMidnight, points: pp(atMidnight), before: window },
    onward: received && !invalid ? onward(audit, header.groups.party, event, tarakAt, s.now) : null,
    closed: sealed,
    assessment: goals,
    pressure: stress,
  };
}
