import assert from 'node:assert/strict';
import { test } from 'node:test';
import { bindTransfer, logCourse, relativeTarget } from '../strength/adventure/course_notes.mjs';

const who = 'wizard';
const start = () =>
  logCourse({ actor: who, source: 'sensor-a', origin: 'camp', started: 8, expires: 3608, maxStep: 30 });
const move = (id, at, displacement = [3, 4, 0]) => ({
  id,
  who,
  at,
  feet: 5,
  blocked: false,
  record: true,
  displacement,
});
function measured() {
  const book = start();
  book.advance(move('x', 8));
  book.advance(move('y', 14, [-3, 0, 4]));
  return book.seal({ who, id: 'y', at: 14 });
}

test('relative direction is signed and anchored in 3D; the length walked is not range', () => {
  const n = measured();
  assert.deepEqual(n.feet, [0, 4, 4]);
  assert.deepEqual(relativeTarget(n, 'camp', 6), { mode: 'offset', feet: [0, 4, 4] });
  assert.equal(relativeTarget(n, 'another-camp', 6), null);
  assert.equal(relativeTarget(n, 'camp', 5), null);
  assert.equal(relativeTarget(n, 'camp', Infinity), null);
  const q = relativeTarget(n, 'camp', 6);
  q.feet[2] = 500;
  assert.equal(n.feet[2], 4);
  assert.throws(() => (n.feet[2] = 8));
});

test('the source cannot supply a retrospective log, invent a move or extend concentration', () => {
  for (const change of [
    { id: 'first' },
    { at: 8 },
    { at: 3608 },
    { who: 'ally' },
    { feet: 3 },
    { displacement: [0, 0, 31], feet: 31 },
    { displacement: [NaN, 0, 0] },
    { record: false },
    { blocked: true },
  ]) {
    const b = start();
    b.advance(move('first', 8));
    assert.throws(() => b.advance({ ...move('second', 14), ...change }));
  }
  const b = start();
  b.advance(move('first', 8));
  b.advance({ ...move('second', 14, null), record: false });
  b.advance(move('third', 20));
  assert.equal(b.read().missing, 1);
  b.read().notes[1].vector = [3, 4, 0];
  assert.equal(b.read().notes[1].vector, null);
  assert.equal(b.seal({ who, id: 'third', at: 20 }), null);
  assert.throws(() => b.advance(move('fourth', 26)));
});

test('a stop does not supply a hidden square; marking belongs to the last sighting', () => {
  const b = start();
  b.advance({ ...move('blocked', 9, null), blocked: true });
  assert.throws(() => b.seal({ who, id: 'blocked', at: 9 }));
  assert.throws(() => b.advance(move('bypass', 16)));
  const valid = start();
  valid.advance(move('first', 8));
  assert.throws(() => valid.seal({ who: 'ally', id: 'first', at: 8 }));
  assert.throws(() => valid.seal({ who, id: 'old', at: 8 }));
  assert.throws(() => valid.seal({ who, id: 'first', at: 7 }));
});

test('the receiver must stay for the report and an unrelated listener gets nothing', () => {
  let present = true;
  const record = measured();
  const relay = bindTransfer(
    {
      clock: () => 20,
      at: (id) => (present || id === who ? 'camp' : 'away'),
      able: () => true,
      leaseFor: () => false,
      clean: (x) => x,
      operation: (_, __, c) => c,
    },
    { recorded: (id) => (id === who ? record : null) },
    'actual-declaration',
  );
  const op = relay.send;
  const ctx = { actorId: who, attempt: { recipient: 'warlock' }, actionId: 'transfer' };
  assert.equal(op.precheck(ctx, ctx.attempt).duration, 6);
  assert.equal(relay.heard('warlock'), null);
  assert.deepEqual(op.propose({ actorId: 'rogue' }), []);
  assert.equal(op.interrupt().apply, false);
  present = false;
  assert.equal(op.resolve(ctx).ok, false);
  assert.equal(relay.heard('warlock'), null);
  present = true;
  const quoted = op.resolve(ctx);
  assert.throws(() => op.apply(ctx, { payload: { ...quoted.payload, feet: [0, 5, 4] } }));
  op.apply(ctx, quoted);
  assert.equal(relay.heard('rogue'), null);
  assert.equal(relay.heard('warlock').received, 20);
  assert.deepEqual(op.propose(ctx), []);
  assert.equal(relay.resolve('warlock', 'camp', 'site', [0, 6, 4], 6), null);
  assert.equal(relay.resolve('warlock', 'camp', 'site', [0, 4, 4], 5), null);
  assert.deepEqual(relay.resolve('warlock', 'camp', 'site', [0, 4, 4], 6).returnOffset, [0, -4, -4]);
});
