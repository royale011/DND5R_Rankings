import test from 'node:test';
import assert from 'node:assert/strict';
import {lastTree} from '../strength/adventure/last_tree.mjs';

test('same revision still reads nested damage, gear and spell costs', () => {
  let calls = 0;
  const remember = lastTree(input => {
    ++calls;
    return structuredClone(input);
  });
  const hero = {revision:3, hp:20, bag:[{charges:2}], slots:[4, 1]};
  const first = remember(hero);
  assert.equal(remember(structuredClone(hero)), first);
  assert.equal(calls, 1);
  assert.throws(() => { first.bag[0].charges = 30; }, TypeError);
  hero.bag[0].charges--;
  const second = remember(hero);
  assert.equal(first.bag[0].charges, 2);
  assert.equal(second.bag[0].charges, 1);
  hero.slots[1] = 0;
  assert.notEqual(remember(hero), second);
  hero.hp = 1;
  assert.equal(remember(hero).hp, 1);
  hero.revision++;
  remember(hero);
  assert.equal(calls, 5);
});

test('non-plain values and external shallow freezes never authorize reuse', () => {
  let calls = 0;
  const read = lastTree(x => ({count: ++calls, state:structuredClone(x)}));
  const live = Object.freeze({names:new Set(['a'])});
  read(live);
  assert.equal(read(live).count, 2);
  live.names.add('b');
  assert.deepEqual([...read(live).state.names], ['a','b']);
  const child={hp:5}, input=Object.freeze({child});
  const one=read(input);
  child.hp=0;
  assert.equal(read(input).state.child.hp, 0);
  assert.equal(one.state.child.hp, 5);
});

test('preserve distinct wire values, invalidate on a failed update', () => {
  let n=0;
  const read = lastTree(input => {
    if (input === null) throw new RangeError();
    return {id:++n};
  });
  assert.equal(read({amount:0}).id, 1);
  assert.equal(read({amount:-0}).id, 2);
  assert.equal(read({amount:undefined}).id, 3);
  assert.equal(read({}).id, 4);
  assert.throws(() => read(null), RangeError);
  assert.equal(read({}).id, 5);
});
