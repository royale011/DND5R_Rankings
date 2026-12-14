// A receipt ties the rescue to the original party. A later safe location
// alone cannot identify who made it possible.
import assert from 'node:assert/strict';

export function credit(crew, proof) {
  const members = new Set(crew);
  assert.equal(members.size, 4);
  const { cause, helper, patient, deliveredAt, escapedAt, at } = proof;
  const time = (x) => Number.isSafeInteger(x) && x >= 0;
  if (
    !members.has(patient) ||
    !time(at) ||
    !time(deliveredAt) ||
    !time(escapedAt) ||
    at > deliveredAt ||
    deliveredAt > escapedAt ||
    !proof.alive ||
    !proof.safe
  )
    return false;
  if (cause === 'outside') return false;
  if (cause === 'ally') {
    const relation = proof.relation;
    return Boolean(
      relation &&
      relation.helper === helper &&
      members.has(relation.member) &&
      relation.source &&
      time(relation.established) &&
      relation.established <= at &&
      time(relation.request) &&
      relation.request >= relation.established &&
      relation.request <= at &&
      relation.accepted &&
      relation.fulfilled &&
      relation.costSettled,
    );
  }
  if (!members.has(helper)) return false;
  switch (cause) {
    case 'self':
      return helper === patient && proof.acted === true;
    case 'party':
      return helper !== patient && proof.acted === true && proof.reachable === true;
    case 'ransom':
      return proof.accepted === true &&
        proof.paidBy === helper &&
        time(proof.cost) &&
        proof.cost > 0 &&
        proof.charge &&
        proof.custodyEnded === true
        ? true
        : false;
    default:
      return false;
  }
}

// Only previously earned entry receipts count. A prisoner moved by the
// defenders cannot satisfy an infiltration objective. The timestamp of a
// later escape never becomes an earlier accomplishment.
export function objectives({ crew, entered, arrivals, dead, at }) {
  const own = new Set(crew);
  assert.ok(own.size === 4 && Number.isSafeInteger(at) && at >= 0);
  const entries = Object.entries(entered);
  assert.ok(entries.every(([id, t]) => own.has(id) && Number.isSafeInteger(t) && t >= 0));
  const present = entries.filter(([, t]) => t <= at).map(([id]) => id);
  const complete = present.length === 4;
  const first = complete ? Math.max(...Object.values(entered)) : null;
  const gone = new Set(dead);
  assert.ok(dead.every((x) => own.has(x)));
  const clear =
    complete &&
    !gone.size &&
    crew.every((id) => {
      const a = arrivals[id];
      return a && a.patient === id && a.escapedAt >= first && a.escapedAt <= at && credit(crew, a);
    });
  return {
    entry: complete || null,
    withdrawal: clear || null,
    halfUnits: [
      Number(complete) + Number(clear),
      dead.some((id) => !present.includes(id)) ? 0 : gone.size ? 1 : 2,
    ],
  };
}
