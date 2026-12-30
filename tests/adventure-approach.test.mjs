import assert from 'node:assert/strict';
import test from 'node:test';
import {atEntrance,perimeter} from '../strength/adventure/approach_clock.mjs';

const known={now:10000,firstAction:10006,withTeam:92400};
test('Evidence of location alone imposes no time limit',()=>{
  assert.equal(atEntrance(known),'meet');
  assert.equal(atEntrance({...known,location:'eating cave',hpOfUnseenHostage:1,points:75}),'meet');
  assert.equal(atEntrance({...known,visibleHarm:true}),'intervene');
  assert.equal(atEntrance({...known,visibleHarm:true,canHelp:false}),'meet');
});
test('A genuine closing opportunity needs a timely and feasible action',()=>{
  for(const [deadline,answer] of [[10005,'meet'],[10006,'intervene'],[92399,'intervene'],[92400,'meet']]){
    assert.equal(atEntrance({...known,deadline}),answer);
  }
  assert.equal(atEntrance({...known,deadline:11000,canHelp:false}),'meet');
  assert.throws(()=>atEntrance({...known,deadline:-1}));
  assert.throws(()=>atEntrance({...known,withTeam:9500}));
});
test('A dangerous place and a blocked route cannot be used as a protected camp',()=>{
  assert.equal(atEntrance({...known,safeMeeting:false}),'retreat');
  assert.equal(atEntrance({...known,withdraw:false}),'blocked');
  for(const flag of ['underAttack','intercepted']){
    assert.equal(atEntrance({...known,[flag]:true,withdraw:false,deadline:15000}),'contact');
  }
});
test('H1 noise, crossing and a quiet look are distinct commitments',()=>{
  const bank=perimeter({post:true,quietLook:true});
  assert.ok(bank.canLeave&&!bank.guardsSeen);
  assert.equal(perimeter({post:true,noise:true}).event,'bows');
  for(const cross of ['scout','wade']){
    const response=perimeter({post:true,cross});
    assert.ok(!response.canLeave&&response.guardsSeen);
    assert.equal(response.event,cross==='scout'?'initiative':'contact');
    assert.equal(perimeter({post:false,cross}).event,'clear');
  }
  assert.throws(()=>perimeter({post:true,cross:'win'}));
});
