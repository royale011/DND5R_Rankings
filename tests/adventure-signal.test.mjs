import assert from 'node:assert/strict';
import test from 'node:test';
import { meaning, receipt, response, notebook } from '../strength/adventure/signal_messages.mjs';

test('Knowing the code does not give hearing. Hearing does not give meaning.', () => {
  for (const heard of [true, false])
    for (const key of [true, false])
      for (const intercept of [true, false])
        for (const plain of [true, false])
          for (const sharedLanguage of [true, false]) {
            const actual = meaning({ heard, key, intercept, plain, sharedLanguage });
            const permitted = key || intercept || (plain && sharedLanguage);
            assert.equal(actual, !heard ? 'nothing' : permitted ? 'meet' : 'noise');
          }
  const heard = receipt('guard', true, 314, { hp: 0, known: 12, where: 64 });
  assert.deepEqual(heard, { listener: 'guard', at: 314, content: 'noise' });
});

test('One shared appointment has to be observed first and conveyed once', () => {
  const book = notebook(5, 3);
  const sample = () => book.observe('rogue', 1, 10, 'first', [5, 5, 0], [0, 0, 0]);
  book.observe('warlock', 1, 10, 'first', [5, 5, 0], [0, 0, 0]);
  assert.throws(() => book.pass(30, 'before'));
  sample();
  assert.throws(() => book.observe('rogue', 2, 16, 'first', [0, 0, 0], [5, 0, 0]));
  assert.throws(() => book.observe('rogue', 2, 16, 'far', [0, 0, 0], [10, 0, 0]));
  book.observe('rogue', 2, 16, 'last', [0, 0, 0], [5, 0, 0]);
  assert.throws(() => book.pass(16, 'same'));
  const q = book.pass(22, 'intro');
  assert.deepEqual(q.offset, [0, -5, 0]);
  q.offset[0] = 500;
  assert.equal(book.read().shared.offset[0], 0);
  assert.throws(() => book.pass(28, 'late'));
});

test('Search the approach only after a missed appointment or a call. Retain only actual sightings.', () => {
  const view = {
    received: null,
    limit: 300,
    present: false,
    joined: false,
    atMeeting: false,
    sawReturn: false,
    lastSeen: null,
  };
  const plan = (day, opts = {}) => response({ ...view, day, ...opts });
  assert.equal(plan(299), 'wait');
  assert.equal(plan(300), 'go-meet');
  assert.equal(plan(300, { received: 299 }), 'go-meet');
  assert.equal(plan(105, { received: 100 }), 'wait');
  assert.equal(plan(106, { received: 100, dmLocation: 91, dmHp: 0 }), 'go-meet');
  assert.equal(plan(106, { received: 100, atMeeting: true }), 'keep-watch');
  assert.equal(plan(112, { received: 100, atMeeting: true }), 'search');
  assert.equal(plan(118, { received: 100, atMeeting: true, lastSeen: 80 }), 'assist');
  assert.equal(plan(120, { received: 100, joined: true, sawReturn: true, lastSeen: 80 }), 'go-home');
  assert.equal(plan(301, { present: true }), 'stand-down');
});
