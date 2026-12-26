import test from 'node:test';
import assert from 'node:assert/strict';
import { isolate } from '../strength/adventure/lily_glamour.mjs';
import { strata, attributes } from '../strength/adventure/lily_pairs.mjs';
test('A matching start cannot be replaced by a different success', () => {
  const party = (i, yes) => [
    i,
    ...attributes.map((k) => (k === 'entered' ? Number(yes) : k === 'equal' && yes ? 48 : 0)),
  ];
  const first = [party(1, true), party(2, false), party(3, true), party(4, false)];
  const other = [party(1, true), party(2, false), party(3, false), party(4, true)];
  const report = strata(first, other);
  assert.equal(report.hero.win, 1);
  assert.equal(report.reserve.lose, 1);
  assert.equal(report.both.same, 1);
  assert.equal(report.neither.same, 1);
  assert.throws(() => strata(first, other.reverse()));
});
test('Replacing the granted proficiency does not also remove the Wisdom benefit', () => {
  const sheet = {
    levels: { Ranger: 5 },
    stat: [0, 4, 2, -1, 3, -1],
    skill: [0, 7, 4, 2, -1, 6, 9, 3, 5, 2, 2, 0, 0],
    trained: ['Persuasion'],
  };
  const next = isolate(sheet, true, false);
  assert.deepEqual(next.skill.slice(8, 11), [2, 5, 2]);
  assert.deepEqual(next.trained, ['Deception']);
  assert.deepEqual(isolate(sheet, false, true).skill.slice(8, 11), [2, -1, -1]);
  assert.equal(isolate(sheet, false, false).skill[8], -1);
  assert.deepEqual(sheet.skill.slice(8, 11), [5, 2, 2]);
});
