import test from 'node:test';
import assert from 'node:assert/strict';
import { notebook } from '../strength/adventure/bearing_journal.mjs';
const owner = 'scout',
  name = 'fork';
function journey({ retained = true, declared = true, strict = false } = {}) {
  const book = notebook(owner, { strict });
  book.begin({ owner, at: 12, from: 'shore', id: 'start', declared, retained });
  return book;
}
const one = {
  owner,
  at: 18,
  id: 'a',
  kind: 'self',
  direction: [-1, 1, 1],
  distance: 5,
  evidence: 'tracked',
};
const push = { ...one, id: 'b', direction: [0, -1, 0], kind: 'forced', evidence: 'confirmed' };
const report = { owner, at: 24, id: 'say', to: 'bard', together: true, awake: true };
const finish = { owner, at: 18, place: 'door', id: 'b' };
test('A known push can change the vertical route. The report belongs to the actual traveller.', () => {
  const book = journey();
  book.step(one);
  book.step(push);
  book.finish(finish);
  for (const opt of [{ together: false }, { awake: false }])
    assert.equal(book.deliver({ ...report, ...opt }), null);
  assert.throws(() => book.deliver({ ...report, owner: 'another' }));
  assert.deepEqual(book.deliver(report), [-5, 0, 5]);
  assert.throws(() => book.deliver({ ...report, id: 'again' }));
  assert.throws(() => book.step({ ...one, id: 'c' }));
});
test('No retroactive declaration, ordinary changed faculties, or free heading from the map', () => {
  for (const [cfg, move] of [
    [{ declared: false }, push],
    [{ retained: false }, push],
    [{ strict: true }, push],
    [{}, { ...push, distance: null }],
    [{}, { ...push, direction: null }],
    [{}, { ...push, evidence: 'speculation' }],
  ]) {
    const book = journey(cfg);
    book.step(one);
    book.step(move);
    book.finish(finish);
    assert.equal(book.read().stamp.bearing, null);
    assert.equal(book.deliver(report), null);
  }
});
test('Require a real return to a still-recognisable previously recorded point', () => {
  const book = journey();
  book.step(one);
  book.remember(name);
  book.step({ ...push, distance: null });
  const action = { owner, name, confirmed: true, at: 24, id: 'return' };
  for (const opt of [
    { confirmed: false },
    { name: 'a different fork' },
    { owner: 'bard' },
    { at: 17 },
    { id: 'b' },
  ])
    assert.throws(() => book.returnTo({ ...action, ...opt }));
  book.returnTo(action);
  book.step({ ...one, at: 24, id: 'c', direction: [0, 0, -1] });
  book.finish({ ...finish, id: 'c', at: 24 });
  assert.deepEqual(book.read().stamp.bearing, [-5, 5, 0]);
  assert.equal(book.read().fix.source, 'a');
});
test('Reject repeated and out-of-order receipts, hidden inputs and a forged endpoint', () => {
  const book = journey();
  book.step(one);
  for (const bad of [
    { id: 'a' },
    { at: 11 },
    { owner: 'enemy' },
    { map: [1, 0, 0] },
    { position: [10, 10, 0] },
    { budget: 60 },
  ])
    assert.throws(() => book.step({ ...push, ...bad }));
  assert.throws(() => book.finish(finish));
  const view = book.read();
  view.log[0][3][0] = 1;
  assert.deepEqual(book.read().log[0][3], [-1, 1, 1]);
});
