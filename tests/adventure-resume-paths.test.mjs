import assert from 'node:assert/strict';
import {mkdtempSync, readFileSync, writeFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import * as zlib from 'node:zlib';
import {identity} from '../tools/adventure_resume/identity.mjs';
import {reset, register, save, roots} from '../tools/adventure_resume/rewind.mjs';
import {arrange, restoreLayout} from '../tools/adventure_resume/packing.mjs';

const compare = identity();
const initial = {
  now: 78, wounded: ['scout'], seen: new Map([['cleric', ['help', 84]]]),
  allocation: {watch: 'guard', held: 2}, caster: {hp: 42, slots: [2, 1]},
  next: [['enemy', 84], ['patient', 84]], hidden: new Set(['patrol']),
  expires: 90, rolls: new Map([['save', 3]]), controller: 'team', grid: 'square'
};
const key = compare(initial);
assert.equal(key, compare(structuredClone(initial)));
for (const change of [
  s => { s.allocation.held = 1; }, s => { s.allocation.watch = 'cleric'; },
  s => s.seen.get('cleric').pop(), s => s.seen.set('rogue', ['help', 84]),
  s => s.hidden.clear(), s => s.next.reverse(), s => s.rolls.set('save', 4),
  s => { s.expires = 84; }, s => { s.caster.hp++; }, s => s.caster.slots.pop(),
  s => { s.now += 6; }, s => { s.controller = 'fixed'; }, s => { s.grid = 'alternating'; },
]) {
  const branch = structuredClone(initial);
  change(branch);
  assert.notEqual(compare(branch), key);
}
const pair = {};
assert.notEqual(compare([pair, pair]), compare([{}, {}]));
assert.notEqual(compare([,]), compare([undefined]));
assert.notEqual(compare([-0]), compare([0]));
assert.notEqual(compare([0n]), compare(['0']));
assert.notEqual(compare([Symbol('same')]), compare([Symbol('same')]));
assert.notEqual(compare([() => true]), compare([() => true]));
assert.throws(() => compare(new WeakMap()), /opaque/);

let clock = 78;
initial.link = initial.caster;
initial.self = initial;
register('actors', () => [initial, clock], values => {clock = values[1];});
const before = compare(roots());
const mark = save();
for (let i=0; i<2; i++) {
  initial.caster.hp = 12;
  initial.next.shift();
  initial.seen.get('cleric').push(90);
  initial.hidden.add('enemy');
  initial.current = {};
  initial.link = {};
  clock += 66;
  mark.rewind();
  assert.equal(compare(roots()), before);
  assert.equal(clock, 78);
  assert.equal(initial.link, initial.caster);
}
register('untracked', () => [], () => {});
assert.throws(() => mark.rewind());
reset();

const doc = {v:1, graph:[['list',0,[['v',0],['v',1]]],['list',0,[['v',0],['v',1]]]]};
const small = arrange(doc);
assert.deepEqual(restoreLayout(small),doc);
assert.throws(() => restoreLayout({...small, refs:small.refs.slice(1)}));
assert.throws(() => restoreLayout({...small, code:[99,0]}));

// Full portable packets use a newer Node runtime. On hosts without zstd
// the graph and manifest checks above and in Python still run.
if (typeof zlib.zstdCompressSync === 'function') {
  const {registry,writePart,readPart}=await import('../tools/adventure_resume/parcel.mjs');
  const root=()=> {
    const actor={slots:[2,1],bag:new Map(),alive:true};
    function act(){return actor.slots[0];}
    const state=()=>[['case',[actor,act]]];
    return {actor,act,table:registry(state)};
  };
  const a=root();
  const key={who:a.actor};
  a.actor.slots[0]--;
  a.actor.bag.set(key,Object.freeze({op:a.act,back:key,seen:undefined}));
  const packet=a.table.pack({edge:3,key});
  const header={plan:'team',seed:22,version:'one',lane:'square'};
  const folder=mkdtempSync(join(tmpdir(),'5r-resume-'));
  try {
    const file=join(folder,'frame.z');
    const {address}=writePart(file,header,packet);
    assert.throws(()=>writePart(file,header,packet));
    for (const change of [{seed:8},{version:'two'},{plan:'parent'},{lane:'alternating'}])
      assert.throws(()=>readPart(file,{...header,...change},address));
    const b=root();
    assert.throws(()=>b.table.restore({...packet,sign:'bad'},()=>{}));
    const restored=b.table.restore(readPart(file,header,address),fields=>{
      assert.equal(fields[0][1][0],b.actor);
      assert.equal(fields[0][1][1],b.act);
    });
    const bag=b.actor.bag.get(restored.key);
    assert.equal(bag.op,b.act);
    assert.equal(restored.key.who,b.actor);
    assert.equal(bag.back,restored.key);
    assert.equal(b.act(),1);
    assert(Object.isFrozen(bag));
    assert.deepEqual(b.table.pack(restored),packet);
    writeFileSync(file,readFileSync(file).subarray(0,-1));
    assert.throws(()=>readPart(file,header,address),/changed recovery file/);
  } finally {rmSync(folder,{recursive:true});}
}
console.log('adventure-resume: state comparison, rollback and refusal cases passed');

import { checkBoth, stopBoth, sameUse } from '../tools/adventure_resume/dual_guard.mjs';
for (const [a,b,limit,changed] of [[15,20,20,false],[20,25,20,true],[35,30,30,true],[150,155,150,true],[15,20,null,true]]) {
  checkBoth();
  assert.equal(sameUse(a,b,limit),a);
  assert.equal(sameUse(15,15,20),15);
  assert.deepEqual(stopBoth(),{changed,checks:2,distances:1});
}
