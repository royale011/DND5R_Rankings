import assert from 'node:assert/strict';
import test from 'node:test';
import { identify } from '../strength/adventure/recognition_rule.mjs';
import { losses } from '../strength/adventure/recognition_damage.mjs';
import { decide } from '../strength/adventure/cavern_choice.mjs';

const sight = { accessible: true, sight: true, description: true, sample: true };

test('matching a visible stone is separate from locating a concealed one', () => {
  assert.equal(identify(sight), 'compare');
  assert.equal(identify({ ...sight, obvious: true }), 'recognize');
  assert.equal(identify({ ...sight, obvious: true, sample: false }), 'compare');
  assert.equal(identify({ ...sight, obvious: true, hidden: true }), 'search');
  assert.equal(identify({ ...sight, located: true, sight: false }), 'no-view');
  assert.equal(identify({ ...sight, obvious: true, accessible: false }), 'no-view');
  assert.equal(identify({ ...sight, description: false, sample: false, obvious: true }), 'unknown');
  assert.equal(identify({ ...sight, located: true }), 'recognize');
  assert.equal(identify({ ...sight, late: true, score: 1, patient: false }), 'compare');
});

const regular = { reserve: 1, caution: 1 };
const view = { hp: 32, buffer: 0, charges: 1, boost: 10, loss: 0, peak: 0, homeward: true, seen: null, path: 80, marked: true };

test('pay for a last use only on previously demonstrated danger', () => {
  const history = losses();
  const before = history.evaluate(view, regular, decide);
  assert.equal(before.renew, false);
  history.observe(63, 32);
  assert.equal(history.evaluate(view, regular, decide).renew, false);
  history.observe(64, 32);
  const after = history.evaluate(view, regular, decide);
  assert.equal(after.knownPeak, 32);
  assert.equal(after.renew, true);
  assert.equal(after.earlierRenew, false);
  assert.deepEqual({ ...after, renew: false, knownPeak: 0 }, before);
  assert.equal(history.evaluate({ ...view, charges: 0 }, regular, decide).renew, false);
  assert.equal(history.evaluate({ ...view, buffer: 1 }, regular, decide).renew, false);
  assert.equal(losses().evaluate(view, regular, decide).renew, false);
});

test('overlapping spore record and HP change are counted once', () => {
  const history = losses();
  history.observe(61, 32);
  const result = history.evaluate({ ...view, peak: 12, loss: 12 }, regular, decide);
  assert.equal(result.knownPeak, 29);
  assert.equal(result.renew, false);
  assert.throws(() => history.observe(-1, 0), RangeError);
});
