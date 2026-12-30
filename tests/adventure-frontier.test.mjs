import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { agreement, deadline, decide, leaveAfter } from '../strength/adventure/frontier_policy.mjs';
import { act, leaveAfter as previous } from '../strength/adventure/table_policy.mjs';
import { protect } from '../strength/adventure/frontier_aid.mjs';
import { approach, priority } from '../strength/adventure/frontier_walk.mjs';

const order = (style, waitRounds = 0) =>
  agreement({
    style,
    recognized: true,
    coordination: waitRounds > 0,
    waitRounds,
    hold: false,
    firstAid: false,
  });
const view = {
  round: 0,
  room: '13',
  carrying: false,
  humming: true,
  quiet: false,
  work: true,
  vessel: false,
};
test('The routine order is the previous blind policy for both rooms', () => {
  const p = order('regular');
  for (const room of ['11c', '13', 'passage-13', 'passage-11c', 'retreat-safe'])
    for (let round = 0; round <= 5; round++) {
      for (const condition of [false, true])
        for (const work of [false, true]) {
          const seen = { ...view, room, round, work };
          assert.equal(decide(p, seen, condition), act(p, seen));
          if (round < 4) assert.equal(leaveAfter(p, round, condition), previous(p, round, condition));
        }
    }
});
test('A party can change how long it stays but cannot see the measure or borrow another route', () => {
  const cautious = order('cautious'),
    bold = order('bold');
  assert.deepEqual([deadline('cautious'), deadline('regular'), deadline('bold')], [2, 3, 4]);
  assert.equal(decide(cautious, view, true), 'exit');
  assert.equal(decide(cautious, { ...view, carrying: true }, true), 'carry');
  assert.equal(decide(bold, { ...view, round: 4 }, false), 'work');
  assert.equal(decide(bold, { ...view, round: 4, work: false }, false), 'exit');
  assert.equal(decide(bold, { ...view, round: 5 }, false), 'exit');
  assert.equal(decide(order('regular', 1), view, false), 'wait');
  assert.equal(leaveAfter(cautious, 2, false), true);
  assert.throws(() => decide(cautious, { ...view, task: 20 }, false));
  assert.throws(() => decide(cautious, view, 1));
  assert.throws(() => order('oracle'));
  assert.throws(() => order('bold', 2));
  for (const file of ['frontier_aid', 'frontier_policy', 'frontier_walk', 'frontier_wish']) {
    const source = readFileSync(new URL('../strength/adventure/' + file + '.mjs', import.meta.url), 'utf8');
    assert.doesNotMatch(source, /from .*(?:frontier_report|pareto|passage_score)|readFileSync|process\.env/);
  }
});
test('Protection needs an offer and known eligible recipients. No campaign HP information', () => {
  const people = [
    { id: 'a', feet: 0, civil: false },
    { id: 'c', feet: 30, civil: true },
    { id: 'd', feet: 25, civil: true },
    { id: 'b', feet: 10, civil: false },
  ];
  assert.deepEqual(protect('party', true, people), ['a', 'b', 'd']);
  assert.deepEqual(protect('residents', true, people), ['d', 'c', 'a']);
  assert.deepEqual(protect('residents', false, people), []);
  assert.deepEqual(protect('without', true, people), []);
  assert.deepEqual(protect('party', true, people.slice(0, 1)), []);
  assert.throws(() => protect('residents', true, [...people, people[0]]));
  assert.throws(() => protect('party', true, [{ ...people[0], hp: 2 }]));
  assert.throws(() => protect('residents', true, [{ ...people[1], feet: 35 }]));
});
const start = { x: 0, y: 0, w: 1 };
const path = {
  start,
  goal: (p) => p.y === 2,
  canPass: (p) => p.x === 0 && p.y >= 0 && p.y <= 2,
  canStop: (p) => p.y !== 1,
  price: () => [5, 0],
  debt: 0,
  left: 10,
};
test('Cross a living ally without stopping there. Do not cut a blocked corner', () => {
  assert.deepEqual(
    approach(path).map((p) => p.y),
    [1, 2],
  );
  assert.deepEqual(approach({ ...path, left: 5 }), []);
  assert.deepEqual(approach({ ...path, canPass: (p) => path.canPass(p) && p.y !== 1 }), []);
  const diag = {
    ...path,
    canStop: () => true,
    goal: (p) => p.x === 1 && p.y === 1,
    canPass: (p) => p.x >= 0 && p.y >= 0 && p.y <= 1 && p.x <= 1,
    left: 5,
  };
  assert.equal(approach(diag).length, 1);
  assert.deepEqual(approach({ ...diag, canPass: (p) => diag.canPass(p) && p.x === p.y }), []);
  const charge = (a, b, c) => (a.x !== b.x && a.y !== b.y ? [5 * (1 + c), 1 - c] : [5, c]);
  assert.deepEqual(approach({ ...diag, debt: 1, price: charge }), []);
  assert.equal(approach({ ...diag, debt: 1, price: charge, left: 10 }).at(-1).y, 1);
});
test('Delivery priority only applies after clearance when there is a real job', () => {
  const v = { clear: false, ready: true, adjacent: true, otherJob: false };
  assert.equal(priority('cautious', v), 'aid-in-place');
  assert.equal(priority('cautious', { ...v, otherJob: true }), 'normal');
  assert.equal(priority('bold', v), 'normal');
  assert.equal(priority('bold', { ...v, clear: true }), 'deliver');
  assert.equal(priority('bold', { ...v, clear: true, ready: false }), 'care');
  assert.equal(priority('regular', { ...v, clear: true }), 'care');
});
