import test from 'node:test';
import assert from 'node:assert/strict';
import { launch } from '../strength/adventure/shuttle_dock.mjs';
import { windowOpen } from '../strength/adventure/shuttle_cue.mjs';
import { chooseReturn, sharedList } from '../strength/adventure/shuttle_decision.mjs';

const options = {
  plan: 'secure',
  ready: true,
  remaining: 2,
  booked: true,
  urgent: true,
  handOff: true,
  canSpend: true,
  deadline: true,
};
const signal = {
  held: 120,
  at: 120,
  earlier: false,
  round: 0,
  actor: 'cleric',
  guardPresent: true,
  react: true,
  focused: true,
};

test('each trip must still be funded and agreed', () => {
  for (const change of [
    { ready: false },
    { remaining: 1 },
    { booked: false },
    { deadline: false },
    { plan: 'hold' },
  ]) {
    assert.equal(launch({ ...options, ...change }), 'stay');
  }
});
test('orders differ before the Wizard goes back', () => {
  assert.equal(launch(options), 'help');
  assert.equal(launch({ ...options, plan: 'relay' }), 'give');
  assert.equal(launch({ ...options, plan: 'rush' }), 'return');
  assert.equal(launch({ ...options, urgent: false }), 'give');
  assert.equal(launch({ ...options, urgent: false, handOff: false }), 'return');
});
test('hidden outcomes cannot change the plan', () => {
  const local = { ...options, urgent: false, handOff: false };
  for (const remote of [{ dead: true }, { missed: true }, { vane: true }, { nextHit: 72 }, { total: 0 }])
    assert.equal(launch({ ...local, ...remote }), launch(local));
});
test('ally signal before the caster’s next turn, including round boundaries', () => {
  assert.ok(windowOpen(signal));
  assert.ok(windowOpen({ ...signal, earlier: true, at: 126, round: 1 }));
  for (const change of [
    { actor: 'wizard' },
    { guardPresent: false },
    { react: false },
    { focused: false },
    { earlier: true },
    { at: 119 },
    { at: 126, round: 1 },
    { earlier: true, at: 132, round: 2 },
  ]) {
    assert.equal(windowOpen({ ...signal, ...change }), false);
  }
});

test('a previously communicated, established order can substitute for a published list', () => {
  const sequence = ['second', 'Sablewing', 'pilot', 'guide', 'Darkmantles', 'guard'];
  for (const source of ['published', 'witnessed']) {
    assert.equal(chooseReturn({ source, sequence }), 'signal');
    assert.equal(chooseReturn({ source, sequence: sequence.slice(1) }), 'hold');
    assert.equal(
      chooseReturn({
        source,
        sequence: ['second', 'Sablewing', 'pilot', 'guide', 'guard', 'Darkmantles'],
      }),
      'hold',
    );
  }
  assert.equal(chooseReturn(null), 'hold');
  assert.equal(chooseReturn({ source: 'guessed', sequence }), 'hold');
});

test('no common order before disclosure, even if the referee has rolled', () => {
  const turn = {
    round: 2,
    tape: ['Sablewing', 'mantle-0', 'mantle-1', 'mantle-2'].map((n) => [1, n]),
    order: [{ role: 'second', index: 4, total: 13 }],
  };
  const ally = { role: 'guard', index: 5, total: 13 };
  assert.equal(sharedList('unconfirmed', turn, ally), null);
  assert.equal(sharedList('published', { ...turn, round: 1 }, ally), null);
  assert.equal(sharedList('published', { ...turn, tape: turn.tape.slice(1) }, ally), null);
  assert.deepEqual(sharedList('published', turn, ally), {
    source: 'published',
    sequence: ['second', 'guard'],
  });
});
