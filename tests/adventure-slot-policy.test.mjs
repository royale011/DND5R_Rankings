import test from 'node:test';
import assert from 'node:assert/strict';
import {choose,response,plans} from '../strength/adventure/slot_policy.mjs';

const job={first:2,higher:0,cantrip:true,bloodied:false,adjacent:1,wounded:0,fallen:0,isCarrier:false};
test('an earlier reserve is a decision before spending, not a bonus slot',()=>{
  assert.equal(choose('last',job),'ordinary');
  assert.equal(choose('two',job),'conserve');
  assert.equal(choose('two',{...job,first:3}),'ordinary');
  const slots=Object.freeze([2,0,0]);
  const answer=response('two',slots,true,{bloodied:true},[{down:true,bloodied:true}]);
  assert.equal(answer.spell,'Ray of Frost');
  assert.deepEqual(slots,[2,0,0]);
  assert.throws(()=>choose('two',{...job,first:0}));
  assert.throws(()=>choose('two',{...job,fallen:1,wounded:1}));
  assert.throws(()=>choose('test',job));
});
test('distinguish a threatened person, a possible finish and an actual visible carrier',()=>{
  const danger={...job,wounded:1};
  assert.equal(choose('protect',danger),'conserve');
  assert.equal(choose('press',danger),'pressure');
  assert.equal(choose('protect',{...danger,bloodied:true}),'rescue');
  assert.equal(choose('press',{...job,fallen:1,bloodied:true}),'rescue');
  assert.equal(choose('protect',{...job,bloodied:true}),'conserve');
  assert.equal(choose('protect',{...job,isCarrier:true}),'custody');
  for(const p of plans)assert.equal(choose(p,danger),choose(p,{...danger,seed:1,opponentHP:1,score:100,future:'hit'}));
});
test('never grant an out-of-range cantrip, even with another rank available',()=>{
  const far={...job,cantrip:false,first:0,higher:2};
  assert.equal(choose('two',far),'no-fallback');
  assert.equal(choose('shelter',far),'dodge');
  assert.equal(choose('screen',{...far,fallen:1,bloodied:true}),'rescue');
  assert.equal(response('shelter',[0,2],false,{bloodied:false},[]).spell,'Dodge');
  assert.equal(response('two',[0,2],false,{bloodied:false},[]).spell,'Magic Missile');
});
