import test from 'node:test';
import assert from 'node:assert/strict';
import {watch,advance,rearGap,pursuit,intercept} from '../strength/adventure/pursuit_lane.mjs';

test('a failed hostile attempt before a delayed breach still starts the clock',()=>{
  for(const mode of ['first','gate']){
    const x=watch(mode);
    assert.equal(x.read().start,null);
    x.note('hostile',48);
    x.note('hostile',54);
    x.note('gate',60);
    x.note('engaged',60);
    assert.equal(x.read().deadline,mode==='first'?78:90);
    assert.throws(()=>x.note('guess',0));
    assert.throws(()=>x.note('gate',7));
  }
});

test('the actual clash can precede activity against either objective',()=>{
  const x=watch('first');
  x.note('engaged',12);x.note('hostile',18);x.note('gate',6);
  assert.equal(x.read().deadline,42);
  x.note('hostile',12);
  assert.equal(x.read().start,12);
  assert.equal(watch('gate').read().deadline,null);
});

test('the trailing cell of a Large creature is only one square back',()=>{
  assert.equal(rearGap(15,5),5);
  assert.equal(rearGap(10,5),0);
  assert.equal(rearGap(10,15),5);
});

test('one narrow cell costs an extra five feet once',()=>{
  assert.deepEqual(advance(0,35,true),{front:25,used:30,extra:5,from:0});
  assert.equal(advance(0,35,false).front,30);
  assert.equal(advance(15,35,true,5).front,15);
  assert.equal(advance(20,35,true).used,15);
});

test('no target leak before seeing past the turn',()=>{
  const plan={front:0,approach:15,narrow:true,seen:true};
  const testRunner=place=>intercept({...plan,runners:[{id:'lost',place}]});
  assert.deepEqual(testRunner(25),testRunner(60));
  assert.equal(testRunner(25).sight,false);
  assert.equal(intercept({...plan,seen:false}),null);
});

test('reach changes with width without a distance conflict',()=>{
  const input={front:0,approach:0,seen:true,runners:[{id:'pc',place:40}]};
  assert.equal(intercept({...input,narrow:true}).strike,false);
  assert.equal(intercept({...input,narrow:false}).strike,true);
  assert.equal(intercept({...input,narrow:true,runners:[{id:'pc',place:30}]}).strike,true);
});

test('the slab, panel, sight and actual range all matter',()=>{
  const x={at:0,remaining:50,stood:true,closed:true,light:true};
  assert.equal(pursuit(x).spent,15);
  assert.equal(pursuit(x).opened,true);
  assert.equal(pursuit(x).sees,false);
  assert.equal(pursuit({...x,stood:false}).sees,true);
  assert.equal(pursuit({...x,stood:false,light:false}).sees,false);
});
