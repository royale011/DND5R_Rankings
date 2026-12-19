import test from 'node:test';
import assert from 'node:assert/strict';
import { retainedConsent } from '../strength/adventure/shore_aid.mjs';

test('no implicit choice on a silent, dead, or different passenger', () => {
  const trip = {
    who: 'guide',
    casterId: 'wizard',
    to: 'landing',
    awake: false,
    dead: false,
    prior: [{ who: 'guide', caster: 'wizard', to: 'landing' }],
  };
  assert.equal(retainedConsent(trip), true);
  for (const changes of [
    { prior: [] },
    { who: 'bard' },
    { to: 'ship' },
    { casterId: 'bard' },
    { dead: true },
    { dead: true, awake: true },
  ]) {
    assert.equal(retainedConsent({ ...trip, ...changes }), false);
  }
});
