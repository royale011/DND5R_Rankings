import {test} from 'node:test';
import assert from 'node:assert/strict';
import {opening,report} from '../strength/adventure/coord_plan.mjs';

const start={plan:'clock',round:0,brief:true,order:'private',clue:'none',safety:true};
test('the appointment needs a reason, an action and a deadline',()=>{
  assert.equal(opening(start),'cover');
  assert.equal(opening({...start,brief:false}),'act');
  assert.equal(opening({...start,round:1}),'act');
  assert.equal(opening({...start,safety:false}),'act');
  assert.equal(opening({...start,plan:'direct'}),'act');
  for(const plan of ['direct','clock','posted','link','patient','signal','pressure'])
    assert.equal(opening({...start,plan,round:2}),'act');
});

test('a witnessed turn and a physical signal are separate permissions',()=>{
  assert.equal(opening({...start,plan:'posted',order:'passed'}),'act');
  assert.equal(opening({...start,plan:'posted',order:'pending'}),'cover');
  assert.throws(()=>opening({...start,order:'passed'}));
  assert.throws(()=>opening({...start,clue:'done'}));
  assert.throws(()=>opening({...start,target:'slab-body'}));
  for (const key of ['roll','seed','teamScore','refScore','enemyHP','nextTurn'])
    assert.throws(()=>opening({...start,[key]:1}));
});

test('the message reports the local appearance and work, never remaining HP',()=>{
  assert.equal(report(false,'motionless',false),'no-id');
  assert.equal(report(true,'motionless',false),'ready');
  assert.equal(report(true,'motionless',true),'again');
  assert.equal(report(true,'destroyed',true),'done');
  assert.equal(report(true,'awake',true),'awake');
  assert.throws(()=>report(true,'hp=12',true));
  for (const plan of ['link','signal','patient']) {
    const use=clue=>opening({...start,plan,clue});
    assert.equal(use('done'),'act');
    assert.equal(use('awake'),'act');
    assert.equal(use('no-id'),'act');
    assert.equal(use('ready'),'cover');
    assert.equal(use('again'),plan==='patient'?'cover':'act');
  }
});

test('a second round requires evidence or an explicitly forced comparison',()=>{
  for(const plan of ['link','signal','patient','pressure']){
    const v={...start,plan,round:1};
    assert.equal(opening(v),plan==='pressure'?'cover':'act');
    if(plan!=='pressure')assert.equal(opening({...v,clue:'again'}),plan==='patient'?'cover':'act');
    assert.equal(opening({...v,safety:false}),'act');
  }
});
