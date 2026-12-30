// Synthetic test of a specific relationship available BEFORE the expedition.
// No town official, captive or published character is assumed to owe this.
import assert from 'node:assert/strict';

export function pledge(condition, crew) {
  assert.ok(['camp', 'town', 'declined', 'stranger'].includes(condition));
  const source = 'conditional:pre-expedition-agreement';
  const grant = Object.freeze({
    source,
    established: 0,
    limit: 1000,
    helper: 'fund-holder',
    zone: condition === 'town' ? 'town' : 'forest',
    members: condition === 'stranger' ? [] : [...crew],
  });
  let remaining = grant.limit,
    used = false;
  function request({ member, zone, at, amount, consent, receipt }) {
    assert.ok(Number.isSafeInteger(amount) && amount > 0 && Number.isSafeInteger(at) && at >= grant.established);
    if (
      used ||
      !receipt ||
      !grant.members.includes(member) ||
      grant.zone !== zone ||
      condition === 'declined' ||
      !consent ||
      amount > remaining
    )
      return null;
    used = true;
    remaining -= amount;
    return Object.freeze({
      source,
      member,
      helper: grant.helper,
      established: grant.established,
      request: at,
      receipt,
      accepted: true,
      fulfilled: true,
      costSettled: true,
      amount,
      remaining,
      limit: grant.limit,
      zone,
    });
  }
  return Object.freeze({ grant, request, balance: () => remaining });
}
