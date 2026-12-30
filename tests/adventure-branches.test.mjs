import assert from 'node:assert/strict';
import test from 'node:test';
import {resetTrial,arrive,scopeRoll,receipt,watchNative,originalDraw} from '../strength/adventure/branch_random.mjs';

function begin(copy){
  resetTrial(7,'west',copy);
  assert.deepEqual(scopeRoll(7,20,['road',1]),['road',1]);
  arrive('post',()=>{throw Error('wrong moment')});
  arrive('west',()=>({at:370,spellSlots:1,hp:[1,2]}));
}
test('Only unseen dice are split and only after the first selected arrival',()=>{
  begin(2);
  arrive('west',()=>{throw Error('duplicate reroll')});
  assert.deepEqual(scopeRoll(7,20,['road',1]),['road',1]);
  const newKey=['paired-suffix-v1','west',2,'shot'];
  assert.deepEqual(scopeRoll(7,20,['shot']),newKey);
  assert.deepEqual(scopeRoll(7,20,['shot']),newKey);
  const a=receipt();
  assert.deepEqual([a.at,a.n,a.visits,a.reused],[370,1,2,1]);
});
test('Copy zero preserves old play, future copies share the exact prefix',()=>{
  begin(0);
  assert.deepEqual(scopeRoll(7,20,['spell']),['spell']);
  const a=receipt();
  begin(3);
  assert.deepEqual(scopeRoll(7,20,['spell']),['paired-suffix-v1','west',3,'spell']);
  assert.equal(receipt().origin,a.origin);
  resetTrial(7,'west',3);
  scopeRoll(7,20,['road',1]);
  arrive('west',()=>({at:370,spellSlots:0,hp:[1,2]}));
  assert.notEqual(receipt().origin,a.origin);
});
test('The same event on two seats has the same new key, a new copy has a different key',()=>{
  function key(j,position){
    resetTrial(91,'den',j);arrive('den',()=>({at:4,position}));
    const result=scopeRoll(91,20,['initiative','watch']);receipt();return result;
  }
  assert.deepEqual(key(1,'rear'),key(1,'front'));
  assert.notDeepEqual(key(1,'rear'),key(2,'rear'));
});
test('A missing checkpoint, rogue seed or unaddressed future draw cannot be used',()=>{
  resetTrial(7,'post',1);assert.throws(receipt);
  begin(1);assert.throws(()=>scopeRoll(137,20,['different start']));
  const stream={uniform(){return .25}};
  watchNative(stream,'test');
  originalDraw(()=>stream.uniform());
  assert.doesNotThrow(receipt);
  begin(2);stream.uniform();assert.throws(receipt,/unaddressed/);
});
