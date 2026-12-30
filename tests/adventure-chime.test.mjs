import {test} from 'node:test';
import assert from 'node:assert/strict';
import {resolve} from '../strength/adventure/chime_rules.mjs';

const run=(hp,remaining,policy='strict',more={})=>resolve({id:'Rogue',hp,remaining,
  usesLeft:0,policy,save:()=>{throw Error('no roll below threshold')},bonus:3,...more});

test('an automatic failure can be replaced at one or fifty HP',()=>{
  for(const hp of [1,49,50]){
    for(const pool of [1,3,5]){
      const v=run(hp,pool);
      assert.equal(v.outcome,'legendary-resistance');assert.equal(v.before,pool);
      assert.equal(v.automaticFailure,true);assert.equal(v.spend,true);
      assert.equal(v.face,null);assert.equal(v.total,null);
    }
    assert.equal(run(hp,0).outcome,'ritual-ended');
    assert.equal(run(hp,5,'chapter').outcome,'ritual-ended');
  }
});
test('neither policy gives the chapter ending on an early activation',()=>{
  for(const mode of ['strict','chapter']){
    assert.equal(run(51,5,mode,{save:()=>17}).outcome,'saved');
    assert.equal(run(51,5,mode,{save:()=>16}).outcome,'legendary-resistance');
    assert.equal(run(51,0,mode,{save:()=>1}).outcome,'temporary-exile');
    assert.equal(run(51,1,mode,{save:()=>20}).spend,false);
  }
});
test('no activation with an unpaid or invalid balance or a dead target',()=>{
  for(const n of [-1,1])assert.throws(()=>run(1,1,'strict',{usesLeft:n}));
  for(const n of [-1,0,0.5])assert.throws(()=>run(n,0));
  for(const n of [-1,0.5])assert.throws(()=>run(10,n));
  assert.throws(()=>run(1,0,'hybrid'));
});
