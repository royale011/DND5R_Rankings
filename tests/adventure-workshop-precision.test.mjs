import test from 'node:test';
import assert from 'node:assert/strict';
import {precisionPool} from '../strength/adventure/workshop_precision.mjs';

const setup=(mode='reserve',remaining=6,choice=true)=>precisionPool({
  owner:'cleric',level:17,choice,remaining,mode
});
const attempt=(actor,round,index,natural,miss=true)=>actor.resolve({
  id:'cleric',round,index,natural,miss,die:n=>n
});

test('the fighter pays for later misses on an Action Surge in the same turn',()=>{
  const a=setup();
  assert.equal(attempt(a,0,0,2).size,8);
  assert.equal(attempt(a,0,3,3).size,10);
  assert.equal(attempt(a,0,4,1).size,0);
  assert.deepEqual(a.view(),{balance:5,freeUsed:true,last:0});
  assert.equal(attempt(a,1,0,4).size,8);
  assert.throws(()=>attempt(a,1,0,2));
  assert.throws(()=>attempt(a,0,3,4));
});

test('the original miss, learned maneuver, charge balance and choice remain distinct',()=>{
  const a=setup('reserve',0);
  assert.equal(attempt(a,0,0,1).size,0);
  assert.equal(attempt(a,0,1,18,false).size,0);
  assert.equal(attempt(a,0,2,3).size,8);
  assert.equal(attempt(a,0,3,4).size,0);
  const empty=setup('paid',1);
  assert.equal(attempt(empty,0,0,5).size,10);
  assert.equal(attempt(empty,0,1,2).size,8);
  const absent=setup('reserve',6,false);
  assert.equal(attempt(absent,0,0,3).add,0);
  assert.throws(()=>absent.resolve({id:'rogue',index:1,round:0,natural:2,miss:true,die:n=>n}));
  assert.throws(()=>setup('reserve',7));
  assert.throws(()=>precisionPool({owner:'cleric',level:18,mode:'paid',remaining:1,choice:true}));
});

test('spend on a genuine miss even when the d10 does not close the gap',()=>{
  const a=setup('paid');
  const result=a.resolve({id:'cleric',round:1,index:1,natural:2,miss:true,die:()=>1});
  assert.equal(result.balance,5);
  assert.equal(result.add,1);
  assert.equal(a.view().freeUsed,false);
});
