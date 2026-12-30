import { test } from 'node:test';
import assert from 'node:assert/strict';
import { reception, appeal, terms } from '../strength/adventure/lily_belief.mjs';
import { setup } from '../strength/adventure/lily_contact.mjs';

const memory = (...kinds) => kinds.map((k, i) => [6 * (i + 1), k]);
function actor(id, bonus, training = []) {
  return { id, card: { skill: [0, 0, 0, 5, 0, 0, 0, 0, bonus, bonus], trained: training }, hp: 10 };
}
function session(dice = {}, end = Infinity) {
  return {
    now: 0,
    actors: [actor('a', 3)],
    paid: [],
    rolls: [],
    trace: [],
    spend(n) {
      if (this.now + n > end) return false;
      this.paid.push(n);
      this.now += n;
      return true;
    },
    roll(name, who) {
      this.rolls.push([this.now, name, who.id]);
      return dice[name] ?? 1;
    },
    note(...ev) {
      this.trace.push([this.now, ...ev]);
    },
  };
}
const base = { daylight: true, split: true, distraction: true };
function visit(arm = 'ask', override = {}, dice = {}, max) {
  const ctx = { ...setup(base, arm), ...override };
  const result = { heard: 1, ilmar: 0 };
  const room = session({ 'T6-cupboard': 11, ...dice }, max);
  const allowed = terms(room, result, ctx);
  return { result, room, allowed };
}
test('recipient uses only evidence received by that moment', () => {
  const events = memory(
    'accusation-heard',
    'victim-account-heard',
    'offer-heard',
    'witness-backs-offer',
    'trust-earned',
    'contradiction-known',
  );
  assert.equal(reception(events, 12).reason, 'no-offer');
  assert.equal(reception(events, 18).reason, 'uncertain');
  const cover = reception(events, 24);
  assert.ok(cover.offer && !cover.identityKnown && !cover.willShare);
  assert.ok(reception(events, 30).willShare);
  const late = reception(events, 36);
  assert.ok(!late.offer && late.identityKnown && !late.willShare);
  assert.throws(() => reception([[1, 'secret-intent']], 1));
  assert.throws(() =>
    reception(
      [
        [2, 'offer-heard'],
        [1, 'trust-earned'],
      ],
      2,
    ),
  );
  assert.throws(() => reception([[1, 'accepted-appeal']], 2));
  assert.ok(reception([[1, 'observed-aid']], 1).offer);
  assert.ok(!reception(memory('trust-earned', 'offer-heard', 'offer-withdrawn'), 18).offer);
});
test('with identical words and witness, secret intent cannot change the result', () => {
  for (const arm of ['ask', 'heard', 'backed', 'noSource', 'spring']) {
    const read = (commitment) => {
      const q = visit(arm, { wantsToHelp: commitment });
      return [q.allowed, q.result, q.room.rolls, q.room.trace];
    };
    assert.deepEqual(read(true), read(false));
  }
  const proof = visit('backed', { wantsToHelp: false });
  assert.equal(proof.result.limited, 1);
  assert.equal(proof.result.appeal, 0);
  assert.equal(proof.result.recognized, 0);
  assert.equal(proof.result.ilmar, 0);
  const unseen = visit('heard', { wantsToHelp: true });
  assert.equal(unseen.result.offered, 0);
  assert.equal(unseen.result.solo, 1);
});
test('permission, private contact, receipt, direct support and willingness are different', () => {
  const a = visit('backed', { consent: false });
  assert.equal(a.result.witness, 0);
  assert.ok(!a.result.ilmar && !a.result.offered);
  for (const bad of [
    { available: false },
    { communicate: false },
    { privacy: false },
    { pledge: false },
    { knowsMission: false },
  ]) {
    assert.equal(visit('backed', bad).result.offered, 0);
  }
  const translated = visit('backed', { communicate: false, translated: true });
  assert.equal(translated.room.now - visit('backed').room.now, 60);
  assert.equal(translated.result.limited, 1);
  assert.equal(visit('heard', { observedAssistance: true, pledge: false }).result.limited, 1);
  assert.equal(visit('backed', { contradiction: true }).result.offered, 0);
  const cutoff = visit('backed', {}, {}, 252);
  assert.ok(!cutoff.allowed && !cutoff.result.witness && !cutoff.result.limited);
  assert.equal(cutoff.room.now, 252);
});
test('the second request is distinct and paid even if rejected', () => {
  const fail = visit('ask', {}, { 'ilmar-cover': 11 });
  const win = visit('ask', {}, { 'ilmar-cover': 12 });
  for (const { room, result } of [fail, win]) {
    assert.equal(result.appeal, 1);
    assert.equal(result.ilmar, 0);
    assert.equal(room.rolls.filter((x) => x[1] === 'ilmar-cover').length, 1);
    assert.equal(room.now - visit('heard').room.now, 60);
  }
  assert.equal(win.result.limited, 1);
  assert.equal(fail.result.limited, 0);
  assert.equal(fail.result.solo, 1);
  const earned = visit('ask', { likeness: false }, { 'speak-Ilmar-new-account': 14 });
  assert.ok(
    earned.result.ilmar && !earned.result.limited && !earned.result.recognized && !earned.result.appeal,
  );
  const late = visit('ask', { split: false }, { 'ilmar-cover': 12 });
  assert.deepEqual(late.room.trace, win.room.trace);
  assert.ok(!late.allowed);
  assert.equal(late.result.limited, 1);
  const unavailable = visit('backed', { distraction: false, independent: false });
  assert.equal(unavailable.result.offered, 1);
  assert.ok(!unavailable.allowed && !unavailable.result.diversion);
});
test('a different request still requires a real lead, and evidence can come from another source', () => {
  const q = visit('backed', {}, { 'T6-cupboard': 9 });
  assert.equal(q.result.found, 0);
  assert.equal(q.result.contact, 0);
  assert.equal(q.result.witness, 0);
  const pool = visit('spring', {}, { 'T6-cupboard': 9 });
  assert.equal(pool.result.found, 0);
  assert.equal(pool.result.contact, 1);
  assert.ok(!pool.room.rolls.some((t) => t[1] === 'T6-cupboard'));
});
test('skill, attitude, helper, eligibility, and Silver Tongue are paid by actual speakers', () => {
  const run = (opts = {}, set = () => {}) => {
    const c = session({ 'ilmar-cover': 1, 'ilmar-cover-edge': 19 });
    c.actors.push(actor('b', 1, ['Persuasion']));
    set(c);
    const result = appeal(c, { speakers: ['a'], helpers: ['b'], ...opts });
    return [result, c.rolls.length, c.now];
  };
  assert.deepEqual(run(), [true, 2, 60]);
  assert.deepEqual(run({ attitude: 'friendly' }), [true, 2, 60]);
  assert.deepEqual(run({ attitude: 'hostile' }), [false, 1, 60]);
  assert.deepEqual(
    run({}, (c) => (c.actors[1].hp = 0)),
    [false, 1, 60],
  );
  assert.deepEqual(run({ skill: 'Deception' }), [false, 1, 60]);
  assert.deepEqual(run({ speakers: [] }), [null, 0, 0]);
  assert.deepEqual(
    run({ skill: 'Deception' }, (c) => {
      c.actors[0].card.silver = true;
      c.actors[0].card.skill[9] = 5;
    }),
    [true, 1, 60],
  );
});
