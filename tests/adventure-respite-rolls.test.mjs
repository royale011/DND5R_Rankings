import test from 'node:test';
import assert from 'node:assert/strict';

import {taskRolls} from '../strength/adventure/respite_rolls.mjs';

function trial(extra) {
  const book = taskRolls(41);
  book.reserve(11);
  const first = book.event("rescuer-1","rescue","pinned");
  first.die(20);
  if (extra) {
    first.die(20);
    book.event("rescuer-2","rescue","pinned").die(20);
    book.event("cleric","Healing Word","pinned").sum(4,4);
    book.event("rogue","hide","B13").die(20);
  }
  const rescue = book.event("rescuer-1","rescue","pinned").die(20);
  const plea = book.event("warlock","rally","passersby").die(20);
  const door = book.event("rogue","pick-passage","B5-lock");
  const pair = [door.die(20),door.die(20)];
  const cell = book.event("rogue","unlock","B6-lock").die(20);
  return {proof:book.proof(),other:[rescue,plea,pair,cell]};
}
test("extra rolls for other actors, other targets or advantage leave the next attempt intact",()=>{
  const a=trial(false), b=trial(true);
  assert.deepEqual(a.other,b.other);
  assert.equal(a.other[1],11);
  assert.ok(b.proof[1].length>a.proof[1].length);
  assert.deepEqual(b.proof[1].filter(q=>q[0]==="rescuer-1").map(q=>q.slice(3,5)),[[1,0],[1,1],[2,0]]);
  assert.equal(b.proof[1].filter(q=>q[1]==="Healing Word").length,4);
});
test("an anchor belongs only to the first corresponding appeal at the same seat",()=>{
  const b=taskRolls(41);
  assert.throws(()=>b.reserve(0));
  b.reserve(14);
  assert.throws(()=>b.reserve(12));
  b.event("rogue","rally","passersby").die(20);
  const a=b.event("warlock","rally","passersby");
  assert.equal(a.die(20),14);
  a.die(20);
  b.event("warlock","rally","passersby").die(20);
  const proof=b.proof();
  assert.deepEqual(proof[1].map(q=>q.at(-1)),[0,'reserved',0,0]);
  proof[1].pop();
  assert.equal(b.proof()[1].length,4);
});
test("shared damage is rolled once and each resulting save belongs to the affected actor",()=>{
  const clock=taskRolls(822);
  const damage=clock.event("wizard","blocked door","B13-entry").sum(4,6);
  assert.ok(damage>=4 && damage<=24);
  const targets=["rogue","wizard"];
  for(const id of targets) clock.event(id,"impact saves","B13-entry").test(10,0);
  assert.deepEqual(clock.proof()[1].slice(4).map(v=>v[0]),targets);
  assert.equal(clock.proof()[1].filter(q=>q[1]==='blocked door').length,4);
});
