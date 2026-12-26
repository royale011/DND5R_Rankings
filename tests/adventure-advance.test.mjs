import test from 'node:test';
import assert from 'node:assert/strict';
import {planBeforeContact,inForce,audibleFeet,trailPlan} from '../strength/adventure/advance_window.mjs';

const planned={reason:'briefing',opportunity:'clear',knownDelay:30,duration:60,ready:true,budget:true,
  conflicts:false,renewal:false,maintained:false,verbal:true,hiding:false,signals:true,hostile:false,initiative:false,lastChance:false};
test('A reason and a window suffice without an authored camp or a known fight',()=>{
  assert.equal(planBeforeContact(planned),'attempt');
  assert.equal(planBeforeContact({...planned,knownDelay:60}),'too-early');
  assert.equal(planBeforeContact({...planned,knownDelay:59}),'attempt');
  assert.equal(planBeforeContact({...planned,reason:'habit',knownDelay:0,duration:28800}),'attempt');
  assert.equal(planBeforeContact({...planned,reason:'none',futureEncounter:'boss',goal:95}),'no-basis');
  assert.equal(planBeforeContact({...planned,knownDelay:null}),'need-timing');
});
test('No free hostile action, stealth, or second concentration',()=>{
  for(const change of [{hostile:true},{initiative:true},{opportunity:'contested'}])
    assert.equal(planBeforeContact({...planned,...change,lastChance:true}),'initiative');
  for(const change of [{conflicts:true},{ready:false},{budget:false}])
    assert.equal(planBeforeContact({...planned,...change,lastChance:true}),'unavailable');
  assert.equal(planBeforeContact({...planned,hiding:true}),'keep-hidden');
  assert.equal(planBeforeContact({...planned,hiding:true,verbal:false}),'attempt');
  assert.equal(planBeforeContact({...planned,opportunity:'uncertain'}),'avoid-alert');
  assert.equal(planBeforeContact({...planned,opportunity:'uncertain',lastChance:true}),'attempt');
  assert.throws(()=>planBeforeContact({...planned,knownDelay:-1}));
});
test('An opportunity is not a receipt and an expiry is not a new casting',()=>{
  const e={paid:true,complete:6,expires:3606,now:3599,interrupted:false};
  assert.equal(inForce(e),true);
  for(const change of [{paid:false},{now:5},{now:3606},{interrupted:true}])
    assert.equal(inForce({...e,...change}),false);
});
test('Ordinary noise uses both dice and does not decide an alert',()=>{
  const pairs=Array.from({length:36},(_,i)=>[1+i%6,1+Math.floor(i/6)]);
  const a=pairs.map(v=>audibleFeet('normal',v));
  assert.equal(Math.max(...a),120);
  assert.equal(a.filter(x=>x>=80).length,15);
  assert.equal(audibleFeet('quiet',[1,1]),10);
  assert.equal(audibleFeet('loud',[6,6]),600);
  assert.throws(()=>audibleFeet('normal',[0,7]));
});
test('A captive guide cannot be silently turned into a successful interview',()=>{
  const q={mode:'ordinary',where:'junction',told:false,guide:true,able:true,materials:true,steel:true,box:true,free:true,active:false};
  assert.equal(trailPlan({...q,dragged:true}).decision,'no-basis');
  assert.equal(trailPlan({...q,mode:'guide'}).decision,'attempt');
  assert.equal(trailPlan({...q,guide:false,told:true}).decision,'attempt');
  assert.equal(trailPlan({...q,guide:false,mode:'habit'}).decision,'attempt');
  assert.equal(trailPlan({...q,where:'threshold'}).decision,'avoid-alert');
  assert.equal(trailPlan({...q,where:'threshold',active:true}).decision,'keep');
  for(const k of ['able','materials','steel','box','free'])
    assert.equal(trailPlan({...q,told:true,[k]:false}).decision,'unavailable');
});
