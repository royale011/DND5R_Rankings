import assert from 'node:assert/strict';
import test from 'node:test';
import { decide } from '../strength/adventure/lily_pattern.mjs';
import { target } from '../strength/adventure/lily_visit.mjs';
import { book, settle } from '../strength/adventure/lily_mind.mjs';
test('Independent recognition and action by analogy do not share the same proof', () => {
  const plan = decide('observed', false);
  const info = { seen: plan.identified, mayInfer: plan.infer };
  assert.deepEqual(info.seen, [true, true, true, false]);
  const done = new Set([0, 1, 2]);
  assert.equal(target(info, done, false), -1);
  assert.equal(target(info, done, true), 3);
  assert.equal(decide('unseen', false).inView, false);
  assert.equal(decide('independent', false).identified[3], true);
  assert.equal(decide('withoutFace', true).identified[3], false);
  assert.equal(decide('known', false).infer, false);
});
test('Tactical Mind can leave the roll failed without consuming Second Wind', () => {
  let dice = [2, 8, 1];
  const c = {
    roll(key, a, d) {
      assert.equal(key, 'mind-door');
      assert.equal(d, 10);
      return dice.shift();
    },
    note() {},
  };
  const a = { id: '1', hp: 12, stock: { wind: 2 }, card: { levels: { Fighter: 5 } }, rev: 0 };
  const log = book('team');
  assert.equal(log.extra(a, 'door'), 5.5);
  assert.equal(log.test(c, a, 'door', 15, 15), 15);
  assert.equal(log.test(c, a, 'door', 8, 15), 10);
  assert.equal(a.stock.wind, 2);
  assert.equal(log.test(c, a, 'door', 8, 15), 16);
  assert.equal(log.payer, '1');
  assert.equal(a.stock.wind, 1);
  assert.equal(log.stats.doorSpent, 1);
  assert.equal(log.stats.doorRoll, 2);
  assert.equal(book('last').test(c, a, 'door', 14, 15), 14);
  assert.equal(book('last').extra(a, 'door'), 0);
  assert.equal(book('team').extra({ ...a, card: { levels: { Fighter: 1 } } }, 'door'), 0);
  assert.equal(book('team').extra({ ...a, stock: { wind: 0 } }, 'door'), 0);
  assert.equal(book('team').extra({ ...a, hp: 0 }, 'door'), 0);
  assert.deepEqual(dice, [1]);
  const day = { party: [{ wind: 0 }, { wind: 2 }, { wind: 0 }, { wind: 0 }] };
  const opening = { prepaid: [0, 1, 0, 0], snapshot: [{}, a, {}, {}] };
  settle(day, opening);
  assert.equal(day.party[1].wind, 1);
  assert.throws(() => settle(day, opening));
});
test('The group can give the job to another fighter; locked-out actors earn no credit', () => {
  const actor = { hp: 50, card: { levels: { Fighter: 5 } }, stock: { wind: 2 } };
  const ref = { hp: 40, card: { levels: {} }, stock: { wind: 0 } };
  for (const mode of ['old', 'door', 'earlier', 'mind', 'open3', 'together', 'open10', 'reserve'])
    assert.equal(book(mode).extra(actor, 'door'), 0);
  for (const mode of ['team', 'delegate', 'keep', 'team3', 'team10', 'last']) {
    const options = book(mode);
    assert.ok(options.extra(actor, 'door') > 1 + options.extra(ref, 'door'));
  }
  assert.equal(book('delegate').extra(actor, 'intro'), 0);
  assert.equal(book('team').attempts, 1);
  assert.equal(book('team10').attempts, 10);
});
