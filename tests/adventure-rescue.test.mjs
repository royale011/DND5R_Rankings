import test from 'node:test';
import assert from 'node:assert/strict';
import { choice, forethought } from '../strength/adventure/rescue_choice.mjs';
import { likeness, understood } from '../strength/adventure/inscription.mjs';

const down = {
  window: 'later',
  distress: true,
  injured: true,
  failed: true,
  strikes: 1,
  warning: false,
  fallen: 0,
  promise: true,
};
test('A countered healer still has a slot and may have a second opportunity', () => {
  assert.equal(choice('regular', down), 'commit');
  assert.equal(choice('regular', { ...down, window: 'first' }), 'volunteer');
  assert.equal(choice('regular', { ...down, window: 'clear' }), 'reserve');
  assert.equal(choice('regular', { ...down, window: 'unknown', failed: false }), 'volunteer');
  assert.equal(choice('regular', { ...down, window: 'absent' }), 'commit');
});
test('Urgency can precede the last collapse, with no knowledge of incoming damage', () => {
  assert.equal(choice('regular', { ...down, strikes: 0 }), 'reserve');
  assert.equal(choice('regular', { ...down, strikes: 0, warning: true }), 'commit');
  assert.equal(choice('regular', { ...down, strikes: 0, fallen: 2 }), 'commit');
  assert.equal(choice('cautious', down), 'reserve');
  assert.equal(choice('bold', { ...down, strikes: 0 }), 'commit');
  for (const key of [
    'npcHP',
    'score',
    'reward',
    'future',
    'seed',
    'enemySpell',
    'control',
    'clericSlots',
    'dice',
    'remainingTrials',
  ])
    assert.throws(() => choice('regular', { ...down, [key]: 0 }));
  assert.throws(() => choice('regular', { ...down, promise: false }));
});
test('Prevention requires information, time and an explicit willingness to accept the cost', () => {
  const brief = { threat: 'force', grave: true, verified: true, consent: true, rest: true, seconds: 28806 };
  assert.equal(forethought(brief), 'force');
  for (const key of ['grave', 'verified', 'consent', 'rest'])
    assert.equal(forethought({ ...brief, [key]: false }), 'none');
  assert.equal(forethought({ ...brief, seconds: 28805 }), 'none');
  assert.throws(() => forethought({ ...brief, enemyAction: 'known-only-to-DM' }));
});
test('A personal likeness is local. Knowing a name is insufficient.', () => {
  const here = { room: '11c', body: 'motionless' };
  assert.equal(likeness({ rogue: 'name' }, 'rogue', here), null);
  assert.equal(likeness({ cleric: '51b' }, 'rogue', here), null);
  assert.equal(likeness({ rogue: '51b' }, 'rogue', { ...here, room: '13' }), null);
  assert.equal(likeness({ rogue: '51b' }, 'rogue', { ...here, body: 'destroyed' }), null);
  assert.equal(understood([{ predicate: 'appearance', subject: 'slab-body', value: 'awake' }]), null);
  for (const source of ['51b', 'b72']) {
    const seen = likeness({ rogue: source }, 'rogue', here);
    assert.deepEqual(understood([{ ...seen, id: 'a' }]), { id: 'a', source, from: null });
    assert.deepEqual(understood([{ ...seen, id: 'b', provenance: { from: 'cleric' } }]), {
      id: 'b',
      source,
      from: 'cleric',
    });
  }
});
