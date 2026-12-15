import test from 'node:test';
import assert from 'node:assert/strict';
import { appointment, dispatch, watch } from '../strength/adventure/backup_order.mjs';
const a = {
  order: 'standard',
  now: 190,
  departed: 166,
  route: true,
  ready: true,
  slots: 2,
  firstBack: false,
  sawHarm: false,
};

test('return window includes the last expected turn', () => {
  assert.equal(appointment(166), 190);
  assert.equal(dispatch(a), 'waiting');
  assert.equal(dispatch({ ...a, now: 196 }), 'missed');
  assert.equal(dispatch({ ...a, now: 196, order: 'observe' }), 'waiting');
  assert.equal(dispatch({ ...a, now: 196, firstBack: true }), 'met');
});
test('an observed signal can bring the response forward', () => {
  assert.ok(watch('observe') && watch('standard') && !watch('overdue'));
  assert.equal(dispatch({ ...a, now: 184, sawHarm: true }), 'signal');
  assert.equal(dispatch({ ...a, now: 184, sawHarm: true, order: 'overdue' }), 'waiting');
  assert.equal(dispatch({ ...a, now: 184, order: 'cover' }), 'advance');
  assert.equal(dispatch({ ...a, now: 178, order: 'cover' }), 'waiting');
});
test('no appearance of the DM clock or decision made on the score', () => {
  const signal = { ...a, now: 184, sawHarm: true };
  for (const invalid of [{ slots: 1 }, { route: false }, { ready: false }])
    assert.equal(dispatch({ ...signal, ...invalid }), 'not-funded');
  assert.equal(dispatch({ ...signal, firstBack: true }), 'met');
  assert.equal(
    dispatch({ ...a, forecast: 100, deadline: true, secretPlan: 'advance', foeHP: 1 }),
    'waiting',
  );
  assert.throws(() => dispatch({ ...a, order: 'read-future' }));
});
